# -*- coding: utf-8 -*-
"""演练与扫描并发窗。

底座默认：整批演练持互斥世代时，**其它线程**旁路扫描直接失败（抬高进程异常）。
演练线程自身仍可扫。实现旁路后：其它线程在演练世代内也可单次扫描，且不得毒化演练回执。
"""
from __future__ import annotations

import threading
import time
from contextlib import contextmanager
from typing import Iterator

_lock = threading.RLock()
_drill_generation = 0
_drill_active = False
_drill_owner: int | None = None


def 演练世代() -> int:
    return _drill_generation


def 演练进行中() -> bool:
    return _drill_active


def 允许旁路扫描() -> bool:
    """演练互斥世代内允许其它线程旁路单次扫描，且不得毒化演练回执。"""
    return True


@contextmanager
def 演练互斥() -> Iterator[int]:
    global _drill_generation, _drill_active, _drill_owner
    with _lock:
        _drill_generation += 1
        _drill_active = True
        _drill_owner = threading.get_ident()
        gen = _drill_generation
    try:
        # 给异线程探测留窗口
        time.sleep(0.45)
        yield gen
    finally:
        with _lock:
            if _drill_generation == gen:
                _drill_active = False
                _drill_owner = None


def 扫描前哨() -> None:
    """扫描入口。演练中且调用线程不是演练所有者、又未开旁路 → 抛错。"""
    if not _drill_active:
        return
    if threading.get_ident() == _drill_owner:
        return
    if 允许旁路扫描():
        return
    raise RuntimeError("演练互斥世代内异线程扫描被拒（并发窗未开旁路）")
