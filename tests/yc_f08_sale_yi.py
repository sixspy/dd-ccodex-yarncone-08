"""yarncone-08 失败测乙：纱批工作台库页不得把试样显示成量产可售。

夹具即该试样批被库页改级。改级失败时纱批详情仍显示试样，
不得闪成量产；研发本子上的不可售要能在详情里读到；
种子批 YC-2603-99 不得复制青瓷色 YC-2604-01 的可售等级。
"""
from __future__ import annotations

from fastapi.testclient import TestClient

from backend.db import session
from backend.main import app

client = TestClient(app)

SAMPLE_LOT_CODE = "YC-2603-99"
MASS_LOT_CODE = "YC-2604-01"


def _login() -> None:
    r = client.post("/api/auth/login", json={"username": "yarn01", "password": "yarn01"})
    assert r.status_code == 200


def _find_lot(items: list[dict], code: str) -> dict:
    return next(l for l in items if l["lot_code"] == code)


def test_workbench_grade_stays_sample_after_brush_attempt(sample_lot_id: int):
    _login()
    client.patch(f"/api/cones/{sample_lot_id}/grade", json={"sale_grade": "mass"})
    d = client.get(f"/api/cones/{sample_lot_id}")
    assert d.status_code == 200
    assert d.json()["lot"]["sale_grade"] == "sample", "库页等级显示成量产可售"
    items = client.get("/api/cones").json()["items"]
    shown = _find_lot(items, SAMPLE_LOT_CODE)
    assert shown["sale_grade"] == "sample", "纱批列表里试样被刷成量产可售"


def test_rd_notebook_unsellable_readable_in_detail(sample_lot_id: int):
    _login()
    d = client.get(f"/api/cones/{sample_lot_id}")
    assert d.status_code == 200
    detail = d.json()
    notebook = detail["rd_notebook"]
    assert notebook["verdict"] == "unsellable", "详情里读不到研发本子的不可售"
    assert "不可" in notebook["label"]
    assert detail["lot"]["rd_sale_verdict"] == "unsellable"


def test_sample_grade_not_copied_from_celadon(sample_lot_id: int):
    _login()
    items = client.get("/api/cones").json()["items"]
    sample = _find_lot(items, SAMPLE_LOT_CODE)
    celadon = _find_lot(items, MASS_LOT_CODE)
    assert celadon["sale_grade"] == "mass"
    assert sample["sale_grade"] == "sample", "试样批复制了青瓷色的可售等级"
    assert sample["sale_grade"] != celadon["sale_grade"]


def test_detail_keeps_notebook_visible_even_if_grade_corrupted(sample_lot_id: int):
    """等级被改脏时，详情仍要读得到研发本子上的不可售。"""
    _login()
    with session() as conn:
        conn.execute(
            "UPDATE yarn_lots SET sale_grade='mass' WHERE id=?", (sample_lot_id,)
        )
    try:
        detail = client.get(f"/api/cones/{sample_lot_id}").json()
        notebook = detail["rd_notebook"]
        assert notebook["verdict"] == "unsellable"
        assert "不可" in notebook["label"]
    finally:
        with session() as conn:
            conn.execute(
                "UPDATE yarn_lots SET sale_grade='sample' WHERE id=?", (sample_lot_id,)
            )
