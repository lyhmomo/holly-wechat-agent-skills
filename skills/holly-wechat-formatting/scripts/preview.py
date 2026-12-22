#!/usr/bin/env python3
"""
为微信公众号排版后的 article.html 生成 414px 手机端模拟预览页（preview.html）。

用法（仓库根）：
    python skills/holly-wechat-formatting/scripts/preview.py drafts/20261216-文章目录/
    python skills/holly-wechat-formatting/scripts/preview.py drafts/20261216-文章目录/ -o custom-preview.html
"""
from __future__ import annotations

import argparse
import datetime
import html
import sys
from pathlib import Path

try:
    import yaml
except ImportError:
    yaml = None


def _load_meta(article_dir: Path) -> dict:
    meta_file = article_dir / "article.yaml"
    if not meta_file.is_file() or yaml is None:
        return {}
    try:
        data = yaml.safe_load(meta_file.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _find_cover(article_dir: Path, meta: dict) -> str:
    cfg_cover = str(meta.get("cover_image") or "").strip()
    if cfg_cover and (article_dir / cfg_cover).is_file():
        return cfg_cover
    for ext in ("jpg", "jpeg", "png", "webp"):
        cand = f"cover.{ext}"
        if (article_dir / cand).is_file():
            return cand
    return ""


def build_preview(article_dir: Path, out_path: Path | None = None) -> Path:
    html_file = article_dir / "article.html"
    if not html_file.is_file():
        print(f"[ERROR] 未找到排版文件: {html_file}", file=sys.stderr)
        sys.exit(1)

    meta = _load_meta(article_dir)
    title = str(meta.get("title") or article_dir.name).strip()
    author = str(meta.get("author") or "生活掌家").strip()
    digest = str(meta.get("digest") or "").strip()
    preset = meta.get("default_format_preset") or ["生活掌家"]
    scheme = meta.get("default_format_scheme") or ["暖砖红"]
    preset_label = preset[0] if isinstance(preset, list) and preset else str(preset)
    scheme_label = scheme[0] if isinstance(scheme, list) and scheme else str(scheme)
    cover = _find_cover(article_dir, meta)
    today = datetime.date.today().strftime("%Y年%m月%d日")

    body_html = html_file.read_text(encoding="utf-8")
    cover_tag = (
        f'<img class="cover" src="{html.escape(cover)}" alt="封面预览（2.35:1 信息流裁切效果）" />'
        if cover
        else '<div class="row" style="color:#999;">（未检测到封面图 cover.jpg/png）</div>'
    )
    digest_row = (
        f'<div class="row"><strong>摘要：</strong>{html.escape(digest)}</div>'
        if digest
        else ""
    )

    page = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{html.escape(title)} · 手机微信模拟预览</title>
  <style>
    * {{ box-sizing: border-box; }}
    body {{ margin: 0; padding: 24px 16px 60px; background: #f2eeeb; font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "Microsoft YaHei", sans-serif; color: #222; }}
    .meta-card {{ max-width: 414px; margin: 0 auto 18px; background: #fff; border-radius: 14px; padding: 18px 20px; box-shadow: 0 2px 12px rgba(0,0,0,.06); }}
    .meta-card h1 {{ margin: 0 0 12px; font-size: 15.5px; color: #C84B31; }}
    .row {{ font-size: 13.5px; line-height: 1.6; margin-bottom: 8px; color: #374151; }}
    .row strong {{ color: #111827; }}
    .cover {{ width: 100%; border-radius: 10px; margin-top: 8px; display: block; aspect-ratio: 2.35/1; object-fit: cover; border: 1px solid #ece8e4; }}
    .phone-frame {{ max-width: 414px; margin: 0 auto; background: #fff; border-radius: 22px; padding: 18px 10px 30px; box-shadow: 0 8px 28px rgba(0,0,0,.09); }}
    .phone-header {{ padding: 4px 16px 14px; border-bottom: 1px solid #f2efec; margin-bottom: 8px; }}
    .phone-title {{ font-size: 21px; font-weight: 800; line-height: 1.4; color: #1a1a1a; margin: 0 0 8px; }}
    .phone-meta {{ font-size: 13px; color: #8c8c8c; }}
    .phone-meta span {{ color: #576b95; font-weight: 600; margin-right: 10px; }}
  </style>
</head>
<body>
  <div class="meta-card">
    <h1>{html.escape(author)} · 手机微信模拟预览（{html.escape(preset_label)} × {html.escape(scheme_label)}）</h1>
    <div class="row"><strong>标题：</strong>{html.escape(title)}</div>
    <div class="row"><strong>作者：</strong>{html.escape(author)}</div>
    {digest_row}
    {cover_tag}
  </div>
  <div class="phone-frame">
    <div class="phone-header">
      <div class="phone-title">{html.escape(title)}</div>
      <div class="phone-meta"><span>{html.escape(author)}</span>{today}</div>
    </div>
    {body_html}
  </div>
</body>
</html>
"""
    target = out_path or (article_dir / "preview.html")
    target.write_text(page, encoding="utf-8")
    print(f"[OK] 手机端模拟预览已生成: {target}")
    return target


def main() -> None:
    parser = argparse.ArgumentParser(description="生成 414px 手机端微信公众号模拟预览页")
    parser.add_argument("article_dir", help="文章目录路径（内含 article.html 与 article.yaml）")
    parser.add_argument("-o", "--output", help="输出预览 HTML 路径（默认 <article_dir>/preview.html）")
    args = parser.parse_args()
    build_preview(Path(args.article_dir), Path(args.output) if args.output else None)


if __name__ == "__main__":
    main()
