import random
import re
import unicodedata
from datetime import date, datetime, timedelta
from hashlib import sha256
from uuid import uuid4
from zoneinfo import ZoneInfo

from fastapi import HTTPException

from .db import (
    ROOT,
    curated,
    content,
    events,
    exams,
    marks,
    notes,
    one,
    plans,
    progress,
    put,
    rewards,
    rows,
    rules,
    select,
    sessions,
    users,
    words,
    wrong,
)
from .media import mapping

DEFAULTS = {
    "new": 10,
    "review": 15,
    "accent": "uk",
    "speed": 1,
    "memory": False,
    "name": "梦聪",
    "folders": ["我的收藏"],
    "timezone": "Asia/Shanghai",
    "preferred": [],
    "reduce": True,
    "reminder": "20:00",
    "remind": False,
    "avatar": "",
}


def today(c):
    return (
        datetime.now(ZoneInfo(c.info.get("study_zone", "Asia/Shanghai")))
        .date()
        .isoformat()
    )


def shift(day, offset):
    return (date.fromisoformat(day) + timedelta(days=offset)).isoformat()


def media(w, kind):
    raw = w["en"] if kind == "example" else w["term"]
    name = f"{w['id']}-{kind}-{sha256(raw.encode()).hexdigest()[:12]}.mp3"
    return "/media/audio/" + name if (ROOT / "data/media/audio" / name).exists() else ""


def settings(c, u):
    return DEFAULTS | one(c, users, id=u)["settings"]


def plan(c, u, d):
    saved = one(c, plans, uid=u, day=d)
    if saved:
        return saved["tasks"]
    ps = rows(c, progress, uid=u)
    known = {p["wid"] for p in ps}
    mistakes = sorted(
        rows(c, wrong, uid=u, cleared=0), key=lambda r: (-r["count"], r["wid"])
    )
    counts = {r["wid"]: r["count"] for r in mistakes}
    due = sorted(
        [p for p in ps if p["due"] <= d],
        key=lambda p: (p["due"], p["stage"], -counts.get(p["wid"], 0), p["wid"]),
    )
    opts = settings(c, u)
    limit = opts["new"]
    if opts["reduce"] and opts["review"] and len(due) > 2 * opts["review"]:
        limit = (limit + 1) // 2
    candidates = c.execute(
        select(words.c.id, words.c.level, words.c.category).order_by(words.c.id)
    ).all()
    candidates.sort(
        key=lambda w: (w.category not in opts["preferred"], w.level != "核心")
    )
    words_order = [w.id for w in candidates]
    tasks = {
        "new": [i for i in words_order if i not in known][:limit],
        "review": [p["wid"] for p in due][: opts["review"] or None],
        "wrong": [p["wid"] for p in mistakes][:5],
    }
    mistakes.sort(key=lambda p: p["wid"] in tasks["review"])
    tasks["wrong"] = [p["wid"] for p in mistakes[:5]]
    c.execute(plans.insert().values(uid=u, day=d, tasks=tasks))
    return tasks


def study(c, u, kind):
    d = today(c)
    tasks = plan(c, u, d)
    prior = rows(c, sessions, uid=u, day=d, kind=kind)
    if kind not in ("new", "review"):
        prior = [s for s in prior if s["cursor"] < len(s["queue"])]
    if prior and (
        kind in ("new", "review") or prior[-1]["cursor"] < len(prior[-1]["queue"])
    ):
        return prior[-1]
    if kind in tasks:
        queue = tasks[kind]
    elif kind == "free":
        queue = [p["wid"] for p in rows(c, progress, uid=u)][:30]
    elif kind.startswith("favorite"):
        queue = list(
            dict.fromkeys(
                p["wid"]
                for p in rows(c, marks, uid=u)
                if ":" not in kind or p["folder"] == kind.split(":", 1)[1]
            )
        )
    else:
        raise HTTPException(400, "未知学习类型")
    s = dict(id=uuid4().hex, uid=u, day=d, kind=kind, queue=queue, seen=[], cursor=0)
    c.execute(sessions.insert().values(**s))
    return s


def mastered(p, active):
    return p["stage"] == 5 and len(p["objective_days"]) >= 2 and p["wid"] not in active


