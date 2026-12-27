#!/usr/bin/env python3
"""已群发文章永久链接台账与文末推荐助手。

台账：.aws-article/published-links.yaml
只登记正式群发文章的永久链接；草稿 tempkey 临时链一律拒绝。

用法（仓库根）：
    python links.py list
    python links.py add --name 标题 --url https://mp.weixin.qq.com/s/xxx \
        [--tags 冬季健康,居家生活] [--date 2026-12-28] [--dir drafts/xxx]
    python links.py suggest drafts/20261227-冬季泡脚讲究/ [--top 3]
    python links.py suggest "冬季泡脚 水温 时长"          # 也可直接给关键词

suggest 只做相关性排序并给出可粘贴的 embed 占位与 YAML 片段，不直接改写
article.yaml（该文件含大量注释，由 Agent 用精确编辑写入更安全）。
"""

from __future__ import annotations

import argparse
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
    candidate = here.parents[4]  # 仓库根
    if (candidate / ".aws-article").is_dir():
        return candidate
    cur = Path.cwd().resolve()
    for p in [cur, *cur.parents]:
        if (p / ".aws-article").is_dir():
            return p
    return candidate


ROOT = _root()
LEDGER = ROOT / ".aws-article" / "published-links.yaml"

HEADER = """# 生活掌家 · 已群发文章永久链接台账（由 links.py 维护）
# 只登记正式群发文章的永久链接；草稿 tempkey 临时链不要登记。
# tags 建议：冬季健康 / 饮食安全 / 消费避坑 / 居家生活 / 民生服务。

articles:
"""


def load() -> dict:
    if not LEDGER.is_file():
        return {"articles": []}
    data = yaml.safe_load(LEDGER.read_text(encoding="utf-8")) or {}
    if not isinstance(data, dict):
        return {"articles": []}
    arts = data.get("articles")
    data["articles"] = arts if isinstance(arts, list) else []
    return data


def save(data: dict) -> None:
    LEDGER.parent.mkdir(parents=True, exist_ok=True)
    body = yaml.safe_dump(
        {"articles": data.get("articles", [])},
        allow_unicode=True,
        sort_keys=False,
        default_flow_style=False,
        width=1000,
    )
    LEDGER.write_text(HEADER + body, encoding="utf-8")


def _norm_url(url: str) -> str:
    return url.strip().replace("http://", "https://")


def cmd_list(_args) -> int:
    arts = load()["articles"]
    if not arts:
        print("台账为空：", LEDGER)
        return 0
    print(f"已群发链接台账（{len(arts)} 条）：")
    for i, a in enumerate(arts, 1):
        tags = "/".join(a.get("tags") or [])
        date = a.get("published_at") or "日期未填"
        print(f"{i}. {a.get('name','')}  [{tags}] {date}")
        print(f"   {a.get('url','')}")
    return 0


def cmd_add(args) -> int:
    url = _norm_url(args.url)
    if "tempkey=" in url or "tempkey%3D" in url:
        print("[ERROR] 这是草稿临时预览链（含 tempkey），不能作为永久推荐链接。", file=sys.stderr)
        print("        请在公众号后台「已发表内容」对正式文章「复制链接」。", file=sys.stderr)
        return 1
    if "mp.weixin.qq.com" not in url:
        print("[WARN] 链接不是 mp.weixin.qq.com 域名，仍按用户输入登记，请确认。")

    data = load()
    for a in data["articles"]:
        if _norm_url(str(a.get("url", ""))) == url:
            print(f"[OK] 该链接已存在：{a.get('name')}")
            return 0

    tags = [t.strip() for t in (args.tags or "").split(",") if t.strip()]
    item = {
        "name": args.name.strip(),
        "url": url,
        "published_at": (args.date or "").strip(),
        "tags": tags,
        "draft_dir": (args.dir or "").strip(),
    }
    data["articles"].append(item)
    save(data)
    print(f"[OK] 已登记：{item['name']}")
    print(f"     {url}")
    return 0


# ── 相关性推荐 ───────────────────────────────────────────────

def _bigrams(s: str) -> set[str]:
    s = re.sub(r"[^\u4e00-\u9fa5A-Za-z0-9]", "", (s or "").lower())
    if len(s) < 2:
        return {s} if s else set()
    return {s[i:i + 2] for i in range(len(s) - 1)}


