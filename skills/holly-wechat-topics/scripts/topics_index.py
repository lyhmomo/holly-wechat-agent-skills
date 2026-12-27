#!/usr/bin/env python3
"""历史稿件选题索引：扫描 drafts/*/article.yaml，输出去重/状态表。

选题前跑一遍，避免重复写，并区分“仅进草稿箱”和“已群发有永久链接”。

用法（仓库根）：
    python topics_index.py                 # Markdown 表打印到屏幕
    python topics_index.py --csv reports/topic-index.csv
    python topics_index.py --status published
"""

from __future__ import annotations

import argparse
import csv
import re
import sys
from pathlib import Path

try:
    import yaml
except ImportError:  # pragma: no cover
    print("[ERROR] 需要 PyYAML：pip install pyyaml", file=sys.stderr)
    sys.exit(2)


def _root() -> Path:
    here = Path(__file__).resolve()
    candidate = here.parents[4]
    if (candidate / "drafts").is_dir():
        return candidate
    cur = Path.cwd().resolve()
    for p in [cur, *cur.parents]:
        if (p / "drafts").is_dir():
            return p
    return candidate


ROOT = _root()
DRAFTS = ROOT / "drafts"


def _date_from_dir(name: str) -> str:
    m = re.match(r"(\d{4})(\d{2})(\d{2})", name)
    return f"{m.group(1)}-{m.group(2)}-{m.group(3)}" if m else ""


def _as_list(v) -> list[str]:
    if isinstance(v, list):
        return [str(x) for x in v]
    if isinstance(v, str) and v.strip():
        return [v.strip()]
    return []


def status_of(meta: dict) -> str:
    if str(meta.get("published_url") or "").strip():
        return "published"
    if str(meta.get("publish_method_actual") or "").strip().lower() in ("freepublish", "published"):
        return "published"
    mid = str(meta.get("draft_media_id") or meta.get("media_id") or "").strip()
    if mid or meta.get("publish_completed") is True:
        return "draft-pushed"
    return "writing"


STATUS_CN = {
    "published": "已群发",
    "draft-pushed": "草稿已推送",
    "writing": "写作/未推送",
}


def collect() -> list[dict]:
    rows = []
    if not DRAFTS.is_dir():
        return rows
    for d in sorted(DRAFTS.iterdir(), reverse=True):
        if not d.is_dir():
            continue
        yf = d / "article.yaml"
        meta = {}
        if yf.is_file():
            try:
                meta = yaml.safe_load(yf.read_text(encoding="utf-8")) or {}
            except Exception:  # noqa: BLE001
                meta = {}
        title = str(meta.get("title") or d.name)
        tags = _as_list(meta.get("tags"))
        cat = str(meta.get("article_category") or "").strip()
        if cat and cat not in tags:
            tags.insert(0, cat)
        scheme = str(
            meta.get("format_scheme")
            or meta.get("default_format_scheme")
            or ""
        ).strip()
        rows.append({
            "date": _date_from_dir(d.name),
            "title": title,
            "status": status_of(meta),
            "tags": "/".join(tags[:3]),
            "scheme": scheme,
            "published_url": str(meta.get("published_url") or "").strip(),
            "draft_media_id": "有" if str(
                meta.get("draft_media_id") or meta.get("media_id") or ""
            ).strip() else "",
            "dir": d.name,
        })
    return rows


def print_md(rows: list[dict]) -> None:
    print("| 日期 | 标题 | 状态 | 标签 | 配色 | 草稿ID | 目录 |")
    print("|---|---|---|---|---|---|---|")
    for r in rows:
        print(
            f"| {r['date']} | {r['title']} | {STATUS_CN.get(r['status'], r['status'])} "
            f"| {r['tags']} | {r['scheme']} | {r['draft_media_id']} | {r['dir']} |"
        )
    counts: dict[str, int] = {}
    for r in rows:
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    summary = "，".join(f"{STATUS_CN.get(k,k)} {v}" for k, v in sorted(counts.items()))
    print(f"\n共 {len(rows)} 篇：{summary}。")
    print("提示：仅“已群发”且有 published_url 的文章适合作为文末永久推荐；"
          "草稿临时链不能写进正文。")


def write_csv(rows: list[dict], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fields = ["date", "title", "status", "tags", "scheme",
              "published_url", "draft_media_id", "dir"]
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for r in rows:
            w.writerow(r)
    print(f"[OK] 已导出 {len(rows)} 条：{path}")


def main() -> int:
    ap = argparse.ArgumentParser(description="历史稿件选题/状态索引")
    ap.add_argument("--csv", default="", help="导出 CSV 路径（如 reports/topic-index.csv）")
    ap.add_argument("--status", choices=list(STATUS_CN), default="",
                    help="只看某一状态")
    args = ap.parse_args()

    rows = collect()
    if args.status:
        rows = [r for r in rows if r["status"] == args.status]
    if not rows:
        print("没有匹配的稿件。")
        return 0
    if args.csv:
        write_csv(rows, Path(args.csv))
    else:
        print_md(rows)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