def record(c, u, wid, grade, eid, kind, objective=False, repeat=False, day=None):
    if one(c, events, id=eid, uid=u):
        return
    d = day or today(c)
    p = one(c, progress, uid=u, wid=wid)
    stage = p["stage"] if p else 0
    due = p["due"] if p else shift(d, 1)
    promoted = p["promoted"] if p else ""
    days = set(p["objective_days"] if p else [])
    if objective and grade == 2:
        days.add(d)
    newer = (
        day
        and c.execute(
            select(events.c.id)
            .where(events.c.uid == u, events.c.wid == wid, events.c.day > d)
            .limit(1)
        ).first()
    )
    if newer:
        pass  # Keep the interval already scheduled by a later study day.
    elif grade < 2 and not repeat:
        stage = max(0, stage - (2 - grade))
        due = shift(d, 1)
    elif grade == 2 and (not p or (due <= d and promoted != d)):
        stage = min(stage + 1, 5)
        promoted = d
        due = shift(d, [1, 1, 3, 7, 15, 30][stage])
    put(
        c,
        progress,
        {"uid": u, "wid": wid},
        stage=stage,
        due=due,
        promoted=promoted,
        objective_days=sorted(days),
    )
    c.execute(
        events.insert().values(id=eid, uid=u, wid=wid, day=d, kind=kind, grade=grade)
    )


def study_answer(c, u, sid, cursor, grade):
    s = one(c, sessions, id=sid, uid=u)
    if not s:
        raise HTTPException(404, "会话不存在")
    if s["day"] != today(c):
        raise HTTPException(409, "学习日已更新，请返回首页开启今天的任务")
    if cursor != s["cursor"] or cursor >= len(s["queue"]):
        return s
    wid = s["queue"][cursor]
    queue = s["queue"][:]
    seen = s["seen"][:]
    again = wid in seen
    record(c, u, wid, grade, sid + "-" + str(cursor), s["kind"], repeat=again)
    if not again:
        seen.append(wid)
    if grade < 2 and queue.count(wid) < 3:
        queue.insert(cursor + 3, wid)
    c.execute(
        sessions.update()
        .filter_by(id=sid)
        .values(queue=queue, seen=seen, cursor=cursor + 1)
    )
    return one(c, sessions, id=sid)


