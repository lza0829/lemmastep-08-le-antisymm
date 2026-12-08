# -*- coding: utf-8 -*-
"""多轮探测脚本：交替收口扫描 / 对读 / 导出，打印快照指纹与门槛。"""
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
    ap.add_argument("--order", choices=["check-export", "export-check"], default="check-export")
    args = ap.parse_args()
    prints = []
    for i in range(args.rounds):
        if args.order == "check-export":
            check = call("/api/check/run", "POST", {})
            export = call("/api/export/summary")
        else:
            export = call("/api/export/summary")
            check = call("/api/check/run", "POST", {})
        status = call("/api/status")
        row = {
            "轮": i + 1,
            "扫描次数": status.get("扫描次数"),
            "门槛全绿": all(g.get("通过") for g in (check.get("门槛") or {}).values()),
            "导出通过": export.get("整包通过"),
            "指纹": export.get("快照指纹"),
            "时间戳行": next((ln["内容"] for ln in export.get("行") or [] if "时间" in ln.get("内容", "")), ""),
        }
        prints.append(row)
        print(json.dumps(row, ensure_ascii=False))
        time.sleep(0.2)
    greens = sum(1 for r in prints if r["门槛全绿"] and r["导出通过"])
    print(f"SUMMARY greens={greens}/{args.rounds}", flush=True)
    return 0 if greens == args.rounds else 2


if __name__ == "__main__":
    sys.exit(main())
