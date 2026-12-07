"""裁切：试样纱被库页标成量产可售"""

from __future__ import annotations

from typing import Any

RULE_LABEL = "试样纱被库页标成量产可售"


def _is_protected(lot: dict[str, Any]) -> bool:
    """试样身份：登记等级为试样，或研发本子上写着不可售。"""
    return lot.get("sale_grade") == "sample" or lot.get("rd_sale_verdict") == "unsellable"


def check(context: dict[str, Any] | None = None) -> dict[str, Any]:
    """非阻断探针：报告该批是否受试样闸保护。"""
    lot = (context or {}).get("lot") or {}
    protected = _is_protected(lot)
    return {
        "status": "enforced",
        "rule": RULE_LABEL,
        "module": "sample_yarn_marked_mass_sale",
        "protected": protected,
        "context": {k: v for k, v in (context or {}).items() if k != "lot"},
    }


def enforce(context: dict[str, Any]) -> None:
    """硬闸（甲口径）：试样身份或研发本子不可售，禁止写成量产可售。

    调用方须把本闸与等级改写放进同一数据库事务：闸抛错即整笔回滚，
    正式可售行不增，纱批详情不得闪成量产。
    """
    lot = (context or {}).get("lot") or {}
    if _is_protected(lot):
        raise ValueError(RULE_LABEL)
