import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import (
    JSON,
    BigInteger,
    Column,
    Integer,
    Index,
    MetaData,
    String,
    Table,
    Text,
    create_engine,
    select,
)

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
url = os.getenv("DATABASE_URL", "sqlite:///" + str(ROOT / "data/chill.db"))
engine = create_engine(
    url,
    pool_pre_ping=True,
    **({"isolation_level": "READ COMMITTED"} if url.startswith("mysql") else {}),
)
if url.startswith("sqlite"):
    from sqlalchemy import event

    @event.listens_for(engine, "connect")
    def configure_sqlite(conn, _):
        conn.isolation_level = None
        conn.execute("PRAGMA busy_timeout=10000")

    @event.listens_for(engine, "begin")
    def begin_sqlite(conn):
        conn.exec_driver_sql("BEGIN IMMEDIATE")


md = MetaData()


def key(name, size=64):
    return Column(name, String(size), primary_key=True)


def col(name, typ=String(80), default=None):
    return Column(name, typ, default=default)


words = Table(
    "words",
    md,
    key("id"),
    col("category"),
    col("term", String(255)),
    col("meaning", Text),
    col("uk", Text),
    col("us", Text),
    col("abbr", Text),
    col("note", Text),
    col("en", Text),
    col("zh", Text),
    col("level"),
    col("aliases", Text),
    col("sources", Text),
    col("basis", Text),
    col("picture", Text),
)
indexes = Table("lexicon_indexes", md, key("kind"), col("rows", JSON))
users = Table("users", md, key("id"), col("settings", JSON), col("peak", Integer, 0))
tokens = Table("login_tokens", md, key("digest"), col("uid"), col("expires", Integer))
progress = Table(
    "word_progress",
    md,
    key("uid"),
    key("wid"),
    col("stage", Integer),
    col("due"),
    col("promoted"),
    col("objective_days", JSON),
)
plans = Table("plans", md, key("uid"), key("day"), col("tasks", JSON))
sessions = Table(
    "study_sessions",
    md,
    key("id"),
    col("uid"),
    col("day"),
    col("kind"),
    col("queue", JSON),
    col("seen", JSON),
    col("cursor", Integer),
)
events = Table(
    "learning_events",
    md,
    key("id"),
    col("uid"),
    col("wid"),
    col("day"),
    col("kind"),
    col("grade", Integer),
    col("occurred_at", BigInteger, 0),
    col("source", String(12), "online"),
)
Index(
    "ix_learning_word_timeline",
    events.c.uid,
    events.c.wid,
    events.c.day,
    events.c.occurred_at,
)
exams = Table(
    "exams",
    md,
    key("id"),
    col("uid"),
    col("day"),
    col("mode"),
    col("questions", JSON),
    col("cursor", Integer),
    col("seconds", Integer),
    col("done", Integer),
    col("finished_day"),
    col("correct_count", Integer),
    col("question_count", Integer),
)
wrong = Table(
    "wrong_items",
    md,
    key("uid"),
    key("wid"),
    col("count", Integer),
    col("streak", Integer),
    col("days", JSON),
    col("cleared", Integer),
    col("history", JSON),
)
marks = Table("bookmarks", md, key("uid"), key("wid"), key("folder"))
notes = Table("notes", md, key("uid"), key("wid"), col("body", Text))
content = Table(
    "content", md, key("id"), col("kind"), col("body", Text), col("threshold", Integer)
)
rewards = Table("unlocks", md, key("uid"), key("item"), col("redeemed", Integer, 0))


def rows(c, t, **filters):
    return [dict(r) for r in c.execute(select(t).filter_by(**filters)).mappings()]


def one(c, t, **filters):
    item = c.execute(select(t).filter_by(**filters)).mappings().first()
    return dict(item) if item else None


def put(c, t, keys, **values):
    if one(c, t, **keys):
        c.execute(t.update().filter_by(**keys).values(**values))
    else:
        c.execute(t.insert().values(**keys, **values))


rules = Table(
    "content_rules", md, key("item"), col("trigger"), col("target"), col("media", Text)
)

curated = Table(
    "curated_questions",
    md,
    key("wid"),
    col("prompt", Text),
    col("options", JSON),
    col("explanation", Text),
    col("published", Integer, 0),
)
