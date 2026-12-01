import os
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from hashlib import sha256
from uuid import uuid4
from sqlalchemy import case, distinct, func, select
from fastapi import HTTPException
import secrets
import time
from typing import Literal

import httpx
from fastapi import Body, Depends, FastAPI, Header
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .db import (
    ROOT,
    curated,
    content,
    engine,
    events,
    exams,
    indexes,
    marks,
    notes,
    one,
    put,
    rewards,
    rows,
    rules,
    tokens,
    users,
    words,
    wrong,
)
from . import learning
from .learning import (
    classify_offline_study,
    catalog_version,
    touch_catalog,
    grade_question,
    make_exam,
    media,
    overview,
    record,
    public_exam,
    settings,
    study,
    study_answer,
    today,
)

app = FastAPI(title="制冷空调词汇学习")
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv(
        "WEB_ORIGINS",
        "http://localhost:4173,http://127.0.0.1:4173,http://localhost:4174,http://127.0.0.1:4174",
    ).split(","),
    allow_methods=["*"],
    allow_headers=["*"],
)
(ROOT / "data/media").mkdir(exist_ok=True, parents=True)
app.mount("/media", StaticFiles(directory=ROOT / "data/media"), name="media")


def db():
    with engine.begin() as conn:
        conn.info.pop("study_zone", None)
        yield conn


def identity(authorization: str = Header(""), c=Depends(db, scope="function")):
    t = one(
        c,
        tokens,
        digest=sha256(authorization.removeprefix("Bearer ").encode()).hexdigest(),
    )
    if (
        not t
        or t["expires"] < time.time()
        or (
            t["uid"].startswith("dev-")
            and not (
                os.getenv("APP_ENV") == "development" and os.getenv("DEV_LOGIN") == "1"
            )
        )
    ):
        raise HTTPException(401, "请重新登录")
    prefs = c.execute(
        select(users.c.settings).filter_by(id=t["uid"]).with_for_update()
    ).scalar_one()
    c.info["study_zone"] = prefs.get("timezone", "Asia/Shanghai")
    return t["uid"]


def admin(authorization: str = Header("")):
    key = os.getenv("ADMIN_TOKEN")
    if not key or not secrets.compare_digest(authorization, "Bearer " + key):
        raise HTTPException(403, "管理员身份无效")


class Login(BaseModel):
    code: str = ""
    device: str = Field(default="", max_length=100)


@app.post("/api/login")
def login(body: Login, c=Depends(db, scope="function")):
    if body.code:
        try:
            r = httpx.get(
                "https://api.weixin.qq.com/sns/jscode2session",
                params=dict(
                    appid=os.environ["WX_APP_ID"],
                    secret=os.environ["WX_APP_SECRET"],
                    js_code=body.code,
                    grant_type="authorization_code",
                ),
                timeout=10,
            ).json()
            uid = "wx-" + r["openid"]
        except (KeyError, httpx.HTTPError, ValueError):
            raise HTTPException(401, "微信登录失败，请检查应用配置后重试")
    elif (
        os.getenv("APP_ENV") == "development"
        and os.getenv("DEV_LOGIN") == "1"
        and len(body.device) >= 24
    ):
        uid = "dev-" + sha256(body.device.encode()).hexdigest()[:48]
    else:
        raise HTTPException(401, "需要微信登录")
    if engine.dialect.name == "mysql":
        from sqlalchemy.dialects.mysql import insert

        stmt = insert(users).values(id=uid, settings={}, peak=0)
        c.execute(stmt.on_duplicate_key_update(id=stmt.inserted.id))
    elif not one(c, users, id=uid):
        c.execute(users.insert().values(id=uid, settings={}, peak=0))
    tok = secrets.token_urlsafe(32)
    c.execute(
        tokens.insert().values(
            digest=sha256(tok.encode()).hexdigest(),
            uid=uid,
            expires=int(time.time()) + 2592000,
        )
    )
    return {"token": tok}


@app.post("/api/logout")
def logout(
    authorization: str = Header(""),
    u=Depends(identity),
    c=Depends(db, scope="function"),
):
    c.execute(
        tokens.delete().filter_by(
            digest=sha256(authorization.removeprefix("Bearer ").encode()).hexdigest(),
            uid=u,
        )
    )
    return True


