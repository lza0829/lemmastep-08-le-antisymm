# -*- coding: utf-8 -*-
"""对读栏与卡点台/导出同票。

底座默认三通道世代不一致 → 同票校验报撕裂 → 异常缺口门红。
须接线把三通道拨到同一世代，并保证同一次扫描快照驱动台/对读/导出。
"""
from __future__ import annotations

from typing import Any

# 故意撕裂：未接线前三通道世代互异
_通道世代: dict[str, int] = {"卡点台": 1, "对读栏": 2, "导出": 3}


def 通道世代() -> dict[str, int]:
    return dict(_通道世代)


def 拨同票(世代: int = 1) -> None:
    """实现侧应调用：把三通道拨到同一世代。"""
    for k in list(_通道世代):
        _通道世代[k] = 世代


def 同票校验(scan: dict[str, Any]) -> list[str]:
    gens = set(_通道世代.values())
    if len(gens) > 1:
        return [f"台对读导出世代撕裂:{_通道世代}"]
    # 已同世代时，再核对快照非空
    if not (scan.get("条目") or []):
        return ["同票快照空"]
    return []


def 快照指纹(scan: dict[str, Any]) -> str:
    rows = scan.get("条目") or []
    parts = [f"{r.get('标题')}={r.get('状态')}" for r in rows]
    return "|".join(parts)
