from collections import Counter

from openpyxl import load_workbook

from .learning import touch_catalog
from .db import ROOT, content, engine, indexes, md, one, put, words


def run():
    wb = load_workbook(
        next((ROOT / "data/source").glob("*.xlsx")), read_only=True, data_only=True
    )
    fields = "id category term meaning uk us abbr note en zh level aliases sources basis".split()
    items = [
        dict(zip(fields, (str(x or "") for x in row)))
        for row in list(wb["专业词库"].values)[5:]
        if any(row)
    ]
    ids = {w["id"] for w in items}
    if len(ids) != len(items) or any(
        not all(w[k] for k in "id category term meaning uk us en zh".split())
        for w in items
    ):
        raise ValueError("基础词条重复或缺少必填字段")
    ab = [list(r) for r in list(wb["缩写与代号"].values)[5:] if r[0]]
    pairs = [list(r) for r in list(wb["易混词辨析"].values)[5:] if r[0]]
    sources = [
        list(r)
        for r in wb["音标与来源"].values
        if isinstance(r[0], str) and r[0].startswith("S") and r[0][1:].isdigit()
    ]
    if any(wid.strip() not in ids for r in pairs for wid in r[6].split(",")):
        raise ValueError("易混词关联编号缺失")
    if any(r[5] not in ids for r in ab):
        raise ValueError("缩写关联词缺失")
    md.create_all(engine)
    with engine.begin() as c:
        for w in items:
            wid = w.pop("id")
            put(c, words, {"id": wid}, **w)
        for k, arr in [("abbreviations", ab), ("pairs", pairs), ("sources", sources)]:
            put(c, indexes, {"kind": k}, rows=arr)
        touch_catalog(c)
        if not one(c, content, id="welcome"):
            c.execute(
                content.insert().values(
                    id="welcome",
                    kind="message",
                    body="今天学完就奖励自己休息一下呀～",
                    threshold=0,
                )
            )
    print(
        len(ids),
        "词",
        len(set(w["category"] for w in items)),
        "类",
        dict(Counter(w["level"] for w in items)),
        len(ab),
        "缩写",
        len(pairs),
        "辨析",
    )


if __name__ == "__main__":
    run()