@app.get("/api/overview")
def home(u=Depends(identity), c=Depends(db, scope="function")):
    return overview(c, u)


@app.get("/api/catalog")
def catalog(u=Depends(identity), c=Depends(db, scope="function")):
    version = catalog_version(c)
    items = rows(c, words)
    pictures = mapping("equipment")
    for w in items:
        w["picture"] = w["picture"] or pictures.get(w["id"], "")
    return {
        "version": version,
        "words": items,
        "categoryArt": mapping("categories"),
        "sources": (one(c, indexes, kind="sources") or {"rows": []})["rows"],
        "pairs": one(c, indexes, kind="pairs")["rows"],
        "abbr": one(c, indexes, kind="abbreviations")["rows"],
    }


@app.get("/api/audio/{wid}/{kind}")
def pronunciation(
    wid: str, kind: Literal["uk", "us", "example"], c=Depends(db, scope="function")
):
    w = one(c, words, id=wid)
    url = media(w, kind) if w else ""
    if not url:
        raise HTTPException(404, "该发音暂未生成")
    return {"url": url}


class OfflineAction(BaseModel):
    id: str = Field(pattern=r"^[a-z0-9-]{12,48}$")
    wid: str = Field(max_length=64)
    at: int = Field(gt=0, le=4102444800000)
    kind: Literal["study", "spelling"]
    grade: Literal[0, 1, 2] = 0
    answer: str = Field(default="", max_length=512)


class OfflineBatch(BaseModel):
    owner: str = Field(max_length=64)
    actions: list[OfflineAction] = Field(min_length=1, max_length=50)


@app.post("/api/offline/sync")
def sync_offline(
    batch: OfflineBatch, u=Depends(identity), c=Depends(db, scope="function")
):
    owner = sha256(u.encode()).hexdigest()
    if owner != batch.owner:
        raise HTTPException(409, "请切换回保存离线记录的账号")
    for action in sorted(batch.actions, key=lambda a: (a.at, a.id)):
        sid = sha256((owner + ":" + action.id).encode()).hexdigest()[:40]
        eid = sid + "-0"
        if one(c, events, uid=u, id=eid):
            continue
        w = one(c, words, id=action.wid)
        if not w:
            raise HTTPException(400, "未知词条")
        when = min(action.at / 1000, time.time())
        day = (
            datetime.fromtimestamp(when, timezone.utc)
            .astimezone(ZoneInfo(c.info["study_zone"]))
            .date()
            .isoformat()
        )
        at = min(action.at, int(when * 1000 + 0.5))
        if action.kind == "study":
            if day == learning.today(c):
                learning.plan(c, u, day)
            record(
                c,
                u,
                w["id"],
                action.grade,
                eid,
                "new",
                day=day,
                at=at,
                source="offline",
            )
        else:
            q = dict(
                wid=w["id"],
                type="拼写",
                category=w["category"],
                prompt=w["meaning"],
                solution=w["term"],
                choices=[],
                answer=action.answer,
                correct=None,
                explain=w["note"],
                audio="",
                picture="",
            )
            practice = dict(id=sid, mode="offline", questions=[q])
            grade_question(c, u, practice, 0, day=day, at=at)
        classify_offline_study(c, u, w["id"])
    return {"accepted": [a.id for a in batch.actions]}


class Prefs(BaseModel):
    new: Literal[5, 10, 15, 20, 30] = 30
    review: Literal[0, 15, 30, 50] = 15
    accent: Literal["uk", "us"] = "uk"
    speed: Literal[0.75, 1, 1.25] = 1
    memory: bool = False
    timezone: Literal[
        "Asia/Shanghai", "Asia/Tokyo", "Europe/London", "America/New_York"
    ] = "Asia/Shanghai"
    preferred: list[str] = Field(default_factory=list, max_length=25)
    reduce: bool = True
    remind: bool = False
    reminder: str = Field(default="20:00", pattern=r"^([01][0-9]|2[0-3]):[0-5][0-9]$")
    name: str = Field(default="梦聪", min_length=1, max_length=20)


@app.put("/api/settings")
def prefs(p: Prefs, u=Depends(identity), c=Depends(db, scope="function")):
    c.execute(
        users.update().filter_by(id=u).values(settings=settings(c, u) | p.model_dump())
    )
    return True


