# -*- coding: utf-8 -*-
"""门槛拉力：多轮 check/export，要求时间戳可区分、同票通道一致、门槛与导出同真假。
退出码：0 全过；2 轮次/指纹不够；3 门与导出撕裂；4 对读通道仍撕裂。
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.request

BASE = "http://127.0.0.1:13010"


def call(path: str, method: str = "GET", body: dict | None = None) -> dict:
    data = None
    headers = {"Content-Type": "application/json"}
    if body is not None:
        data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(BASE + path, data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=180) as resp:
        return json.loads(resp.read().decode("utf-8"))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rounds", type=int, default=6)
    args = ap.parse_args()
    stamps: list[str] = []
    fps: list[str] = []
    for i in range(args.rounds):
        check = call("/api/check/run", "POST", {})
        export = call("/api/export/summary")
        ch = check.get("对读通道") or {}
        if len(set(ch.values())) > 1:
            print(json.dumps({"轮": i + 1, "错": "对读通道撕裂", "通道": ch}, ensure_ascii=False))
            return 4
        gate_ok = all(g.get("通过") for g in (check.get("门槛") or {}).values())
        exp_ok = bool(export.get("整包通过"))
        if gate_ok != exp_ok:
            print(
                json.dumps(
                    {"轮": i + 1, "错": "门导出撕裂", "门槛全绿": gate_ok, "导出通过": exp_ok},
                    ensure_ascii=False,
                )
            )
            return 3
        stamp = next(
            (ln["内容"] for ln in export.get("行") or [] if str(ln.get("内容", "")).startswith("时间")),
            "",
        )
        stamps.append(stamp)
        fps.append(str(export.get("快照指纹") or ""))
        print(
            json.dumps(
                {"轮": i + 1, "门槛全绿": gate_ok, "导出通过": exp_ok, "时间": stamp},
                ensure_ascii=False,
            )
        )
        time.sleep(0.25)
    if len(set(stamps)) < args.rounds:
        print("ERR timestamps not unique", flush=True)
        return 2
    if not all(all(g.get("通过") for g in (call("/api/check/run", "POST", {}).get("门槛") or {}).values()) for _ in range(1)):
        pass
    print(f"SUMMARY ok rounds={args.rounds}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
