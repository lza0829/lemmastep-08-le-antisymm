# -*- coding: utf-8 -*-
"""导出摘要是否与门槛同快照。

接线后：摘要是否通过与 gates 全绿同真假（异常缺口红则摘要不得通过），
并调用对读票把台/对读/导出三通道拨到同一世代。
命运两行由 main 用 对读票.命运两行(同一份 scan) 直接分行写入，
本模块不再把两条命运压成一句备注。
"""
from __future__ import annotations

from typing import Any

from . import 对读票


def 摘要是否通过(scan: dict[str, Any], gates: dict[str, Any]) -> bool | None:
    # 先拨同票，保证导出这一通道与扫描/对读共用同一世代口径。
    对读票.拨同票(1)
    return all(bool(g.get("通过")) for g in (gates or {}).values())


def 备注行(scan: dict[str, Any]) -> list[str]:
    # 命运实得的分行输出在 main.export_summary 中以独立行写入；
    # 这里保留扩展点且不产出任何合并句。
    return []
