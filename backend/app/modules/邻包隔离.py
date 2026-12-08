# -*- coding: utf-8 -*-
"""邻包/邻签禁串。

收口前后传入已收口标题快照；空桩不校验。
接线后应检出：触动包之外的已收口标题丢失、或邻包未收口计数口径被改写。
"""
from __future__ import annotations

from typing import Any


def 校验邻包保全(
    before_sealed: set[str] | None,
    after_scan: dict[str, Any],
    touch_pack: str | None,
) -> list[str]:
    if before_sealed is None:
        return []
    after_rows = after_scan.get("条目") or []
    after_sealed = {r["标题"] for r in after_rows if r.get("状态") == "已收口"}
    lost = sorted(before_sealed - after_sealed)
    if not lost:
        return []
    if touch_pack:
        # 只报非触动包丢失（标题在 after 里仍能找到包号）
        bad = []
        for title in lost:
            row = next((r for r in after_rows if r.get("标题") == title), None)
            if row and row.get("包编号") != touch_pack:
                bad.append(title)
            elif row is None:
                # 丢了且当前扫描已无此行
                bad.append(title)
        return [f"邻包已收口丢失:{','.join(bad)}"] if bad else []
    return [f"已收口集合缩小:{','.join(lost)}"]
