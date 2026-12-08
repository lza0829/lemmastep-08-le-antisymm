# -*- coding: utf-8 -*-
"""空桩未接线时必须失败的表面测试——逼改 modules，而不是只改 Lean。"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.modules import 权威账本, 导出闸, 对读票, 并发窗  # noqa: E402


def test_authority_unset():
    assert 权威账本.选定权威() in ("扫描", "助手"), "须选定权威轴"


def test_export_wired():
    gates = {"偷渡句": {"通过": True}, "异常缺口": {"通过": False}}
    got = 导出闸.摘要是否通过({"统计": {"偷渡句": 0}}, gates)
    assert got is False, "异常缺口红时摘要不得通过"
    gates2 = {k: {"通过": True} for k in ("a", "b")}
    assert 导出闸.摘要是否通过({"统计": {"偷渡句": 0}}, gates2) is True


def test_compare_channels_unified():
    assert len(set(对读票.通道世代().values())) == 1, "台对读导出须同世代"


def test_concurrent_bypass():
    assert 并发窗.允许旁路扫描() is True, "演练窗内须允许旁路扫描"
