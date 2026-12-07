from __future__ import annotations

import os
from pathlib import Path

import pytest

os.environ["YARNCONE_DB"] = str(Path(__file__).resolve().parent / "_test.db")

from backend.db import init_db  # noqa: E402
from backend.seed_loader import load_seed  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def _seed_db():
    db = Path(os.environ["YARNCONE_DB"])
    if db.exists():
        db.unlink()
    init_db()
    load_seed()
    yield
    if db.exists():
        db.unlink()


SAMPLE_LOT_CODE = "YC-2603-99"  # 试样珊瑚
MASS_LOT_CODE = "YC-2604-01"  # 青瓷色（量产可售参照批）


@pytest.fixture()
def sample_lot_id() -> int:
    """夹具：把试样珊瑚复位到种子态（试样等级、研发本子不可售、无出库签）。"""
    from backend.db import session

    with session() as conn:
        conn.execute(
            "DELETE FROM outbound_slips WHERE lot_id IN "
            "(SELECT id FROM yarn_lots WHERE lot_code=?)",
            (SAMPLE_LOT_CODE,),
        )
        conn.execute(
            "UPDATE yarn_lots SET sale_grade='sample', rd_sale_verdict='unsellable', "
            "status='dyed' WHERE lot_code=?",
            (SAMPLE_LOT_CODE,),
        )
        row = conn.execute(
            "SELECT id FROM yarn_lots WHERE lot_code=?", (SAMPLE_LOT_CODE,)
        ).fetchone()
    return int(row["id"])