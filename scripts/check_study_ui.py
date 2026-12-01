"""Run the mobile H5 acceptance flow on a disposable SQLite database.

Build miniapp with npm run build:h5, then run PYTHONPATH=. python scripts/check_study_ui.py
with Playwright Chromium installed. CHILLNOTE_TEST_CHROMIUM can select an existing binary.
"""

import os
import socket
import tempfile
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path
from uuid import uuid4
from zoneinfo import ZoneInfo

import uvicorn
from fastapi.staticfiles import StaticFiles
from fastapi.testclient import TestClient
from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
database = tempfile.TemporaryDirectory()
ADMIN = uuid4().hex
os.environ.update(
    DATABASE_URL="sqlite:///" + database.name + "/ui.db",
    APP_ENV="development",
    DEV_LOGIN="1",
    ADMIN_TOKEN=ADMIN,
)
from backend import learning
from backend.api import app
from backend.importer import run

run()
now = datetime.now(ZoneInfo("Asia/Shanghai"))


def request(client, method, path, **kwargs):
    response = client.request(method, "/api" + path, **kwargs)
    response.raise_for_status()
    return response.json()


def overview(client):
    return request(client, "GET", "/overview")


out = ROOT / ".runtime/acceptance-1.3.0"
out.mkdir(parents=True, exist_ok=True)
app.mount("/", StaticFiles(directory=ROOT / "miniapp/dist/build/h5", html=True))
sock = socket.socket()
sock.bind(("127.0.0.1", 0))
url = "http://127.0.0.1:" + str(sock.getsockname()[1]) + "/"
server = uvicorn.Server(uvicorn.Config(app, log_level="error"))
th = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
th.start()
while not server.started:
    time.sleep(0.05)
