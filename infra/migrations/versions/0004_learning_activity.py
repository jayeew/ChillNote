"""Preserve legacy activity and distinguish practice, grading time and submission."""

from collections import defaultdict
import re

import sqlalchemy as sa
from alembic import op

from backend.db import events, exams, wrong
from backend.learning import classify_offline_study, rebuild_wrong

revision = "0004"
down_revision = "0003"


def upgrade():
    c = op.get_bind()
    for table, columns in (
        (events, ("occurred_at", "source")),
        (exams, ("finished_day", "correct_count", "question_count")),
    ):
        existing = {x["name"] for x in sa.inspect(c).get_columns(table.name)}
        for name in columns:
            if name not in existing:
                op.add_column(
                    table.name, sa.Column(name, table.c[name].type, nullable=True)
                )
    if "ix_learning_word_timeline" not in {
        x["name"] for x in sa.inspect(c).get_indexes(events.name)
    }:
        op.create_index(
            "ix_learning_word_timeline",
            events.name,
            ["uid", "wid", "day", "occurred_at"],
        )

    legacy = list(
        c.execute(sa.select(events).where(events.c.occurred_at.is_(None))).mappings()
    )
    by_id = {e["id"]: e for e in legacy}
    wrong_items = {
        (w["uid"], w["wid"]): w for w in c.execute(sa.select(wrong)).mappings()
    }
    answers = defaultdict(list)
    for exam in c.execute(sa.select(exams)).mappings().all():
        qs = exam["questions"]
        graded = [by_id.get(f"{exam['id']}-{i}") for i in range(len(qs))]
        correct = sum(q["correct"] is True for q in qs)
        if exam["question_count"] is None or (
            exam["done"] and not exam["finished_day"]
        ):
            # Earlier releases stored grading days but no submission timestamp.
            last = max([exam["day"], *(e["day"] for e in graded if e)])
            c.execute(
                exams.update()
                .where(exams.c.id == exam["id"])
                .values(
                    question_count=len(qs),
                    correct_count=correct if exam["done"] else None,
                    finished_day=last if exam["done"] else None,
                )
            )
        for q, e in zip(qs, graded):
            if e:
                answers[(e["uid"], e["wid"], e["day"])].append((e, q))
    # Old clients recorded a day only. Preserve the known trailing correct streak
    # on the last error day when ordering that day's otherwise indistinguishable answers.
    ordering = {}
    for (uid, wid, day), group in answers.items():
        bad = [pair for pair in group if pair[0]["grade"] != 2]
        good = [pair for pair in group if pair[0]["grade"] == 2]
        item = wrong_items.get((uid, wid))
        trailing = 0
        if item and day in item["days"] and bad:
            later = sum(
                1
                for e in legacy
                if e["uid"] == uid
                and e["wid"] == wid
                and e["kind"] == "exam"
                and e["day"] > day
                and e["grade"] == 2
            )
            trailing = min(len(good), max(0, item["streak"] - later))
        split = len(good) - trailing
        for i, (e, _) in enumerate(good[:split] + bad + good[split:], 1):
            ordering[e["id"]] = i
    offline_words = set()
    for e in legacy:
        offline = bool(re.fullmatch(r"[0-9a-f]{40}-0", e["id"]))
        kind = "spelling" if offline and e["kind"] == "exam" else e["kind"]
        c.execute(
            events.update()
            .where(events.c.id == e["id"])
            .values(
                kind=kind,
                source="offline" if offline else "online",
                occurred_at=ordering.get(e["id"], 0),
            )
        )
        if offline:
            offline_words.add((e["uid"], e["wid"]))
    for uid, wid in offline_words:
        classify_offline_study(c, uid, wid)
    for (uid, wid), item in wrong_items.items():
        if legacy:
            rebuild_wrong(c, uid, wid, list(item["history"]))


def downgrade():
    op.drop_index("ix_learning_word_timeline", table_name=events.name)
    for table, columns in (
        (exams, ("finished_day", "correct_count", "question_count")),
        (events, ("occurred_at", "source")),
    ):
        for name in columns:
            op.drop_column(table.name, name)