class Mark(BaseModel):
    folder: str = Field(default="我的收藏", min_length=1, max_length=48)
    enabled: bool = True


def ensure_word(c, wid):
    if not one(c, words, id=wid):
        raise HTTPException(404, "词条不存在")


@app.put("/api/favorite/{wid}")
def favorite(wid: str, p: Mark, u=Depends(identity), c=Depends(db, scope="function")):
    ensure_word(c, wid)
    keys = dict(uid=u, wid=wid, folder=p.folder)
    if p.enabled and not one(c, marks, **keys):
        c.execute(marks.insert().values(**keys))
    if not p.enabled:
        c.execute(marks.delete().filter_by(**keys))
    return True


@app.put("/api/note/{wid}")
def note(
    wid: str,
    body: str = Body(embed=True, max_length=4000),
    u=Depends(identity),
    c=Depends(db, scope="function"),
):
    ensure_word(c, wid)
    if body.strip():
        put(c, notes, dict(uid=u, wid=wid), body=body.strip())
    else:
        c.execute(notes.delete().filter_by(uid=u, wid=wid))
    return True


@app.post("/api/study")
def begin_study(
    kind: str = Body(embed=True, max_length=60),
    u=Depends(identity),
    c=Depends(db, scope="function"),
):
    return study(c, u, kind)


class Rating(BaseModel):
    cursor: int = Field(ge=0)
    grade: Literal[0, 1, 2]


@app.post("/api/study/{sid}")
def rate(sid: str, p: Rating, u=Depends(identity), c=Depends(db, scope="function")):
    return study_answer(c, u, sid, p.cursor, p.grade)


class Setup(BaseModel):
    mode: Literal["daily", "week", "topic", "custom", "wrong"] = "daily"
    count: int = Field(default=10, ge=1, le=50)
    scope: Literal["all", "favorite", "learned", "wrong"] = "all"
    category: str = ""
    types: list[
        Literal["英译中", "中译英", "听音辨词", "拼写", "例句填空", "看图识词"]
    ] = []


@app.post("/api/exams")
def begin_exam(p: Setup, u=Depends(identity), c=Depends(db, scope="function")):
    return public_exam(
        make_exam(
            c,
            u,
            p.mode,
            10 if p.mode == "daily" else p.count,
            p.scope,
            p.category,
            p.types,
        )
    )


def owned(c, u, sid):
    e = one(c, exams, id=sid, uid=u)
    if not e:
        raise HTTPException(404, "考试不存在")
    return e


@app.get("/api/exams/{sid}")
def resume_exam(sid: str, u=Depends(identity), c=Depends(db, scope="function")):
    return public_exam(owned(c, u, sid))


class Action(BaseModel):
    index: int = Field(ge=0)
    answer: str | None = Field(default=None, max_length=1024)
    seconds: int = Field(default=0, ge=0, le=86400)
    submit: bool = False


@app.post("/api/exams/{sid}")
def answer(sid: str, p: Action, u=Depends(identity), c=Depends(db, scope="function")):
    e = owned(c, u, sid)
    if e["done"]:
        return public_exam(e)
    if p.index >= len(e["questions"]):
        raise HTTPException(400, "题号无效")
    q = e["questions"][p.index]
    if p.answer is not None and q["correct"] is None:
        if not p.answer.strip() or q["choices"] and p.answer not in q["choices"]:
            raise HTTPException(400, "请选择有效答案")
        q["answer"] = p.answer.strip()
        if e["mode"] in ("daily", "wrong", "topic"):
            grade_question(c, u, e, p.index)
    if p.submit:
        if any(x["answer"] is None for x in e["questions"]):
            raise HTTPException(400, "请先完成全部题目")
        for i in range(len(e["questions"])):
            grade_question(c, u, e, i)
        e["done"] = 1
        e["finished_day"] = learning.today(c)
        e["question_count"] = len(e["questions"])
        e["correct_count"] = sum(q["correct"] is True for q in e["questions"])
    e["seconds"] = max(e["seconds"], p.seconds)
    e["cursor"] = p.index
    c.execute(
        exams.update()
        .filter_by(id=sid)
        .values(
            **{
                k: e[k]
                for k in [
                    "seconds",
                    "cursor",
                    "questions",
                    "done",
                    "finished_day",
                    "question_count",
                    "correct_count",
                ]
            }
        )
    )
    return public_exam(e)


