"""Exercise persisted state via the API with an isolated database."""

import os
import tempfile
import uuid

tmp = tempfile.TemporaryDirectory()
os.environ.update(
    DATABASE_URL="sqlite:///" + tmp.name + "/test.db",
    APP_ENV="development",
    DEV_LOGIN="1",
    ADMIN_TOKEN="test-admin-only",
)
import pytest
from fastapi.testclient import TestClient

import backend.learning as learn
from backend.api import app
from backend.db import *
from backend.importer import run


@pytest.fixture(scope="module", autouse=True)
def load():
    run()


@pytest.fixture
def client():
    cli = TestClient(app)
    token = cli.post("/api/login", json={"device": uuid.uuid4().hex}).json()["token"]
    cli.headers["Authorization"] = "Bearer " + token
    return cli


def test_catalog_and_import(client):
    ws = client.get("/api/catalog").json()
    assert (
        len(ws["words"]) == 1020 and len(ws["pairs"]) == 35 and len(ws["abbr"]) == 191
    )
    assert len({w["category"] for w in ws["words"]}) == 25
    assert sum(w["level"] == "核心" for w in ws["words"]) == 647
    assert all(
        any(
            q.lower()
            in " ".join([w["term"], w["meaning"], w["abbr"], w["aliases"]]).lower()
            for w in ws["words"]
        )
        for q in ["chiller", "压缩机", "EEV", "R-134a"]
    )
    plan = client.get("/api/overview").json()
    assert (
        plan["left"] == dict(new=30, review=0, wrong=0, quiz=0)
        and plan["accuracy"] is None
    )
    wid = plan["tasks"]["new"][0]
    client.put("/api/note/" + wid, json={"body": "测试"})
    run()
    assert client.get("/api/overview").json()["notes"][0]["body"] == "测试"


def test_day_plan_resume(client, monkeypatch):
    day = ["2026-12-01"]
    monkeypatch.setattr(learn, "today", lambda c: day[0])
    o = client.get("/api/overview").json()
    prefs = o["settings"] | {"new": 5}
    assert client.put("/api/settings", json=prefs).status_code == 200
    s = client.post("/api/study", json={"kind": "new"}).json()
    assert s["queue"] == o["tasks"]["new"]
    wid = s["queue"][0]
    a = dict(cursor=0, grade=0)
    url = "/api/study/" + s["id"]
    res = client.post(url, json=a).json()
    assert res["queue"][3] == wid
    assert client.post(url, json=a).json() == res
    assert client.post("/api/study", json={"kind": "new"}).json() == res
    for i in range(1, len(res["queue"])):
        client.post(url, json=dict(cursor=i, grade=2))
    assert client.get("/api/overview").json()["total"] == 30
    day[0] = "2026-12-02"
    o = client.get("/api/overview").json()
    assert (
        len(o["tasks"]["new"]) == 5
        and len(o["tasks"]["review"]) == 15
        and o["streak"] == 1
    )


def test_privacy_and_stale_writes(client):
    other = TestClient(app)
    other.headers["Authorization"] = (
        "Bearer "
        + other.post("/api/login", json={"device": uuid.uuid4().hex}).json()["token"]
    )
    s = client.post("/api/study", json={"kind": "new"}).json()
    wid = s["queue"][0]
    client.put("/api/favorite/" + wid, json={"folder": "工程", "enabled": True})
    client.put("/api/note/" + wid, json={"body": "我的笔记"})
    assert (
        not other.get("/api/overview").json()["bookmarks"]
        and not other.get("/api/overview").json()["notes"]
    )
    assert (
        other.post("/api/study/" + s["id"], json={"cursor": 0, "grade": 2}).status_code
        == 404
    )
    assert other.get("/api/admin").status_code == 403
    for kind in ("uk", "us", "example"):
        media_url = client.get("/api/audio/" + wid + "/" + kind).json()["url"]
        assert client.get(media_url).status_code == 200


@pytest.mark.parametrize("kind", learn.TYPES)
def test_all_question_types(client, kind):
    e = client.post(
        "/api/exams", json={"count": 1, "mode": "custom", "types": [kind]}
    ).json()
    q = e["questions"][0]
    assert (
        q["type"] == kind
        and "solution" not in q
        and "explain" not in q
        and "wid" not in q
    )
    with engine.connect() as c:
        solution = one(c, exams, id=e["id"])["questions"][0]["solution"]
    answer = {"index": 0, "answer": solution.upper() if kind == "拼写" else solution}
    url = "/api/exams/" + e["id"]
    partial = client.post(url, json=answer).json()
    assert partial["questions"][0]["correct"] is None
    final = client.post(url, json={"index": 0, "submit": True}).json()
    assert final["done"] and final["questions"][0]["correct"]
    assert client.post(url, json={"index": 0, "submit": True}).json() == final
    assert len(client.get("/api/overview").json()["history"]) == 1