today = now.date().isoformat()
day = [today]
learning.today = lambda c: day[0]
try:
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            headless=True,
            executable_path=os.getenv("CHILLNOTE_TEST_CHROMIUM"),
            args=["--no-sandbox"],
        )
        ctx = browser.new_context(
            viewport={"width": 390, "height": 844},
            device_scale_factor=1,
            is_mobile=True,
            has_touch=True,
            locale="zh-CN",
            timezone_id="Asia/Shanghai",
        )
        page = ctx.new_page()
        page.set_default_timeout(7000)
        requests = []
        auth = []

        def visit(req):
            path = req.url.partition("/api/")[2].split("?")[0]
            if path:
                requests.append(path)
            if path and len(req.headers.get("authorization", "")) > 12:
                auth.append(req.headers["authorization"])

        page.on("request", visit)

        def text(v):
            return page.get_by_text(v, exact=True).first

        def tab(v):
            page.locator("uni-tabbar .uni-tabbar__item").filter(has_text=v).tap()
            page.wait_for_timeout(200)

        def task(v):
            return page.locator(".task").filter(has_text=v)

        def drag():
            knob = page.locator(".arrow-thumb").bounding_box()
            track = page.locator(".arrow-area").bounding_box()
            sx = knob["x"] + knob["width"] / 2
            sy = knob["y"] + knob["height"] / 2
            end = track["x"] + track["width"] - knob["width"] / 2 + 4
            dev = ctx.new_cdp_session(page)
            dev.send(
                "Input.dispatchTouchEvent",
                {"type": "touchStart", "touchPoints": [dict(x=sx, y=sy)]},
            )
            page.wait_for_timeout(90)
            for j in range(1, 13):
                dev.send(
                    "Input.dispatchTouchEvent",
                    {
                        "type": "touchMove",
                        "touchPoints": [dict(x=sx + (end - sx) * j / 12, y=sy)],
                    },
                )
                page.wait_for_timeout(15)
            dev.send(
                "Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []}
            )
            dev.detach()
            text("已揭晓").wait_for()

        page.goto(url)
        task("新词学习").wait_for()
        assert "0" in task("每日小考").inner_text() and requests.count("catalog") == 1
        cli = TestClient(app)
        cli.headers["Authorization"] = auth[-1]
        o = overview(cli)
        terms = {x["id"]: x for x in request(cli, "GET", "/catalog")["words"]}
        first, second = o["tasks"]["new"][:2]
        task("新词学习").tap()
        page.locator(".termcard").wait_for()
        assert terms[first]["term"] == page.locator(".term.wrap").inner_text()
        h = page.locator(".definition").bounding_box()["height"]
        assert h < 72, h
        page.screenshot(path=out / "隐藏释义.png")
        drag()
        text("认识").tap()
        expect(page.locator(".term.wrap")).to_have_text(terms[second]["term"])
        for i in range(3):
            page.locator(".encourage").tap()
        assert page.locator(".floating-heart").count() >= 2
        page.get_by_text("返回上一页", exact=False).first.tap()
        task("新词学习").wait_for()
        expect(task("新词学习")).to_contain_text("29")
        text("离线学习与练习").tap()
        expect(page.locator(".offline-page .term")).to_have_text(terms[second]["term"])
        ctx.set_offline(True)
        drag()
        text("认识").tap()
        text("1 条待同步").wait_for()
        ctx.set_offline(False)
        text("无待同步记录").wait_for(timeout=70000)
        page.go_back()
        task("新词学习").wait_for()
        expect(task("新词学习")).to_contain_text("28")
        task("新词学习").tap()
        expect(page.locator(".term.wrap")).to_have_text(
            terms[o["tasks"]["new"][2]]["term"]
        )
        page.get_by_text("返回上一页", exact=False).first.tap()
        print(
            "PASS online/airplane mode/reconnect resume, 30-word plan, hidden card",
            h,
            "px, heart drag and taps",
            flush=True,
        )
        tab("我的")
        page.get_by_text("学习设置", exact=False).first.tap()
        line = page.locator(".listline").filter(has=text("每日新词"))
        expect(line).to_contain_text("30")
        line.locator("uni-picker").tap()
        page.wait_for_timeout(280)
        page.locator(".uni-picker-action-confirm:visible").tap()
        expect(line).to_contain_text("30")
        text("保存设置").tap()
        page.wait_for_timeout(300)
        assert overview(cli)["settings"]["new"] == 30
        page.get_by_text("‹ 返回", exact=True).first.tap()
        tab("首页")
        # A previous-release completed exam ID is retained across the upgrade.
        day[0] = (now - timedelta(days=1)).date().isoformat()
        old = request(cli, "POST", "/exams", json={"mode": "daily"})
        for i, q in enumerate(old["questions"]):
            request(
                cli,
                "POST",
                "/exams/" + old["id"],
                json={
                    "index": i,
                    "answer": q["choices"][0],
                    "submit": i == len(old["questions"]) - 1,
                },
            )
        day[0] = today
        page.evaluate('(id)=>localStorage.setItem("activeExam",id)', old["id"])
        task("每日小考").tap()
        page.get_by_text("开始每日小考", exact=False).first.wait_for()
        assert not text("返回考试首页").count()
        page.get_by_text("开始每日小考", exact=False).first.tap()
        expect(page.locator(".progress")).to_contain_text("/ 2")
        tab("首页")
        request(
            cli,
            "POST",
            "/offline/sync",
            json={
                "owner": o["offlineOwner"],
                "actions": [
                    dict(
                        id=uuid4().hex,
                        wid=wid,
                        at=int(time.time() * 1000),
                        kind="study",
                        grade=2,
                    )
                    for wid in list(terms)[:42]
                ],
            },
        )
        tab("考试")
        page.locator(".mode").filter(has_text="周测验").tap()
        if page.get_by_text("确定", exact=True).count():
            text("确定").tap()
        week = page.get_by_text("本周已学词", exact=False).first
        week.wait_for()
        expect(week).to_contain_text("30")
        assert page.locator(".exam-main uni-picker").count() == 0
        page.screenshot(path=out / "周测配置.png")
        text("开始考试").tap()
        expect(page.locator(".progress")).to_contain_text("/ 30")
        print(
            "PASS daily rollover, actual eligible count, fixed weekly scope and 30-word preference",
            flush=True,
        )
        page.evaluate(
            "() => { const original = Date.now; Date.now = () => original() + 65000 }"
        )
        tab("首页")
        task("新词学习").wait_for()
        assert requests.count("catalog") == 1
        tab("考试")
        page.reload()
        page.locator(".exam-main").wait_for()
        assert requests.count("catalog") == 1
        tab("我的")
        page.get_by_text("学习设置", exact=False).first.tap()
        text("退出登录").tap()
        text("确定").tap()
        text("登录并继续学习").wait_for()
        before = requests.count("login")
        page.reload()
        text("登录并继续学习").wait_for()
        tab("词库")
        text("登录并继续学习").wait_for()
        assert (
            requests.count("login") == before and not page.locator(".wordrow").count()
        )
        text("登录并继续学习").tap()
        page.locator(".wordrow").first.wait_for()
        assert requests.count("login") == before + 1 and requests.count("catalog") == 1
        w = terms[first]
        adm = TestClient(app, headers={"Authorization": "Bearer " + ADMIN})
        request(
            adm,
            "PUT",
            "/admin/words/" + first,
            json={k: w[k] for k in ["meaning", "note", "picture"]},
        )
        tab("首页")
        task("新词学习").wait_for()
        page.wait_for_timeout(350)
        assert requests.count("catalog") == 2
        tab("复习")
        text("今日复习").wait_for()
        print(
            "PASS six pages, durable logout, explicit login, cold-start cache and catalog edit invalidation",
            flush=True,
        )
        browser.close()
finally:
    server.should_exit = True
    th.join(timeout=5)
