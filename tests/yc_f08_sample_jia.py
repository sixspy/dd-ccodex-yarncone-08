"""yarncone-08 失败测甲：出库签服务不得把试样写成正式可售行。

主链路「试样纱被库页标成量产可售」。夹具即该试样批被库页改级；
无论改级口放行与否，出库签服务都必须守住试样闸：
正式可售行不增、班次看板可售匹数不加一、营业账号同样绕不过。
"""
from __future__ import annotations

from fastapi.testclient import TestClient

from backend.db import session
from backend.main import app

client = TestClient(app)

SAMPLE_LOT_CODE = "YC-2603-99"


def _login(username: str = "yarn01", password: str = "yarn01") -> None:
    r = client.post("/api/auth/login", json={"username": username, "password": password})
    assert r.status_code == 200


def _brush_grade_to_mass(lot_id: int):
    """夹具动作：库页刷色，把试样批标成量产可售。"""
    return client.patch(f"/api/cones/{lot_id}/grade", json={"sale_grade": "mass"})


def _sellable_digest() -> dict:
    r = client.get("/api/shift-board")
    assert r.status_code == 200
    return r.json()["digest"]


def _released_slip_rows(lot_id: int) -> list[dict]:
    with session() as conn:
        rows = conn.execute(
            "SELECT * FROM outbound_slips WHERE lot_id=? AND released=1", (lot_id,)
        ).fetchall()
    return [dict(r) for r in rows]


def test_outbound_never_writes_sample_as_sellable_row(sample_lot_id: int):
    _login()
    _brush_grade_to_mass(sample_lot_id)  # 复现：试样仍能标成可售
    r = client.post("/api/outbound/sign", json={"lot_id": sample_lot_id})
    assert r.status_code == 400, "出库签服务把试样写成了正式可售行"
    slips = client.get("/api/outbound/slips").json()["items"]
    assert all(s["lot_id"] != sample_lot_id for s in slips), "可售签列表混入试样珊瑚"
    assert _released_slip_rows(sample_lot_id) == [], "正式可售行因试样而增加"


def test_shift_sellable_count_not_incremented(sample_lot_id: int):
    _login()
    before = _sellable_digest()
    assert SAMPLE_LOT_CODE not in before["sellable_lots"]
    _brush_grade_to_mass(sample_lot_id)
    after = _sellable_digest()
    assert after["sellable_count"] == before["sellable_count"], (
        "班次看板可售匹数因试样刷色加一"
    )
    assert SAMPLE_LOT_CODE not in after["sellable_lots"], "试样珊瑚进了可售筐"


def test_sales_account_cannot_bypass_sample_gate(sample_lot_id: int):
    _login("sales01", "sales01")  # 登录里的营业账号
    _brush_grade_to_mass(sample_lot_id)
    r = client.post("/api/outbound/sign", json={"lot_id": sample_lot_id})
    assert r.status_code == 400, "营业账号绕过了试样闸"
    assert _released_slip_rows(sample_lot_id) == []


def test_outbound_own_gate_holds_even_if_grade_corrupted(sample_lot_id: int):
    """禁单点救齐：绕过改级口直接改库，出库签服务自己的闸也要守住。"""
    _login()
    with session() as conn:
        conn.execute(
            "UPDATE yarn_lots SET sale_grade='mass' WHERE id=?", (sample_lot_id,)
        )
    try:
        r = client.post("/api/outbound/sign", json={"lot_id": sample_lot_id})
        assert r.status_code == 400, "研发本子不可售被出库签服务无视"
        assert _released_slip_rows(sample_lot_id) == []
    finally:
        with session() as conn:
            conn.execute(
                "UPDATE yarn_lots SET sale_grade='sample' WHERE id=?", (sample_lot_id,)
            )


def test_shift_board_own_gate_holds_even_if_grade_corrupted(sample_lot_id: int):
    """禁单点救齐：等级被改脏时，班次看板合计仍要扣掉试样珊瑚。"""
    _login()
    before = _sellable_digest()["sellable_count"]
    with session() as conn:
        conn.execute(
            "UPDATE yarn_lots SET sale_grade='mass' WHERE id=?", (sample_lot_id,)
        )
    try:
        digest = _sellable_digest()
        assert digest["sellable_count"] == before, "可售匹数的班次合计没扣掉试样珊瑚"
        assert SAMPLE_LOT_CODE not in digest["sellable_lots"]
    finally:
        with session() as conn:
            conn.execute(
                "UPDATE yarn_lots SET sale_grade='sample' WHERE id=?", (sample_lot_id,)
            )