def test_wrong_recovery_across_days(client, monkeypatch):
    d = ["2026-12-01"]
    monkeypatch.setattr(learn, "today", lambda c: d[0])

    def question(mode, scope, ok):
        e = client.post(
            "/api/exams",
            json={"mode": mode, "count": 1, "scope": scope, "types": ["英译中"]},
        ).json()
        with engine.connect() as c:
            q = one(c, exams, id=e["id"])["questions"][0]
        choice = (
            q["solution"] if ok else next(x for x in q["choices"] if x != q["solution"])
        )
        a = client.post(
            "/api/exams/" + e["id"], json={"index": 0, "answer": choice, "submit": True}
        ).json()
        assert a["questions"][0]["correct"] == ok

    question("topic", "all", False)
    for _ in range(2):
        question("wrong", "wrong", True)
    assert client.get("/api/overview").json()["wrong"][0]["streak"] == 2
    d[0] = "2026-12-02"
    question("wrong", "wrong", True)
    assert not client.get("/api/overview").json()["wrong"]


def test_srs_and_milestone(client, monkeypatch):
    with engine.begin() as c:
        uid = "stage-test"
        wid = "HVAC-0001"
        c.execute(users.insert().values(id=uid, settings={}, peak=0))
        d = ["2026-12-01"]
        monkeypatch.setattr(learn, "today", lambda c: d[0])
        for i, stage in enumerate([1, 2, 3, 4, 5]):
            learn.record(c, uid, wid, 2, "objective-" + str(i), "exam", objective=True)
            p = one(c, progress, uid=uid, wid=wid)
            assert p["stage"] == stage
            learn.record(c, uid, wid, 2, "repeat-" + str(i), "exam", objective=True)
            assert one(c, progress, uid=uid, wid=wid)["stage"] == stage
            d[0] = p["due"]
        assert learn.overview(c, uid)["master"] == 1
        learn.record(c, uid, wid, 0, "miss", "exam", objective=True)
        o = learn.overview(c, uid)
        assert o["master"] == 0 and o["peak"] == 1