@app.get("/api/admin/usage", dependencies=[Depends(admin)])
def admin_usage(days: int = 7, c=Depends(db, scope="function")):
    if days not in (1, 7, 30):
        raise HTTPException(422, "统计周期须为 1、7 或 30 天")
    now = datetime.now(ZoneInfo("Asia/Shanghai"))
    end = now.date()
    start = end - timedelta(days=days - 1)
    first, last = start.isoformat(), end.isoformat()
    e = events.c
    metrics = [
        func.count(distinct(e.uid)).label("active"),
        func.count(distinct(case((e.kind == "new", e.wid)))).label("newWords"),
        func.count(case((e.kind == "new", 1))).label("newRatings"),
        func.count(case((~e.kind.in_(["new", "exam", "spelling"]), 1))).label(
            "reviews"
        ),
        func.count(case((e.kind == "spelling", 1))).label("spelling"),
        func.count(case((e.kind.in_(("exam", "spelling")), 1))).label("answers"),
        func.count(case((e.kind.in_(("exam", "spelling")) & (e.grade == 2), 1))).label(
            "correct"
        ),
    ]
    stats = select(*metrics).where(e.day.between(first, last))
    summary = dict(c.execute(stats).mappings().one())
    empty = dict.fromkeys(summary, 0)

    def grouped(column):
        records = c.execute(
            stats.add_columns(column.label("key")).group_by(column)
        ).mappings()
        return {r["key"]: {k: r[k] for k in metrics_keys} for r in records}

    metrics_keys = tuple(summary)
    by_day, by_user = grouped(e.day), grouped(e.uid)
    finishes = c.execute(
        select(exams.c.uid, exams.c.finished_day, func.count())
        .where(
            exams.c.done == 1,
            exams.c.mode != "offline",
            exams.c.finished_day.between(first, last),
        )
        .group_by(exams.c.uid, exams.c.finished_day)
    ).all()
    active_pairs = set(
        c.execute(select(e.uid, e.day).where(e.day.between(first, last)).distinct())
    )
    for uid, day, count in finishes:
        active_pairs.add((uid, day))
        for group, key in ((by_day, day), (by_user, uid)):
            bucket = group.setdefault(key, dict(empty))
            bucket["finished"] = bucket.get("finished", 0) + count
    summary["active"] = len({uid for uid, _ in active_pairs})
    summary["finished"] = sum(count for _, _, count in finishes)
    empty["finished"] = 0
    accounts = []
    for uid in c.execute(select(users.c.id)).scalars():
        accounts.append(
            dict(
                account=sha256(uid.encode()).hexdigest()[:10],
                **(empty | by_user.get(uid, {})),
            )
        )
    accounts.sort(
        key=lambda x: (-(x["newRatings"] + x["reviews"] + x["answers"]), x["account"])
    )
    summary["accounts"] = len(accounts)
    daily = []
    for offset in range(days):
        day = (end - timedelta(days=offset)).isoformat()
        bucket = empty | by_day.get(day, {})
        bucket["active"] = sum(d == day for _, d in active_pairs)
        daily.append(dict(day=day, **bucket))
    return dict(
        summary=summary,
        daily=daily,
        accounts=accounts,
        updated=now.strftime("%Y-%m-%d %H:%M"),
    )


@app.get("/api/admin", dependencies=[Depends(admin)])
def manage(c=Depends(db, scope="function")):
    return {
        "words": rows(c, words),
        "indexes": {
            k: one(c, indexes, kind=k)["rows"] for k in ("abbreviations", "pairs")
        },
        "coverage": {
            "设备专图": len(mapping("equipment")),
            "分类图": len(mapping("categories")),
            "音频文件": len(list((ROOT / "data/media/audio").glob("*.mp3"))),
        },
        "content": [x | (one(c, rules, item=x["id"]) or {}) for x in rows(c, content)],
    }


