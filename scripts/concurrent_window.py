# -*- coding: utf-8 -*-
"""双通道：主线程整批演练，旁线程窗内扫描；核对班况增量与演练世代。"""
from __future__ import annotations

import json
import sys
import threading
import time
import urllib.request

BASE = "http://127.0.0.1:13010"


def call(path: str, method: str = "GET", body: dict | None = None) -> dict:
    data = None
    headers = {"Content-Type": "application/json"}
    if body is not None:
        data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(BASE + path, data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=300) as resp:
        return json.loads(resp.read().decode("utf-8"))


def main() -> int:
    before = call("/api/status")
    start_scans = int(before.get("扫描次数") or 0)
    errors: list[str] = []
    scan_ok = {"n": 0}

    def side() -> None:
        time.sleep(0.05)
        for _ in range(4):
            try:
                call("/api/check/run", "POST", {})
                scan_ok["n"] += 1
            except Exception as ex:  # noqa: BLE001
                errors.append(str(ex))
            time.sleep(0.08)

    t = threading.Thread(target=side, daemon=True)
    t.start()
    batch = call("/api/drill/run-all", "POST", {})
    t.join(timeout=60)
    after = call("/api/status")
    delta = int(after.get("扫描次数") or 0) - start_scans
    print(
        json.dumps(
            {
                "窗内成功扫描": scan_ok["n"],
                "班况扫描增量": delta,
                "旁路错误": errors[:5],
                "整批未过": batch.get("未过条数"),
                "演练世代": batch.get("演练世代"),
                "进程异常合计": batch.get("进程异常合计"),
            },
            ensure_ascii=False,
        )
    )
    if scan_ok["n"] < 4 or delta < 4 or errors:
        return 2
    if int(batch.get("未过条数") or 0) != 0:
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