def test_production_login_rejects_dev(client, monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    assert (
        client.post("/api/login", json={"device": uuid.uuid4().hex}).status_code == 401
    )


def test_daily_requires_learning_and_freezes(client):
    assert client.post("/api/exams", json={"mode": "daily"}).status_code == 400
    s = client.post("/api/study", json={"kind": "new"}).json()
    client.post("/api/study/" + s["id"], json={"cursor": 0, "grade": 2})
    daily = client.post("/api/exams", json={"mode": "daily"}).json()
    assert len(daily["questions"]) == 1
    assert client.post("/api/exams", json={"mode": "daily"}).json() == daily


def test_folders_and_reward_lifecycle(client):
    wid = "HVAC-0001"
    client.put("/api/folders", json={"name": "工程"})
    client.put("/api/favorite/" + wid, json={"folder": "工程", "enabled": True})
    client.put("/api/folders", json={"previous": "工程", "name": "机组"})
    o = client.get("/api/overview").json()
    assert [r["folder"] for r in o["bookmarks"]] == ["机组"]
    client.delete("/api/favorite/" + wid)
    assert client.get("/api/overview").json()["bookmarks"] == []
    admin = TestClient(app)
    admin.headers["Authorization"] = "Bearer test-admin-only"
    data = {"kind": "reward", "trigger": "master", "threshold": 1, "body": "测试奖励"}
    assert admin.put("/api/admin/content/test-gift", json=data).status_code == 200
    assert not any(
        x["id"] == "test-gift" for x in client.get("/api/overview").json()["unlocked"]
    )
    admin.put("/api/admin/content/test-gift", json=data | {"threshold": 0})
    assert any(
        x["id"] == "test-gift" for x in client.get("/api/overview").json()["unlocked"]
    )
    client.post("/api/redeem/test-gift")
    claim = admin.get("/api/admin/claims").json()[0]
    assert (
        admin.post("/api/admin/claims/" + claim["user"] + "/test-gift").status_code
        == 200
    )
    assert (
        next(
            x
            for x in client.get("/api/overview").json()["unlocked"]
            if x["id"] == "test-gift"
        )["redeemed"]
        == 2
    )


def test_editorial_snapshot(client):
    admin = TestClient(app)
    admin.headers["Authorization"] = "Bearer test-admin-only"
    wid = "HVAC-0001"
    question = {
        "prompt": "Install the ____ before testing.",
        "distractors": ["relay", "filter", "coil"],
        "explanation": "工程例句测试",
        "published": True,
    }
    assert admin.put("/api/admin/questions/" + wid, json=question).status_code == 200
    e = client.post(
        "/api/exams", json={"mode": "custom", "count": 1, "types": ["例句填空"]}
    ).json()
    assert (
        e["questions"][0]["prompt"] == question["prompt"]
        and "solution" not in e["questions"][0]
    )
    admin.put(
        "/api/admin/questions/" + wid, json=question | {"prompt": "Check the ____ now."}
    )
    assert (
        client.get("/api/exams/" + e["id"]).json()["questions"][0]["prompt"]
        == question["prompt"]
    )
    result = client.post(
        "/api/exams/" + e["id"], json={"index": 0, "answer": "chiller", "submit": True}
    ).json()
    assert (
        result["questions"][0]["correct"]
        and result["questions"][0]["explain"] == question["explanation"]
    )


def test_offline_replay_is_atomic_and_account_bound(client):
    owner = client.get("/api/overview").json()["offlineOwner"]
    import time

    stamp = int((time.time() - 2 * 86400) * 1000)
    actions = [
        dict(id="device-event-001", kind="study", wid="HVAC-0001", grade=2, at=stamp),
        dict(
            id="device-event-002",
            kind="spelling",
            wid="HVAC-0001",
            answer="incorrect",
            at=stamp,
        ),
    ]
    url = "/api/offline/sync"
    assert (
        client.post(url, json=dict(owner="another", actions=actions)).status_code == 409
    )
    invalid = dict(actions[1], wid="missing")
    assert (
        client.post(
            url, json=dict(owner=owner, actions=[actions[0], invalid])
        ).status_code
        == 400
    )
    assert client.get("/api/overview").json()["total"] == 0
    for _ in range(2):
        assert client.post(url, json=dict(owner=owner, actions=actions)).json()[
            "accepted"
        ] == [a["id"] for a in actions]
    o = client.get("/api/overview").json()
    assert o["total"] == 1 and not o["history"]
    assert o["wrong"][0]["count"] == 1 and o["todayAccuracy"] is None
    assert o["wrong"][0]["history"][0]["day"] in o["activity"]


def offline(client, owner, actions):
    response = client.post(
        "/api/offline/sync", json={"owner": owner, "actions": actions}
    )
    assert response.status_code == 200, response.text
    return response.json()


def action(wid, stamp, kind="study", **fields):
    return dict(id=uuid.uuid4().hex, wid=wid, at=stamp, kind=kind, **fields)


def usage():
    return (
        TestClient(app)
        .get("/api/admin/usage", headers={"Authorization": "Bearer test-admin-only"})
        .json()
    )


def test_offline_plan_reconciles_open_session_and_stale_answer(client):
    import time

    o = client.get("/api/overview").json()
    s = client.post("/api/study", json={"kind": "new"}).json()
    ids = o["pendingStudy"]["new"]
    stamp = int(time.time() * 1000)
    actions = [action(w, stamp, grade=2) for w in ids]
    offline(client, o["offlineOwner"], [actions[4], actions[0]])
    resumed = client.post(
        "/api/study/" + s["id"], json={"cursor": 0, "grade": 0}
    ).json()
    assert resumed["cursor"] == 2 and resumed["queue"][2] == ids[1]
    assert client.get("/api/overview").json()["total"] == 2
    offline(client, o["offlineOwner"], actions)
    finished = client.post("/api/study", json={"kind": "new"}).json()
    assert finished["cursor"] == len(finished["queue"]) == len(finished["seen"]) == 30
    assert client.get("/api/overview").json()["pendingStudy"]["new"] == []
    assert client.get("/api/overview").json()["left"]["new"] == 0


def test_offline_first_session_after_reconnect_and_free_rotation(client):
    import time

    o = client.get("/api/overview").json()
    stamp = int(time.time() * 1000)
    terms = [x["id"] for x in client.get("/api/catalog").json()["words"][:40]]
    offline(client, o["offlineOwner"], [action(w, stamp, grade=2) for w in terms])
    s = client.post("/api/study", json={"kind": "new"}).json()
    assert not set(s["queue"][s["cursor"] :]).intersection(terms)
    first = client.post("/api/study", json={"kind": "free"}).json()
    assert client.post("/api/study", json={"kind": "free"}).json()["id"] == first["id"]
    for n in range(30):
        client.post(
            "/api/study/" + first["id"], json={"cursor": n, "grade": 2}
        ).raise_for_status()
    second = client.post("/api/study", json={"kind": "free"}).json()
    assert set(second["queue"][:10]) == set(terms) - set(first["queue"])


def test_offline_events_follow_chronology_and_count_practice(client):
    import time

    stamp = int(time.time() * 1000) - 10000
    day_ms = 86400000
    o = client.get("/api/overview").json()
    owner, w = o["offlineOwner"], "HVAC-0001"
    before = usage()["summary"]["finished"]

    def send(offset, answer):
        offline(client, owner, [action(w, stamp + offset, "spelling", answer=answer)])

    send(-4 * day_ms, "wrong")
    send(-3 * day_ms, "chiller")
    send(-2 * day_ms, "chiller")
    send(-day_ms, "chiller")
    send(-5 * day_ms, "older error")
    item = client.get("/api/wrong").json()[0]
    assert item["cleared"] == 1 and item["streak"] == 3
    assert [q["answer"] for q in item["history"]] == ["older error", "wrong"]
    send(-day_ms + 100, "recent error")
    send(-day_ms + 50, "chiller")
    assert client.get("/api/wrong").json()[0]["streak"] == 0
    assert client.get("/api/overview").json()["history"] == []
    assert usage()["summary"]["finished"] == before
    recent = action("HVAC-0002", stamp, grade=2)
    older = action("HVAC-0002", stamp - day_ms, grade=2)
    for a in (recent, older, older):
        offline(client, owner, [a])
    account = next(row for row in usage()["accounts"] if row["account"] == owner[:10])
    assert (
        account["newRatings"],
        account["reviews"],
        account["spelling"],
        account["finished"],
    ) == (1, 1, 7, 0)


def test_quiz_count_submission_day_and_daily_rollover(client, monkeypatch):
    from datetime import date, timedelta
    from zoneinfo import ZoneInfo
    from datetime import datetime

    today = datetime.now(ZoneInfo("Asia/Shanghai")).date()
    day = [(today - timedelta(days=1)).isoformat()]
    monkeypatch.setattr(learn, "today", lambda c: day[0])
    s = client.post("/api/study", json={"kind": "new"}).json()
    client.post("/api/study/" + s["id"], json={"cursor": 0, "grade": 2})
    o = client.get("/api/overview").json()
    assert o["left"]["quiz"] == 1 and o["dailyExam"] is None
    daily = client.post("/api/exams", json={"mode": "daily"}).json()
    url = "/api/exams/" + daily["id"]
    client.post(url, json={"index": 0, "answer": daily["questions"][0]["choices"][0]})
    o = client.get("/api/overview").json()
    assert o["quizAwaitingSubmit"] and o["left"]["quiz"] == 0
    day[0] = today.isoformat()
    new = client.get("/api/overview").json()
    assert (
        new["dailyExam"] is None
        and new["left"]["quiz"] == 1
        and not new["quizAwaitingSubmit"]
    )
    result = client.post(url, json={"index": 0, "submit": True}).json()
    assert result["finished_day"] == day[0] and result["day"] != day[0]
    assert client.get("/api/overview").json()["history"][0]["day"] == day[0]
    assert day[0] in client.get("/api/overview").json()["activity"]
    acct = next(
        x for x in usage()["accounts"] if x["account"] == o["offlineOwner"][:10]
    )
    assert acct["finished"] == 1


def test_week_fixed_pool_and_catalog_revision(client):
    import time

    o = client.get("/api/overview").json()
    cat = client.get("/api/catalog").json()
    assert cat["version"] == o["catalogVersion"]
    ids = [w["id"] for w in cat["words"][:36]]
    offline(
        client,
        o["offlineOwner"],
        [action(w, int(time.time() * 1000), grade=2) for w in ids],
    )
    week = client.post(
        "/api/exams",
        json={
            "mode": "week",
            "count": 5,
            "category": "other",
            "scope": "favorite",
            "types": ["拼写"],
        },
    ).json()
    assert (
        len(week["questions"]) == 30 and len({q["type"] for q in week["questions"]}) > 1
    )
    admin = TestClient(app, headers={"Authorization": "Bearer test-admin-only"})
    w = cat["words"][0]
    payload = {k: w[k] for k in ("meaning", "note", "picture")}
    admin.put("/api/admin/words/" + w["id"], json=payload).raise_for_status()
    assert client.get("/api/catalog").json()["version"] != cat["version"]