class Edit(BaseModel):
    meaning: str = Field(min_length=1, max_length=500)
    note: str = Field(min_length=1, max_length=3000)
    picture: str = Field(
        default="",
        pattern=r"^(|/media/[a-zA-Z0-9_./-]+|https://[^\s]+)$",
        max_length=1000,
    )


@app.put("/api/admin/words/{wid}", dependencies=[Depends(admin)])
def edit(wid: str, p: Edit, c=Depends(db, scope="function")):
    ensure_word(c, wid)
    c.execute(words.update().filter_by(id=wid).values(**p.model_dump()))
    touch_catalog(c)
    return True


class Message(BaseModel):
    trigger: Literal["master", "date", "streak", "perfect", "daily", "tasks"] = "master"
    target: str = Field(default="", max_length=30)
    media: str = Field(
        default="",
        pattern=r"^(|/media/[a-zA-Z0-9_./-]+|https://[^\s]+)$",
        max_length=1000,
    )
    kind: Literal["message", "reward"]
    body: str = Field(min_length=1, max_length=500)
    threshold: int = Field(ge=0, le=1020)


@app.put("/api/admin/content/{cid}", dependencies=[Depends(admin)])
def message(cid: str, p: Message, c=Depends(db, scope="function")):
    if p.trigger == "date":
        try:
            date.fromisoformat(p.target)
        except ValueError:
            raise HTTPException(400, "日期格式应为 YYYY-MM-DD")
    put(
        c,
        content,
        dict(id=cid[:64]),
        **p.model_dump(include={"kind", "body", "threshold"}),
    )
    put(
        c,
        rules,
        dict(item=cid[:64]),
        **p.model_dump(include={"trigger", "target", "media"}),
    )
    return True


@app.post("/api/redeem/{cid}")
def redeem(cid: str, u=Depends(identity), c=Depends(db, scope="function")):
    r = one(c, rewards, uid=u, item=cid)
    rule = one(c, rules, item=cid)
    if r and not r["redeemed"] and rule and rule["trigger"] == "perfect":
        eligible = c.scalar(
            select(exams.c.id)
            .where(
                exams.c.uid == u,
                exams.c.done == 1,
                exams.c.mode != "offline",
                exams.c.question_count > 0,
                exams.c.question_count == exams.c.correct_count,
            )
            .limit(1)
        )
        if not eligible:
            raise HTTPException(400, "完成一次满分测验即可解锁")
    if not r or one(c, content, id=cid)["kind"] != "reward":
        raise HTTPException(400, "奖励尚未解锁")
    c.execute(
        rewards.update()
        .filter_by(uid=u, item=cid)
        .values(redeemed=max(1, r["redeemed"]))
    )
    return True


from fastapi import File, UploadFile

from .media import mapping, upload_image


@app.post("/api/avatar")
def avatar(
    file: UploadFile = File(), u=Depends(identity), c=Depends(db, scope="function")
):
    url = upload_image(file.file.read(3_000_001))
    c.execute(
        users.update().filter_by(id=u).values(settings=settings(c, u) | {"avatar": url})
    )
    return {"url": url}


@app.post("/api/admin/media", dependencies=[Depends(admin)])
def publish_media(file: UploadFile = File()):
    return {"url": upload_image(file.file.read(3_000_001))}


@app.get("/api/admin/claims", dependencies=[Depends(admin)])
def list_claims(c=Depends(db, scope="function")):
    return [
        dict(
            user=r["uid"],
            item=r["item"],
            state=r["redeemed"],
            body=one(c, content, id=r["item"])["body"],
        )
        for r in rows(c, rewards)
        if r["redeemed"]
    ]


@app.post("/api/admin/claims/{uid}/{item}", dependencies=[Depends(admin)])
def confirm_claim(uid: str, item: str, c=Depends(db, scope="function")):
    r = one(c, rewards, uid=uid, item=item)
    if not r or not r["redeemed"]:
        raise HTTPException(404, "没有待核销申请")
    c.execute(rewards.update().filter_by(uid=uid, item=item).values(redeemed=2))
    return True


@app.get("/api/wrong")
def wrong_history(u=Depends(identity), c=Depends(db, scope="function")):
    return rows(c, wrong, uid=u)


