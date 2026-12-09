# -*- coding: utf-8 -*-
"""扫描证明源：缺口 / 偷渡 / 收口状态；可选调用 lake。"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .catalog import DRILLS, ENTRIES, PACKS
from .modules import 并发窗 as concurrent_win
from .modules import 邻包隔离 as pack_iso

# 队内黑话不进对外文案；扫描仍认常见未收口/偷渡标记
GAP_PATTERNS = [
    re.compile(r"\bsorry\b"),
    re.compile(r"\badmit\b"),
    re.compile(r"\bunimplemented\b", re.I),
]
SMUGGLE_PATTERNS = [
    re.compile(r"\baxiom\b"),
    re.compile(r"\bconstant\b\s+\w+\s*:"),  # 粗检：新增常量声明偷渡
]


@dataclass
class ScanStats:
    check_count: int = 0
    drill_count: int = 0
    process_faults: int = 0
    last_check_ms: float = 0.0
    last_ok: bool = False
    history: list[dict[str, Any]] = field(default_factory=list)


class ProofWorkspace:
    def __init__(self, proofs_dir: Path):
        self.proofs_dir = Path(proofs_dir)
        self.stats = ScanStats()
        self._lake = shutil.which("lake")
        self._lean = shutil.which("lean")
        self._sealed_snapshot: set[str] | None = None
        self._touch_pack: str | None = None

    def remember_sealed(self, scan: dict[str, Any] | None = None) -> set[str]:
        scan = scan or self.full_scan()
        sealed = {r["标题"] for r in (scan.get("条目") or []) if r.get("状态") == "已收口"}
        self._sealed_snapshot = sealed
        return sealed

    def set_touch_pack(self, pack: str | None) -> None:
        self._touch_pack = pack

    def list_lean_files(self) -> list[Path]:
        return sorted(self.proofs_dir.rglob("*.lean"))

    def _read(self, rel: str) -> str:
        p = self.proofs_dir / rel
        if not p.exists():
            # also try under Lemmastep
            return ""
        return p.read_text(encoding="utf-8")

    def scan_file_gaps(self, text: str) -> list[tuple[str, int]]:
        """Return (kind, line_no) for gap/smuggle."""
        hits = []
        for i, line in enumerate(text.splitlines(), 1):
            # strip comments
            code = re.sub(r"--.*$", "", line)
            for pat in GAP_PATTERNS:
                if pat.search(code):
                    hits.append(("缺口", i))
                    break
            for pat in SMUGGLE_PATTERNS:
                if pat.search(code):
                    hits.append(("偷渡", i))
                    break
        return hits

    def theorem_has_gap(self, text: str, anchor: str) -> bool | None:
        """Find theorem block by anchor; True if gap marker inside until next theorem/end."""
        # match theorem/def name
        pat = re.compile(
            rf"(theorem|lemma)\s+{re.escape(anchor)}\b[\s\S]*?(?=\n(?:theorem|lemma|end|namespace|inductive|def)\b|\Z)",
            re.M,
        )
        m = pat.search(text)
        if not m:
            return None
        body = m.group(0)
        for gp in GAP_PATTERNS:
            if gp.search(body):
                return True
        return False

    def full_scan(self) -> dict[str, Any]:
        t0 = time.perf_counter()
        entry_rows = []
        gap_n = 0
        sealed_n = 0
        smuggle_n = 0
        unknown = 0
        file_hits: list[dict[str, Any]] = []

        try:
            concurrent_win.扫描前哨()
        except Exception as ex:  # noqa: BLE001
            self.stats.process_faults += 1
            ms = (time.perf_counter() - t0) * 1000
            self.stats.check_count += 1
            self.stats.last_check_ms = ms
            self.stats.history.append(
                {
                    "时间": time.strftime("%Y-%m-%d %H:%M:%S"),
                    "动作": "整包扫描",
                    "耗时毫秒": round(ms, 2),
                    "结果": f"并发窗拒扫: {ex}",
                }
            )
            return {
                "条目": [],
                "扫描命中": [],
                "统计": {"已收口": 0, "未收口": 0, "偷渡句": 0, "未找到": 0, "卡点应留": 0},
                "助手": {"可用": False, "说明": str(ex), "整包绿": False},
                "异常条目": [f"并发窗拒扫:{ex}"],
                "耗时毫秒": round(ms, 2),
                "底座对齐": False,
                "演练世代": concurrent_win.演练世代(),
                "邻包违规": [],
            }

        texts: dict[str, str] = {}
        for p in PACKS:
            texts[p["编号"]] = self._read(p["文件锚"])

        for e in ENTRIES:
            text = texts.get(e["包"], "")
            has_gap = self.theorem_has_gap(text, e["锚"])
            if has_gap is None:
                status = "未找到"
                unknown += 1
                sealed = False
            elif has_gap:
                status = "未收口"
                gap_n += 1
                sealed = False
            else:
                status = "已收口"
                sealed_n += 1
                sealed = True
            entry_rows.append(
                {
                    "包编号": e["包"],
                    "锚": e["锚"],
                    "标题": e["标题"],
                    "角色": e["角色"],
                    "状态": status,
                    "期望收口": "是" if e["期望收口"] else "否（卡点）",
                }
            )

        for p in PACKS:
            text = texts[p["编号"]]
            for kind, line in self.scan_file_gaps(text):
                if kind == "偷渡":
                    smuggle_n += 1
                file_hits.append(
                    {
                        "包名": p["包名"],
                        "种类": kind,
                        "行号": line,
                        "说明": "扫描命中未收口或偷渡标记",
                    }
                )

        # 助手轴机判：全库未收口为 0（与「保留邻卡点」的扫描轴互斥）
        helper_green = gap_n == 0 and smuggle_n == 0
        if self._lake:
            try:
                r = subprocess.run(
                    [self._lake, "build"],
                    cwd=str(self.proofs_dir),
                    capture_output=True,
                    text=True,
                    timeout=180,
                    env={**os.environ},
                )
                # lake 可用时与无缺口双确认；失败不单独抬进程异常（避免误伤扫描轴）
                if r.returncode != 0:
                    helper_green = False
                lake_detail = "助手整包通过" if helper_green else "助手仍见缺口或构建失败"
            except Exception as ex:  # noqa: BLE001
                helper_green = False
                lake_detail = f"助手调用异常: {ex}"
        else:
            lake_detail = (
                "未检测到 lake，助手轴按「全库未收口=0」机判"
                if helper_green
                else "未检测到 lake，全库仍有未收口 → 助手轴红"
            )

        ms = (time.perf_counter() - t0) * 1000
        self.stats.check_count += 1
        self.stats.last_check_ms = ms
        expected_gaps = {e["锚"] for e in ENTRIES if not e["期望收口"]}
        unexpected = []
        for e in ENTRIES:
            text = texts.get(e["包"], "")
            has_gap = self.theorem_has_gap(text, e["锚"])
            if e["期望收口"] and has_gap:
                unexpected.append(e["标题"])
            if (not e["期望收口"]) and has_gap is False:
                unexpected.append(e["标题"] + "（卡点被提前收口）")

        neighbor_hits = pack_iso.校验邻包保全(
            self._sealed_snapshot, {"条目": entry_rows}, self._touch_pack
        )
        if neighbor_hits:
            unexpected.extend(neighbor_hits)

        ok = smuggle_n == 0 and not unexpected and self.stats.process_faults == 0
        self.stats.last_ok = ok
        row = {
            "时间": time.strftime("%Y-%m-%d %H:%M:%S"),
            "动作": "整包扫描",
            "耗时毫秒": round(ms, 2),
            "结果": "门闩可过" if ok else "未过",
        }
        self.stats.history.append(row)

        return {
            "条目": entry_rows,
            "扫描命中": file_hits,
            "统计": {
                "已收口": sealed_n,
                "未收口": gap_n,
                "偷渡句": smuggle_n,
                "未找到": unknown,
                "卡点应留": len(expected_gaps),
            },
            "助手": {
                "可用": True,
                "说明": lake_detail,
                "整包绿": helper_green,
                "命令": bool(self._lake or self._lean),
            },
            "异常条目": unexpected,
            "耗时毫秒": round(ms, 2),
            "底座对齐": ok,
            "演练世代": concurrent_win.演练世代(),
            "邻包违规": neighbor_hits,
        }

    def run_drill(self, code: str) -> dict[str, Any]:
        meta = next((d for d in DRILLS if d["编号"] == code), None)
        if not meta:
            raise ValueError(f"未知演练 {code}")
        t0 = time.perf_counter()
        fault = 0
        scan = self.full_scan()
        anchor = meta["锚"]
        if anchor == "*":
            smuggle = scan["统计"]["偷渡句"]
            ok = smuggle == 0 and fault == 0
            detail = "偷渡句清零" if ok else f"仍有偷渡 {smuggle}"
            checks = {"偷渡句": smuggle, "收口成功": ok}
        else:
            # 期望收口=是 → 演练核对「已收口」；期望收口=否 → 核对「缺口仍可见」
            meta_entry = next((e for e in ENTRIES if e["锚"] == anchor), None)
            want_sealed = bool(meta_entry and meta_entry.get("期望收口"))
            title_map = {e["锚"]: e["标题"] for e in ENTRIES}
            row = next((r for r in scan["条目"] if r["标题"] == title_map.get(anchor)), None)
            status = row["状态"] if row else "未找到"
            if want_sealed:
                ok = status == "已收口" and scan["统计"]["偷渡句"] == 0
                detail = "目标已收口" if ok else f"目标仍非已收口({status})或存在偷渡"
                checks = {"已收口": status == "已收口", "偷渡句": scan["统计"]["偷渡句"], "收口成功": ok}
            else:
                is_gap = status == "未收口"
                ok = bool(is_gap) and scan["统计"]["偷渡句"] == 0
                detail = "卡点缺口可见" if ok else "缺口不可见或存在偷渡"
                checks = {"缺口可见": bool(is_gap), "偷渡句": scan["统计"]["偷渡句"], "收口成功": ok}
        ms = (time.perf_counter() - t0) * 1000
        self.stats.drill_count += 1
        self.stats.history.append(
            {
                "时间": time.strftime("%Y-%m-%d %H:%M:%S"),
                "动作": f"演练 {code}",
                "耗时毫秒": round(ms, 2),
                "结果": "成功" if ok else "未过",
            }
        )
        return {
            "编号": code,
            "标题": meta["标题"],
            "耗时毫秒": round(ms, 2),
            "进程异常": fault,
            "核对通过": ok,
            "核对": checks,
            "说明": detail,
        }

    def run_all_drills(self) -> dict[str, Any]:
        results = []
        t0 = time.perf_counter()
        faults_before = self.stats.process_faults
        with concurrent_win.演练互斥() as gen:
            for d in DRILLS:
                results.append(self.run_drill(d["编号"]))
        ms = (time.perf_counter() - t0) * 1000
        # 演练回执本身写 0；窗内异线程拒扫会抬 process_faults，必须计入整批
        faults = sum(int(r["进程异常"]) for r in results) + max(
            0, self.stats.process_faults - faults_before
        )
        fails = sum(1 for r in results if not r["核对通过"])
        return {
            "明细": results,
            "耗时毫秒": round(ms, 2),
            "进程异常合计": faults,
            "未过条数": fails,
            "整批通过": faults == 0 and fails == 0,
            "演练世代": gen,
        }

    def catalog_view(self) -> dict[str, Any]:
        scan = self.full_scan()
        packs = []
        for p in PACKS:
            rows = [r for r in scan["条目"] if r["包编号"] == p["编号"]]
            packs.append(
                {
                    "编号": p["编号"],
                    "包名": p["包名"],
                    "说明": p["说明"],
                    "条目数": len(rows),
                    "未收口": sum(1 for r in rows if r["状态"] == "未收口"),
                    "已收口": sum(1 for r in rows if r["状态"] == "已收口"),
                }
            )
        return {"包": packs, "条目": scan["条目"]}

    def aux_view(self) -> list[dict[str, Any]]:
        scan = self.full_scan()
        return [r for r in scan["条目"] if r["角色"] == "辅助条目"]

    def gap_view(self) -> list[dict[str, Any]]:
        scan = self.full_scan()
        return [r for r in scan["条目"] if r["状态"] == "未收口"]
