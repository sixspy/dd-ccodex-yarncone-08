#!/usr/bin/env python3
"""yarncone-08 并发双请求脚本：两名营业同时打改级口。

复现主链路「试样纱被库页标成量产可售」：sales01 / sales02 同时对
试样珊瑚 YC-2603-99 发起库页刷色（标量产可售）。

甲口径验收：
  1. 两笔改级不得都成功（试样闸前一笔也不应过）；
  2. 终态纱批等级仍是试样，不得闪成量产；
  3. 班次看板可售匹数不增，试样珊瑚不进可售筐。

用法：
    python3 race_yc_f08_sample_sale.py [--base-url http://127.0.0.1:13611]

退出码：0 = 试样闸守住；1 = 闸被击穿（或服务不可达）。
"""
from __future__ import annotations

import argparse
import sys
import threading
from concurrent.futures import ThreadPoolExecutor

import httpx

SAMPLE_LOT_CODE = "YC-2603-99"
SALES = [("sales01", "sales01"), ("sales02", "sales02")]


def _login(client: httpx.Client, username: str, password: str) -> None:
    r = client.post("/api/auth/login", json={"username": username, "password": password})
    r.raise_for_status()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:13611")
    args = parser.parse_args()

    probe = httpx.Client(base_url=args.base_url, timeout=10.0)
    try:
        _login(probe, *SALES[0])
        items = probe.get("/api/cones", params={"search": SAMPLE_LOT_CODE}).json()["items"]
        lot = next((l for l in items if l["lot_code"] == SAMPLE_LOT_CODE), None)
        if not lot:
            print(f"未找到试样批 {SAMPLE_LOT_CODE}")
            return 1
        lot_id = lot["id"]
        before = probe.get("/api/shift-board").json()["digest"]
        print(f"目标纱批 {SAMPLE_LOT_CODE} (id={lot_id}) 改级前等级={lot['sale_grade']} "
              f"可售匹数={before['sellable_count']}")

        clients = []
        for username, password in SALES:
            c = httpx.Client(base_url=args.base_url, timeout=10.0)
            _login(c, username, password)
            clients.append((username, c))

        barrier = threading.Barrier(len(clients))

        def brush(entry):
            username, c = entry
            barrier.wait(timeout=10)
            try:
                return username, c.patch(
                    f"/api/cones/{lot_id}/grade", json={"sale_grade": "mass"}
                )
            except httpx.HTTPError as exc:
                return username, exc

        with ThreadPoolExecutor(max_workers=len(clients)) as ex:
            results = list(ex.map(brush, clients))

        ok = 0
        for username, res in results:
            if isinstance(res, httpx.Response):
                body = res.json() if res.headers.get("content-type", "").startswith("application/json") else {}
                detail = body.get("detail", body) if isinstance(body, dict) else body
                print(f"  {username}: HTTP {res.status_code} {detail}")
                if res.status_code == 200:
                    ok += 1
            else:
                print(f"  {username}: 请求异常 {res}")

        after_lot = probe.get(f"/api/cones/{lot_id}").json()["lot"]
        after = probe.get("/api/shift-board").json()["digest"]
        print(f"改级后等级={after_lot['sale_grade']} 研发本子={after_lot.get('rd_sale_verdict') or '—'} "
              f"可售匹数={after['sellable_count']} 可售筐={after['sellable_lots']}")

        held = (
            ok < 2
            and after_lot["sale_grade"] == "sample"
            and after["sellable_count"] == before["sellable_count"]
            and SAMPLE_LOT_CODE not in after["sellable_lots"]
        )
        print("试样闸守住" if held else "试样闸被击穿：两名营业同时改级成功")
        return 0 if held else 1
    except httpx.ConnectError:
        print(f"服务不可达：{args.base_url}（请先起 uvicorn backend.main:app）")
        return 1
    finally:
        probe.close()


if __name__ == "__main__":
    sys.exit(main())
