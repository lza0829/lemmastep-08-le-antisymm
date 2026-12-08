# -*- coding: utf-8 -*-
"""导出摘要是否与门槛同快照。

空实现返回 None → main 回退成「偷渡为 0 即通过」（谎绿）。
接线后必须与 gates 全绿同真假，并调用对读票拨同票。
"""
from __future__ import annotations

from typing import Any


def 摘要是否通过(scan: dict[str, Any], gates: dict[str, Any]) -> bool | None:
    return None


def 备注行(scan: dict[str, Any]) -> list[str]:
    return []
