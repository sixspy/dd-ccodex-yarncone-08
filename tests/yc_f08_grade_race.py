"""yarncone-08 争用失败测：两名营业同时打改级口，不得都成功。

甲口径：试样身份校验与等级改写同一事务，并发刷色在试样闸前
两笔都不得落库；终态仍是试样，班次看板可售匹数不增。
"""
from __future__ import annotations

import threading
from concurrent.futures import ThreadPoolExecutor

from fastapi.testclient import TestClient

from backend.main import app

SAMPLE_LOT_CODE = "YC-2603-99"
SALES = [("sales01", "sales01"), ("sales02", "sales02")]


def _new_sales_client(username: str, password: str) -> TestClient:
    c = TestClient(app)
    r = c.post("/api/auth/login", json={"username": username, "password": password})
    assert r.status_code == 200
    return c


def test_two_sales_concurrent_grade_brush_not_both_succeed(sample_lot_id: int):
    clients = [_new_sales_client(u, p) for u, p in SALES]
    probe = _new_sales_client(*SALES[0])
    before = probe.get("/api/shift-board").json()["digest"]["sellable_count"]

    barrier = threading.Barrier(len(clients))

    def brush(c: TestClient):
        barrier.wait(timeout=10)
        return c.patch(f"/api/cones/{sample_lot_id}/grade", json={"sale_grade": "mass"})

    with ThreadPoolExecutor(max_workers=len(clients)) as ex:
        responses = list(ex.map(brush, clients))

    successes = [r for r in responses if r.status_code == 200]
    assert len(successes) < 2, "两名营业同时改级都成功"

    lot = probe.get(f"/api/cones/{sample_lot_id}").json()["lot"]
    assert lot["sale_grade"] == "sample", "并发刷色后试样闪成量产"

    after = probe.get("/api/shift-board").json()["digest"]
    assert after["sellable_count"] == before, "并发刷色让可售匹数加一"
    assert SAMPLE_LOT_CODE not in after["sellable_lots"]


def test_concurrent_brush_on_plain_mass_lot_stays_consistent(sample_lot_id: int):
    """对照：普通量产批并发刷同色不受试样闸影响，两笔幂等成功。"""
    probe = _new_sales_client(*SALES[0])
    items = probe.get("/api/cones").json()["items"]
    mass_lot = next(
        l for l in items if l["sale_grade"] == "mass" and not l["rd_sale_verdict"]
    )
    clients = [_new_sales_client(u, p) for u, p in SALES]
    barrier = threading.Barrier(len(clients))

    def brush(c: TestClient):
        barrier.wait(timeout=10)
        return c.patch(f"/api/cones/{mass_lot['id']}/grade", json={"sale_grade": "mass"})

    with ThreadPoolExecutor(max_workers=len(clients)) as ex:
        responses = list(ex.map(brush, clients))

    assert all(r.status_code == 200 for r in responses)
    lot = probe.get(f"/api/cones/{mass_lot['id']}").json()["lot"]
    assert lot["sale_grade"] == "mass"