def _query_from_dir(d: Path) -> tuple[str, list[str], str]:
    """从文章目录取 title/digest/tags 与自身 published_url。"""
    meta = {}
    yf = d / "article.yaml"
    if yf.is_file():
        try:
            meta = yaml.safe_load(yf.read_text(encoding="utf-8")) or {}
        except Exception:  # noqa: BLE001
            meta = {}
    title = str(meta.get("title") or "")
    digest = str(meta.get("digest") or "")
    tags: list[str] = []
    for key in ("tags", "topic_tags", "category_tags"):
        v = meta.get(key)
        if isinstance(v, list):
            tags.extend(str(x) for x in v)
    cat = meta.get("article_category")
    if isinstance(cat, str):
        tags.append(cat)
    pub_url = str(meta.get("published_url") or "").strip()
    return f"{title} {digest}", tags, pub_url


def score(query_text: str, query_tags: list[str], item: dict) -> float:
    name = str(item.get("name") or "")
    tags = [str(t) for t in (item.get("tags") or [])]
    cand_text = name + " " + " ".join(tags)
    qb, cb = _bigrams(query_text), _bigrams(cand_text)
    if not qb or not cb:
        overlap = 0.0
    else:
        overlap = len(qb & cb) / (len(qb) ** 0.5 * len(cb) ** 0.5)
    tag_bonus = 0.15 * len(set(query_tags) & set(tags))
    return overlap + tag_bonus


def cmd_suggest(args) -> int:
    target = args.query
    p = Path(target)
    self_url = ""
    if p.exists() and p.is_dir():
        query_text, query_tags, self_url = _query_from_dir(p)
    else:
        query_text, query_tags = target, []

    arts = load()["articles"]
    if not arts:
        print("台账为空。群发文章后先用 links.py add 登记永久链接。")
        return 0

    ranked = []
    for a in arts:
        url = _norm_url(str(a.get("url", "")))
        if self_url and url == _norm_url(self_url):
            continue  # 不推荐自己
        ranked.append((score(query_text, query_tags, a), a))
    ranked.sort(key=lambda x: x[0], reverse=True)

    top = args.top
    # 分数为 0 的也允许展示（账号文章少时兜底互推），但标注相关性弱
    chosen = ranked[:top]
    print(f"为「{target}」推荐 {len(chosen)} 篇（按相关性排序）：\n")
    for i, (sc, a) in enumerate(chosen, 1):
        rel = "相关" if sc >= 0.12 else "相关性较弱（账号存量有限时作通用互推）"
        print(f"{i}. {a.get('name')}  [{ '/'.join(a.get('tags') or []) }] · {rel}")
        print(f"   {a.get('url')}")

    print("\n── 写入方式 ────────────────────────────────────────")
    print("1) 在 article.md 文末（资料来源/免责之后）追加：")
    print("   ### 延伸阅读\n")
    for _, a in chosen:
        print(f"   {{embed:link:{a.get('name')}}}")
    print("\n2) 在本篇 article.yaml 追加（与全局配置深度合并）：")
    print("   embeds:")
    print("     related_articles:")
    print("       manual:")
    for _, a in chosen:
        print(f"         - name: {a.get('name')}")
        print(f"           url: {a.get('url')}")
    print("\n3) 重新 format.py 排版，再用 publish.py update-draft 覆盖草稿。")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="已群发链接台账与文末推荐")
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("list", help="列出台账")

    p_add = sub.add_parser("add", help="登记一条已群发永久链接")
    p_add.add_argument("--name", required=True)
    p_add.add_argument("--url", required=True)
    p_add.add_argument("--tags", default="", help="逗号分隔")
    p_add.add_argument("--date", default="", help="发布日期 YYYY-MM-DD")
    p_add.add_argument("--dir", default="", help="对应草稿目录")

    p_sug = sub.add_parser("suggest", help="按文章目录或关键词推荐往期链接")
    p_sug.add_argument("query", help="文章目录路径，或直接给关键词文本")
    p_sug.add_argument("--top", type=int, default=3)

    args = ap.parse_args()
    if args.cmd == "list":
        return cmd_list(args)
    if args.cmd == "add":
        return cmd_add(args)
    if args.cmd == "suggest":
        return cmd_suggest(args)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