def overview(c, u):
    d = today(c)
    tasks = plan(c, u, d)
    ev = rows(c, events, uid=u)
    ps = rows(c, progress, uid=u)
    wrongs = rows(c, wrong, uid=u, cleared=0)
    active = {r["wid"] for r in wrongs}
    opts = settings(c, u)
    master = sum(mastered(p, active) for p in ps)
    peak = max(master, one(c, users, id=u)["peak"])
    c.execute(users.update().filter_by(id=u).values(peak=peak))
    monday = shift(d, -date.fromisoformat(d).weekday())
    week = [
        len({e["wid"] for e in ev if e["day"] == shift(monday, i)}) for i in range(7)
    ]
    answered = [e for e in ev if e["kind"] == "exam"]

    def acc(es):
        return round(100 * sum(e["grade"] == 2 for e in es) / len(es)) if es else None

    days = {e["day"] for e in ev if e["kind"] != "exam"} | {
        x["day"] for x in rows(c, exams, uid=u, done=1)
    }
    check = d if d in days else shift(d, -1)
    streak = 0
    while check in days:
        streak += 1
        check = shift(check, -1)
    left = {
        k: len(set(v) - {e["wid"] for e in ev if e["kind"] == k and e["day"] == d})
        for k, v in tasks.items()
    }
    practiced = {
        q["wid"]
        for x in rows(c, exams, uid=u, day=d, mode="wrong")
        for q in x["questions"]
        if q["correct"] is not None
    }
    left["wrong"] = len(active.intersection(tasks["wrong"]) - practiced)
    today_exams = rows(c, exams, uid=u, day=d)
    daily = [x for x in today_exams if x["mode"] == "daily"]
    left["quiz"] = (
        10 if not daily else sum(q["answer"] is None for q in daily[0]["questions"])
    )
    activity = sorted(days)
    best = chain = 0
    last = ""
    for day in activity:
        chain = chain + 1 if last == shift(day, -1) else 1
        best = max(best, chain)
        last = day
    items = rows(c, content)
    conditions = {r["item"]: r for r in rows(c, rules)}
    daily_pool = [
        x["id"] for x in items if conditions.get(x["id"], {}).get("trigger") == "daily"
    ]
    daily_id = random.Random(u + d).choice(daily_pool) if daily_pool else None
    perfect = any(
        x["done"] and all(q["correct"] for q in x["questions"])
        for x in rows(c, exams, uid=u)
    )
    for item in items:
        rule = conditions.get(item["id"], {})
        trigger = rule.get("trigger", "master")
        yes = {
            "master": peak >= item["threshold"],
            "streak": best >= item["threshold"],
            "date": d == rule.get("target"),
            "perfect": perfect,
            "daily": daily_id == item["id"],
            "tasks": not any(left.values()) and bool(daily and daily[0]["done"]),
        }[trigger]
        if yes and not one(c, rewards, uid=u, item=item["id"]):
            c.execute(rewards.insert().values(uid=u, item=item["id"], redeemed=0))
    unlocked = [
        dict(
            one(c, content, id=r["item"]),
            media=conditions.get(r["item"], {}).get("media", ""),
            redeemed=r["redeemed"],
        )
        for r in rows(c, rewards, uid=u)
    ]
    return dict(
        offlineOwner=sha256(u.encode()).hexdigest(),
        activeExams=[
            dict(
                id=x["id"],
                mode=x["mode"],
                answered=sum(q["answer"] is not None for q in x["questions"]),
                count=len(x["questions"]),
            )
            for x in today_exams
            if not x["done"]
        ],
        reviewed=any(e["kind"] == "review" for e in ev),
        activity=activity,
        bestStreak=best,
        tasks=tasks,
        left=left,
        settings=opts,
        total=len(ps),
        master=master,
        peak=peak,
        streak=streak,
        week=week,
        weekly=len({e["wid"] for e in ev if e["day"] >= monday}),
        accuracy=acc(answered),
        todayAccuracy=acc([e for e in answered if e["day"] == d]),
        tomorrow=sum(p["due"] == shift(d, 1) for p in ps),
        wrong=wrongs,
        unlocked=unlocked,
        bookmarks=rows(c, marks, uid=u),
        notes=rows(c, notes, uid=u),
        learned=[p["wid"] for p in ps],
        mastered=[p["wid"] for p in ps if mastered(p, active)],
        history=[
            {
                "mode": x["mode"],
                "day": x["day"],
                "id": x["id"],
                "correct": sum(q["correct"] is True for q in x["questions"]),
                "total": len(x["questions"]),
            }
            for x in rows(c, exams, uid=u, done=1)
        ],
    )


TYPES = ["英译中", "中译英", "听音辨词", "拼写", "例句填空", "看图识词"]
PICTURES = {"compressor": "compressor.png", "expansion valve": "valve.png"}


def norm(s):
    return " ".join(unicodedata.normalize("NFKC", s).casefold().split())


