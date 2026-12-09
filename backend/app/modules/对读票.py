# -*- coding: utf-8 -*-
"""对读栏与卡点台/导出同票。

底座默认三通道世代不一致 → 同票校验报撕裂 → 异常缺口门红。
接线后：三通道拨到同一世代，并保证同一次扫描快照驱动台/对读/导出；
另提供「命运两行」——反对称与传递两条命运各自独立成行，禁止合并成一句。
"""
from __future__ import annotations

from typing import Any

# 接线后默认三通道同世代（底座原为 卡点台=1 / 对读栏=2 / 导出=3 的故意撕裂）
_通道世代: dict[str, int] = {"卡点台": 1, "对读栏": 1, "导出": 1}

# 本次现场两条命运轴：条目锚 → 对外短名。顺序固定：反对称在前，传递在后。
命运轴: list[tuple[str, str]] = [
    ("le_antisymm_gap", "反对称"),
    ("le_trans_gap", "传递"),
]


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


def 命运两行(scan: dict[str, Any]) -> list[dict[str, str]]:
    """从同一次扫描快照逐条对拍两条命运的实得。

    优先按条目里的锚定位；旧快照无锚时退化为标题包含短名。
    每行都给出可字面核对的 ``轴=实得`` 文本，且两条永远分开返回。
    """
    rows = scan.get("条目") or []
    by_anchor = {r.get("锚"): r for r in rows if r.get("锚")}
    out: list[dict[str, str]] = []
    for anchor, short in 命运轴:
        row = by_anchor.get(anchor)
        if row is None:
            row = next((r for r in rows if short in str(r.get("标题", ""))), None)
        status = str((row or {}).get("状态") or "未找到")
        title = str((row or {}).get("标题") or "")
        out.append(
            {
                "轴": short,
                "锚": anchor,
                "标题": title,
                "实得": status,
                "行": f"{short}={status}",
            }
        )
    return out


def 命运向量(scan: dict[str, Any]) -> str:
    """供日志/核对用的单行向量（注意：导出与页面对读仍须分行展示）。"""
    return ";".join(item["行"] for item in 命运两行(scan))
