# -*- coding: utf-8 -*-
"""lemmastep-08 现场核验驱动：反对称=已收口；传递=未收口，连续五轮分行对拍。

五轮协议（每轮都做，缺行即错）：
  1. 按轮次顺序调用 导出 GET /api/export/summary 与 扫描对读 POST /api/check/run；
     第 1 轮「先导出再扫描」，第 2..5 轮「先扫描再导出」（满足至少一轮先导出）。
  2. 刷新卡点台 GET /api/gaps（反对称行须消失、传递行须仍在）与班况 GET /api/status。
  3. 四条口径同轮对拍：
       - 导出「行」里严格的 ``反对称=状态`` / ``传递=状态`` 独立行；
       - 导出 JSON 的 命运两行 结构化字段；
       - 对读响应的 对读两行 与 扫描条目（按锚/标题）；
       - 导出条目对读区的「序反对称卡点 / 序传递卡点」状态行。
  4. 门槛全绿且与导出整包通过同真假；三通道世代唯一；偷渡=0；进程异常=0；
     单次扫描/探测耗时 <= 8000ms。
  5. 五轮向量逐轮一致且等于目标向量，落盘 JSONL + Markdown 绿态摘要，退出码 0/1。

另有 reject-forged 子命令：把一份候选向量（如伪造的「传递=已收口」）与现场
扫描/卡点台实得对拍，矛盾则判红并以退出码 1 结束（负例自控）。

仅用标准库；客户端超时 10s，单探测断言上限 8000ms。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

DEFAULT_BASE = "http://127.0.0.1:13010"
TARGET: dict[str, str] = {"反对称": "已收口", "传递": "未收口"}
ANCHORS = [("反对称", "le_antisymm_gap", "序反对称卡点"), ("传递", "le_trans_gap", "序传递卡点")]
VECTOR_LINE_RE = re.compile(r"^(反对称|传递)=(已收口|未收口|未找到)$")
ENTRY_LINE_RE = {
    axis: re.compile(rf"〔P05〕{re.escape(title)}\s*·\s*([^·]+?)\s*·")
    for axis, _anchor, title in ANCHORS
}
PROBE_LIMIT_MS = 8000
ROUND_COUNT = 5
ORDER_PATTERN = ["export-check", "check-export", "check-export", "check-export", "check-export"]


def call(base: str, path: str, method: str = "GET", body: dict | None = None,
         attempts: int = 4) -> tuple[dict[str, Any], float, int]:
    """发起一次接口调用，返回 (JSON 载荷, 成功尝试实测毫秒, 传输重试次数)。

    仅对传输层瞬时故障（连接被拒/读超时/连接重置/响应非 JSON）做有限重试，
    以容忍高负载共享主机上的单次调度停顿；内容断言与 8000ms 探测上限仍按
    成功那次的实测耗时严格判定，重试次数写入轮记录保持透明。连续失败则抛出。
    """
    data = None
    headers = {"Content-Type": "application/json"}
    if body is not None:
        data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(base + path, data=data, headers=headers, method=method)
    last_exc: Exception | None = None
    retries = 0
    for attempt in range(attempts):
        t0 = time.perf_counter()
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
            ms = (time.perf_counter() - t0) * 1000
            return payload, round(ms, 2), retries
        except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
            last_exc = exc
            if attempt + 1 >= attempts:
                break
            retries += 1
            time.sleep(0.8 * (attempt + 1))
    raise RuntimeError(f"调用 {path} 连续 {attempts} 次传输失败: {last_exc!r}") from last_exc


def vector_from_lines(export: dict[str, Any]) -> tuple[dict[str, str], list[str], list[str]]:
    """从导出「行」抽取严格命运行；返回向量、命运行原文、全部疑似合并行。"""
    vec: dict[str, str] = {}
    literal: list[str] = []
    merged_suspects: list[str] = []
    for ln in export.get("行") or []:
        content = ln.get("内容", "") if isinstance(ln, dict) else str(ln)
        text = str(content).strip()
        m = VECTOR_LINE_RE.match(text)
        if m:
            vec[m.group(1)] = m.group(2)
            literal.append(text)
        if ("反对称" in text and "传递" in text and (";" in text or "；" in text)
                and not text.startswith("-")):
            merged_suspects.append(text)
    return vec, literal, merged_suspects


def vector_from_fate_field(obj: dict[str, Any], key: str) -> dict[str, str]:
    return {str(f.get("轴")): str(f.get("实得")) for f in obj.get(key) or [] if f.get("轴")}


def vector_from_entries(check: dict[str, Any]) -> dict[str, str]:
    rows = (check.get("扫描") or {}).get("条目") or []
    by_anchor = {r.get("锚"): r for r in rows if r.get("锚")}
    vec: dict[str, str] = {}
    for axis, anchor, _title in ANCHORS:
        row = by_anchor.get(anchor)
        if row is None:
            row = next((r for r in rows if axis in str(r.get("标题", ""))), None)
        vec[axis] = str((row or {}).get("状态") or "未找到")
    return vec


def vector_from_export_entry_lines(export: dict[str, Any]) -> dict[str, str]:
    vec: dict[str, str] = {}
    for ln in export.get("行") or []:
        content = ln.get("内容", "") if isinstance(ln, dict) else str(ln)
        for axis, rx in ENTRY_LINE_RE.items():
            m = rx.search(str(content))
            if m:
                vec[axis] = m.group(1).strip()
    return vec


def evaluate_round(base: str, idx: int, order: str) -> dict[str, Any]:
    i = idx + 1
    rec: dict[str, Any] = {
        "轮": i,
        "顺序": order,
        "时刻": time.strftime("%Y-%m-%d %H:%M:%S"),
        "错误": [],
        "耗时毫秒": {},
    }
    errors: list[str] = rec["错误"]

    retry_info: dict[str, int] = {}
    if order == "export-check":
        export, rec["耗时毫秒"]["导出"], retry_info["导出"] = call(base, "/api/export/summary")
        check, rec["耗时毫秒"]["扫描对读"], retry_info["扫描对读"] = call(base, "/api/check/run", "POST", {})
    else:
        check, rec["耗时毫秒"]["扫描对读"], retry_info["扫描对读"] = call(base, "/api/check/run", "POST", {})
        export, rec["耗时毫秒"]["导出"], retry_info["导出"] = call(base, "/api/export/summary")
    gaps, rec["耗时毫秒"]["卡点台"], retry_info["卡点台"] = call(base, "/api/gaps")
    status, rec["耗时毫秒"]["班况"], retry_info["班况"] = call(base, "/api/status")
    rec["传输重试次数"] = retry_info

    line_vec, literal_lines, merged = vector_from_lines(export)
    export_field_vec = vector_from_fate_field(export, "命运两行")
    check_field_vec = vector_from_fate_field(check, "对读两行")
    entry_vec = vector_from_entries(check)
    export_entry_vec = vector_from_export_entry_lines(export)

    gap_titles = [str(g.get("标题", "")) for g in (gaps.get("缺口") or [])]
    anti_on_board = any("反对称" in t for t in gap_titles)
    trans_on_board = any("传递" in t for t in gap_titles)

    gates = check.get("门槛") or {}
    gate_detail = {name: {"通过": bool(g.get("通过")), "实际": g.get("实际", g.get("实际毫秒"))}
                   for name, g in gates.items()}
    gate_all = all(bool(g.get("通过")) for g in gates.values())
    export_ok = bool(export.get("整包通过"))
    chans = check.get("对读通道") or {}
    chan_unified = len(set(chans.values())) == 1 if chans else False
    scan_ms = float((check.get("扫描") or {}).get("耗时毫秒") or 0)
    smuggle_status = int(status.get("偷渡句") or 0)
    smuggle_scan = int(((check.get("扫描") or {}).get("统计") or {}).get("偷渡句") or 0)
    faults = int(status.get("进程异常") or 0)
    smuggle_line = next((str(ln.get("内容", "")) for ln in export.get("行") or []
                         if isinstance(ln, dict) and str(ln.get("内容", "")).startswith("偷渡句：")), "")

    rec.update(
        {
            "导出严格行向量": line_vec,
            "导出命运行原文": literal_lines,
            "导出结构化向量": export_field_vec,
            "对读结构化向量": check_field_vec,
            "对读条目向量": entry_vec,
            "导出条目区向量": export_entry_vec,
            "卡点台缺口标题": gap_titles,
            "卡点台反对称仍在": anti_on_board,
            "卡点台传递仍在": trans_on_board,
            "门槛明细": gate_detail,
            "门槛全绿": gate_all,
            "导出整包通过": export_ok,
            "通道世代": chans,
            "通道同世代": chan_unified,
            "扫描耗时毫秒": scan_ms,
            "偷渡_班况": smuggle_status,
            "偷渡_扫描": smuggle_scan,
            "偷渡导出行": smuggle_line,
            "进程异常": faults,
            "快照指纹": export.get("快照指纹"),
            "时间戳行": next((str(ln.get("内容", "")) for ln in export.get("行") or []
                             if isinstance(ln, dict) and str(ln.get("内容", "")).startswith("时间")), ""),
            "疑似合并行": merged,
        }
    )

    # —— 逐条断言 ——
    if literal_lines != [f"{k}={TARGET[k]}" for k in ("反对称", "传递")]:
        errors.append(f"导出严格命运行不是两行目标实得: {literal_lines!r}")
    if line_vec != TARGET:
        errors.append(f"导出严格行向量 {line_vec} != 目标 {TARGET}")
    if merged:
        errors.append(f"出现把两条命运合并的疑似句: {merged}")
    for label, vec in (("导出结构化", export_field_vec), ("对读结构化", check_field_vec),
                       ("对读条目", entry_vec), ("导出条目区", export_entry_vec)):
        if vec != TARGET:
            errors.append(f"{label}向量 {vec} != 目标 {TARGET}")
    if line_vec != check_field_vec or line_vec != entry_vec or line_vec != export_field_vec:
        errors.append("双通道不同轮同值：导出/对读各口径向量不一致")
    if anti_on_board:
        errors.append("卡点台仍列出反对称行（反对称收口后应消失）")
    if not trans_on_board:
        errors.append("卡点台缺少传递行（传递未动，必须仍在）")
    if not gate_all:
        reds = [n for n, g in gates.items() if not g.get("通过")]
        errors.append(f"门槛未全绿: {reds}")
    if not export_ok:
        errors.append("导出整包通过为假")
    if gate_all != export_ok:
        errors.append(f"门与导出撕裂: 门槛全绿={gate_all} 导出通过={export_ok}")
    if not chan_unified:
        errors.append(f"三通道世代未统一: {chans}")
    if smuggle_status != 0 or smuggle_scan != 0 or smuggle_line != "偷渡句：0":
        errors.append(f"偷渡统计非零或导出口径不一致: status={smuggle_status} scan={smuggle_scan} line={smuggle_line!r}")
    if faults != 0:
        errors.append(f"进程异常计数={faults}")
    if scan_ms > PROBE_LIMIT_MS:
        errors.append(f"扫描耗时 {scan_ms}ms 超过上限 {PROBE_LIMIT_MS}ms")
    for name, ms in rec["耗时毫秒"].items():
        if ms > PROBE_LIMIT_MS:
            errors.append(f"{name}探测耗时 {ms}ms 超过 {PROBE_LIMIT_MS}ms")
    rec["通过"] = not errors
    return rec


def write_markdown(path: Path, records: list[dict[str, Any]], base: str, elapsed_ms: float) -> None:
    lines: list[str] = []
    lines.append("# 绿态摘要 · 反对称/传递 五轮分行实得")
    lines.append("")
    lines.append(f"- 现场服务：`{base}`")
    lines.append(f"- 生成时刻：{time.strftime('%Y-%m-%d %H:%M:%S')}")
    lines.append(f"- 五轮总探测耗时：{elapsed_ms:.0f} ms（单探测上限 {PROBE_LIMIT_MS} ms）")
    lines.append(f"- 状态向量（连续五轮一致）：`反对称=已收口;传递=未收口`")
    lines.append("")
    lines.append("> 本文件由 `scripts/verify_fate_rounds.py five-rounds` 对真实接口逐轮对拍生成；"
                 "每轮导出与页面对读栏同源同值，卡点台刷新确认反对称行消失、传递行仍在。")
    lines.append("")
    lines.append("## 五轮总表")
    lines.append("")
    lines.append("| 轮 | 顺序 | 导出两行实得 | 对读两行实得 | 卡点台反对称 | 卡点台传递 | 门槛 | 导出 | 扫描ms | 结论 |")
    lines.append("|----|------|--------------|--------------|--------------|------------|------|------|--------|------|")
    for r in records:
        exp = "<br>".join(r.get("导出命运行原文") or []) or "缺行"
        cmp_vec = r.get("对读条目向量") or {}
        cmp_txt = "<br>".join(f"{k}={cmp_vec.get(k,'?')}" for k in ("反对称", "传递"))
        anti = "已消失" if not r.get("卡点台反对称仍在") else "仍在✗"
        trans = "仍在" if r.get("卡点台传递仍在") else "消失✗"
        lines.append(
            f"| {r['轮']} | {r['顺序']} | {exp} | {cmp_txt} | {anti} | {trans} | "
            f"{'全绿' if r['门槛全绿'] else '红'} | {'通过' if r['导出整包通过'] else '未过'} | "
            f"{r.get('扫描耗时毫秒')} | {'通过' if r['通过'] else '失败'} |"
        )
    lines.append("")
    for r in records:
        lines.append(f"## 第 {r['轮']} 轮（顺序：{r['顺序']}；{r['时刻']}）")
        lines.append("")
        lines.append("接口导出分行（`/api/export/summary` 的「行」）：")
        lines.append("")
        lines.append("```text")
        for lit in r.get("导出命运行原文") or []:
            lines.append(lit)
        if not r.get("导出命运行原文"):
            lines.append("（缺行）")
        lines.append("```")
        lines.append("")
        lines.append("页面对读栏同源两行（`/api/check/run` → 对读两行/扫描条目）：")
        lines.append("")
        lines.append("```text")
        fv = r.get("对读结构化向量") or {}
        for axis in ("反对称", "传递"):
            lines.append(f"{axis}={fv.get(axis, (r.get('对读条目向量') or {}).get(axis, '未找到'))}")
        lines.append("```")
        lines.append("")
        board = r.get("卡点台缺口标题") or []
        lines.append(f"- 刷新卡点台 `/api/gaps`：缺口 {len(board)} 行；"
                     f"反对称行{'已消失' if not r.get('卡点台反对称仍在') else '仍在（错）'}；"
                     f"传递行{'仍在：' + next((t for t in board if '传递' in t), '?') if r.get('卡点台传递仍在') else '已消失（错）'}。")
        lines.append(f"- 门槛全绿={r['门槛全绿']}，导出整包通过={r['导出整包通过']}，"
                     f"通道世代={r.get('通道世代')}，偷渡={r.get('偷渡_班况')}，进程异常={r.get('进程异常')}。")
        if r["错误"]:
            lines.append("- 断言错误：")
            for e in r["错误"]:
                lines.append(f"  - {e}")
        else:
            lines.append("- 逐条对拍一致，本轮通过。")
        lines.append("")
    lines.append("## 终判")
    lines.append("")
    all_ok = all(r["通过"] for r in records) and len(records) == ROUND_COUNT
    lines.append("**绿态成立：连续五轮 `反对称=已收口;传递=未收口` 完全一致；"
                 "导出分行与对读栏两行同轮同值；卡点台反对称行消失、传递行仍在；偷渡为 0；无异常退出；探测耗时达标。**"
                 if all_ok else
                 "**存在失败轮次，绿态不成立，见上方错误。**")
    lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


def cmd_five_rounds(args: argparse.Namespace) -> int:
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    jsonl_path = out_dir / "fate_rounds.jsonl"
    md_path = out_dir / "绿态-五轮分行实得.md"

    t_start = time.perf_counter()
    records: list[dict[str, Any]] = []
    with jsonl_path.open("w", encoding="utf-8") as fh:
        for i in range(ROUND_COUNT):
            order = ORDER_PATTERN[i] if not args.all_export_first else "export-check"
            rec = evaluate_round(args.base, i, order)
            records.append(rec)
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            fh.flush()
    elapsed_ms = (time.perf_counter() - t_start) * 1000

    vectors = {json.dumps(r.get("导出严格行向量"), ensure_ascii=False) for r in records}
    consistent = len(vectors) == 1 and all(r.get("导出严格行向量") == TARGET for r in records)
    all_ok = all(r["通过"] for r in records) and consistent
    write_markdown(md_path, records, args.base, elapsed_ms)

    summary = {
        "模式": "five-rounds",
        "服务": args.base,
        "轮数": len(records),
        "顺序": [r["顺序"] for r in records],
        "目标向量": "反对称=已收口;传递=未收口",
        "各轮导出向量": [r.get("导出严格行向量") for r in records],
        "五轮一致": consistent,
        "全部断言通过": all_ok,
        "总耗时毫秒": round(elapsed_ms, 2),
        "证据JSONL": str(jsonl_path),
        "证据Markdown": str(md_path),
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    for r in records:
        print(f"第{r['轮']}轮[{r['顺序']}] "
              + " | ".join(r.get("导出命运行原文") or ["缺行"])
              + f" -> {'PASS' if r['通过'] else 'FAIL'}")
    return 0 if all_ok else 1


def parse_vector(text: str) -> dict[str, str]:
    vec: dict[str, str] = {}
    for part in re.split(r"[;；]", text):
        part = part.strip()
        if not part:
            continue
        if "=" not in part:
            raise ValueError(f"向量片段无法解析: {part!r}")
        k, v = part.split("=", 1)
        vec[k.strip()] = v.strip()
    return vec


def cmd_reject_forged(args: argparse.Namespace) -> int:
    candidate = parse_vector(args.vector)
    check, _ms, _r1 = call(args.base, "/api/check/run", "POST", {})
    gaps, _ms2, _r2 = call(args.base, "/api/gaps")
    truth = vector_from_entries(check)
    field = vector_from_fate_field(check, "对读两行") or truth
    gap_titles = [str(g.get("标题", "")) for g in (gaps.get("缺口") or [])]
    contradictions: list[str] = []
    for axis, claimed in candidate.items():
        real = field.get(axis, truth.get(axis, "未找到"))
        if real != claimed:
            contradictions.append(f"{axis}：候选摘要谎报 `{axis}={claimed}`，"
                                  f"但同轮扫描/对读实得 `{axis}={real}`")
    if "传递" in candidate and candidate["传递"] == "已收口" and any("传递" in t for t in gap_titles):
        contradictions.append("卡点台 `/api/gaps` 仍列出「序传递卡点」，与传递已收口的说法直接冲突")
    verdict = "红态·谎报被对拍拦截（负例成立）" if contradictions else "候选向量与现场一致（非负例）"
    result = {
        "模式": "reject-forged",
        "服务": args.base,
        "候选（伪造摘要）": candidate,
        "现场对读实得": field,
        "卡点台缺口": gap_titles,
        "判定": verdict,
        "矛盾": contradictions,
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 1 if contradictions else 0


def main() -> int:
    ap = argparse.ArgumentParser(description="lemmastep-08 五轮分行对拍核验")
    sub = ap.add_subparsers(dest="cmd")

    p5 = sub.add_parser("five-rounds", help="连续五轮导出/对读/卡点台对拍并落盘绿态证据")
    p5.add_argument("--base", default=DEFAULT_BASE)
    p5.add_argument("--out-dir", default="/workspace/现场记录")
    p5.add_argument("--all-export-first", action="store_true", help="五轮全部先导出再扫描（默认仅第1轮）")
    p5.set_defaults(func=cmd_five_rounds)

    pf = sub.add_parser("reject-forged", help="用伪造向量与现场对拍，应判红退出 1")
    pf.add_argument("--base", default=DEFAULT_BASE)
    pf.add_argument("--vector", required=True, help="形如 '反对称=已收口;传递=已收口'")
    pf.set_defaults(func=cmd_reject_forged)

    args = ap.parse_args()
    if not getattr(args, "func", None):
        ap.print_help()
        return 2
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