def make_exam(c, u, mode, count, scope, category, types):
    d = today(c)
    old = rows(c, exams, uid=u, mode=mode, day=d)
    if mode == "daily" and old:
        return old[0]
    accent = settings(c, u)["accent"]
    ws = rows(c, words)
    pool = ws[:]
    if scope == "favorite":
        ids = {x["wid"] for x in rows(c, marks, uid=u)}
    elif scope == "wrong":
        ids = {x["wid"] for x in rows(c, wrong, uid=u, cleared=0)}
    elif scope == "learned":
        ids = {x["wid"] for x in rows(c, progress, uid=u)}
    else:
        ids = None
    if mode == "daily":
        ids = {x["wid"] for x in rows(c, progress, uid=u)}
    if mode == "week":
        ids = {
            x["wid"]
            for x in rows(c, events, uid=u)
            if x["day"] >= shift(d, -date.fromisoformat(d).weekday())
        }
    pool = [
        w
        for w in pool
        if (ids is None or w["id"] in ids)
        and (not category or category == w["category"])
    ]
    random.shuffle(pool)
    if mode == "daily":
        recent = {x["wid"] for x in rows(c, events, uid=u, day=d)}
        weak = {x["wid"] for x in rows(c, wrong, uid=u, cleared=0)}
        pool.sort(key=lambda x: (x["id"] not in recent, x["id"] not in weak))
        if not pool:
            raise HTTPException(400, "先学习一个新词，再来参加每日小考")
    bank = {q["wid"]: q for q in rows(c, curated, published=1)}
    if types == ["例句填空"]:
        pool.sort(key=lambda w: w["id"] not in bank)
    qs = []
    for w in pool:
        if len(qs) >= count:
            break
        kind = (
            types[len(qs) % len(types)]
            if types
            else [
                "英译中",
                "中译英",
                "英译中",
                "听音辨词",
                "中译英",
                "拼写",
                "英译中",
                "中译英",
                "听音辨词",
                "例句填空",
            ][len(qs) % 10]
        )
        audio = media(w, accent) if kind == "听音辨词" else ""

        pic = (
            w["picture"]
            or mapping("equipment").get(w["id"])
            or (("/static/art/" + PICTURES[w["term"]]) if w["term"] in PICTURES else "")
        )
        pattern = r"(?<!\w)" + re.escape(w["term"]) + r"(?!\w)"
        if (
            kind == "听音辨词"
            and not audio
            or kind == "看图识词"
            and not pic
            or kind == "例句填空"
            and w["id"] not in bank
            and not re.search(pattern, w["en"], re.I)
        ):
            continue
        prompt = {
            "英译中": w["term"],
            "中译英": w["meaning"],
            "听音辨词": "听发音，选择对应的英文术语",
            "看图识词": "图中是哪种设备？",
            "拼写": w["meaning"],
            "例句填空": re.sub(pattern, "______", w["en"], flags=re.I),
        }[kind]
        key = "meaning" if kind == "英译中" else "term"
        solution = w[key]
        choices = []
        if kind != "拼写":
            others = ws[:]
            random.shuffle(others)
            others.sort(key=lambda x: x["category"] != w["category"])
            labels = [solution]
            used = set(re.split("[；;/]", w["meaning"]))
            for x in others:
                meanings = set(re.split("[；;/]", x["meaning"]))
                if (
                    used & meanings
                    or x[key] in labels
                    or x["id"] == w["id"]
                    or norm(x["term"]) == norm(w["term"])
                ):
                    continue
                labels.append(x[key])
                used.update(meanings)
                if len(labels) == 4:
                    break
            random.shuffle(labels)
            choices = labels
        explanation = w["term"] + " · " + w["meaning"] + "。" + w["note"]
        if kind == "例句填空" and w["id"] in bank:
            edited = bank[w["id"]]
            prompt = edited["prompt"]
            choices = [solution, *edited["options"]]
            random.shuffle(choices)
            explanation = edited["explanation"]
        qs.append(
            dict(
                wid=w["id"],
                type=kind,
                category=w["category"],
                prompt=prompt,
                choices=choices,
                solution=solution,
                answer=None,
                correct=None,
                explain=explanation,
                audio=audio,
                picture=pic if kind == "看图识词" else "",
            )
        )
    if not qs:
        raise HTTPException(400, "当前范围还没有可用题目")
    e = dict(
        id=uuid4().hex,
        uid=u,
        day=d,
        mode=mode,
        questions=qs,
        cursor=0,
        seconds=0,
        done=0,
    )
    c.execute(exams.insert().values(**e))
    return e


def public_exam(e):
    qs = []
    for q in e["questions"]:
        hidden = ["wid"] if q["correct"] is not None else ["wid", "solution", "explain"]
        qs.append({k: v for k, v in q.items() if k not in hidden})
        if q["correct"] is not None:
            qs[-1]["wid"] = q["wid"]
    return {k: v for k, v in e.items() if k not in ("uid", "questions")} | {
        "questions": qs
    }


def grade_question(c, u, e, i, day=None):
    q = e["questions"][i]
    if q["correct"] is not None:
        return
    ok = norm(q["answer"]) == norm(q["solution"])
    q["correct"] = ok
    record(
        c,
        u,
        q["wid"],
        2 if ok else 0,
        e["id"] + "-" + str(i),
        "exam",
        objective=True,
        day=day,
    )
    keys = {"uid": u, "wid": q["wid"]}
    r = one(c, wrong, **keys)
    if not ok:
        hist = r["history"][:] if r else []
        hist.append(dict(q, day=day or today(c)))
        put(
            c,
            wrong,
            keys,
            count=(r["count"] if r else 0) + 1,
            days=[],
            streak=0,
            cleared=0,
            history=hist,
        )
    elif r and not r["cleared"]:
        days = sorted(set(r["days"] + [day or today(c)]))
        streak = r["streak"] + 1
        put(
            c,
            wrong,
            keys,
            streak=streak,
            days=days,
            cleared=int(streak >= 3 and len(days) >= 2),
        )