@app.post("/api/wrong/{wid}/retry")
def retry_original(wid: str, u=Depends(identity), c=Depends(db, scope="function")):
    item = one(c, wrong, uid=u, wid=wid)
    if not item:
        raise HTTPException(404, "没有历史错题")
    q = dict(item["history"][-1], answer=None, correct=None)
    for key in ("day", "at", "event"):
        q.pop(key, None)
    e = dict(
        id=uuid4().hex,
        uid=u,
        day=today(c),
        mode="wrong",
        questions=[q],
        question_count=1,
        cursor=0,
        seconds=0,
        done=0,
    )
    c.execute(exams.insert().values(**e))
    return public_exam(e)


class FolderChange(BaseModel):
    name: str = Field(min_length=1, max_length=48)
    previous: str = Field(default="", max_length=48)
    remove: bool = False


@app.put("/api/folders")
def folders(p: FolderChange, u=Depends(identity), c=Depends(db, scope="function")):
    opts = settings(c, u)
    names = set(opts["folders"]) | {x["folder"] for x in rows(c, marks, uid=u)}
    if p.previous == "我的收藏" or p.name == "全部":
        raise HTTPException(400, "此分组名称已保留")
    if p.previous:
        if p.previous not in names:
            raise HTTPException(404, "分组不存在")
        old = rows(c, marks, uid=u, folder=p.previous)
        if not p.remove and p.name in names and p.name != p.previous:
            raise HTTPException(409, "该组名已存在")
        c.execute(marks.delete().filter_by(uid=u, folder=p.previous))
        names.discard(p.previous)
        if not p.remove:
            for item in old:
                c.execute(marks.insert().values(**(item | {"folder": p.name})))
    if not p.remove:
        names.add(p.name)
    c.execute(
        users.update()
        .filter_by(id=u)
        .values(settings=opts | {"folders": sorted(names)})
    )
    return True


@app.delete("/api/favorite/{wid}")
def unfavorite(wid: str, u=Depends(identity), c=Depends(db, scope="function")):
    c.execute(marks.delete().filter_by(uid=u, wid=wid))
    return True


class IndexEdit(BaseModel):
    position: int = Field(ge=0)
    old: list[str | int | None]
    values: list[str | int | None]


@app.put("/api/admin/index/{kind}", dependencies=[Depends(admin)])
def edit_index(
    kind: Literal["abbreviations", "pairs"],
    p: IndexEdit,
    c=Depends(db, scope="function"),
):
    arr = c.execute(
        select(indexes.c.rows).filter_by(kind=kind).with_for_update()
    ).scalar_one()
    if p.position >= len(arr) or arr[p.position] != p.old:
        raise HTTPException(409, "资料已变更，请刷新后重试")
    n = 7 if kind == "abbreviations" else 8
    if len(p.values) != n or any(len(str(v)) > 3000 for v in p.values):
        raise HTTPException(400, "资料字段无效")
    for wid in str(p.values[5 if kind == "abbreviations" else 6]).split(","):
        ensure_word(c, wid.strip())
    arr[p.position] = p.values
    c.execute(indexes.update().filter_by(kind=kind).values(rows=arr))
    touch_catalog(c)
    return True


class EditorialQuestion(BaseModel):
    prompt: str = Field(min_length=5, max_length=1500)
    distractors: list[str] = Field(min_length=3, max_length=3)
    explanation: str = Field(min_length=1, max_length=2500)
    published: bool = False


@app.get("/api/admin/questions", dependencies=[Depends(admin)])
def question_bank(c=Depends(db, scope="function")):
    return rows(c, curated)


@app.put("/api/admin/questions/{wid}", dependencies=[Depends(admin)])
def publish_question(wid: str, p: EditorialQuestion, c=Depends(db, scope="function")):
    ensure_word(c, wid)
    term = one(c, words, id=wid)["term"]
    values = [x.strip() for x in p.distractors]
    if (
        len({x.casefold() for x in [term] + values}) != 4
        or any(not x or len(x) > 255 for x in values)
        or "____" not in p.prompt
    ):
        raise HTTPException(400, "题干请用 ____ 留空，并填写三个不同的干扰项")
    put(
        c,
        curated,
        {"wid": wid},
        prompt=p.prompt,
        options=values,
        explanation=p.explanation,
        published=int(p.published),
    )
    return True
