#!/usr/bin/env python3
"""把竖版信息卡 HTML 渲染成高清 PNG（Chrome/Edge 无头截图）。

为什么需要它：信息卡用 HTML+CSS 排版比 AI 生图更可控、中文零错字；
本脚本负责截图，并自动裁掉内容不足时底部多出的纯色留白。

适老约定（1080px 设计宽，2 倍图输出）：
    卡片主标题建议 60–72px，条目正文 ≥38px，注释/页脚 ≥30px，
    文字与背景高对比，避免浅灰小字。详见 templates/elder-card-template.html。

用法：
    python render_card.py --html card.html --out imgs/02-card.png
    python render_card.py --html card.html --out card.png --height 1700 --scale 2
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image

CHROME_CANDIDATES = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    "/usr/bin/google-chrome",
    "/usr/bin/chromium-browser",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
]


def find_browser(explicit: str = "") -> str:
    if explicit:
        p = Path(explicit)
        if p.is_file():
            return str(p)
        found = shutil.which(explicit)
        if found:
            return found
    for p in CHROME_CANDIDATES:
        if Path(p).is_file():
            return p
    for name in ("chrome", "msedge", "google-chrome", "chromium"):
        found = shutil.which(name)
        if found:
            return found
    return ""


def trim_bottom_blank(png_path: Path, pad: int = 48, tol: int = 14) -> None:
    """若底部是连续纯色背景，裁到最后一行非背景内容 + pad，避免固定高度留白。"""
    im = Image.open(png_path).convert("RGB")
    w, h = im.size
    px = im.load()
    bg = px[6, h - 6]

    def close(c, ref) -> bool:
        return all(abs(a - b) <= tol for a, b in zip(c, ref))

    y = h - 1
    while y > 0:
        mid = px[w // 2, y]
        left = px[6, y]
        right = px[w - 6, y]
        if close(mid, bg) and close(left, bg) and close(right, bg):
            y -= 1
        else:
            break

    bottom = min(h, y + 1 + pad)
    # 只有确实存在明显底部留白（>40px）且不会裁掉超过一半画面时才裁
    if h - bottom > 40 and bottom > h * 0.5:
        im.crop((0, 0, w, bottom)).save(png_path)
        print(f"[OK] 已裁掉底部留白：{h} → {bottom}px")


def main() -> int:
    ap = argparse.ArgumentParser(description="信息卡 HTML → PNG（适老字号）")
    ap.add_argument("--html", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--width", type=int, default=1080, help="CSS 逻辑宽度，默认 1080")
    ap.add_argument("--height", type=int, default=1800, help="初始视口高度，内容超长请调大")
    ap.add_argument("--scale", type=int, default=2, help="设备像素比，默认 2（输出 2160 宽）")
    ap.add_argument("--browser", default="", help="显式指定 Chrome/Edge 可执行文件")
    ap.add_argument("--no-trim", action="store_true", help="关闭底部留白自动裁剪")
    args = ap.parse_args()

    html_path = Path(args.html).resolve()
    if not html_path.is_file():
        print(f"[ERROR] HTML 不存在：{html_path}", file=sys.stderr)
        return 1

    browser = find_browser(args.browser)
    if not browser:
        print("[ERROR] 未找到 Chrome/Edge，可用 --browser 指定路径。", file=sys.stderr)
        return 2

    out_path = Path(args.out).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="card-chrome-") as udd:
        cmd = [
            browser,
            "--headless=new",
            "--disable-gpu",
            "--hide-scrollbars",
            "--force-device-scale-factor=%d" % args.scale,
            f"--window-size={args.width},{args.height}",
            f"--user-data-dir={udd}",
            f"--screenshot={out_path}",
            html_path.as_uri(),
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
        if not out_path.is_file():
            # 旧版 headless 参数兜底
            cmd[1] = "--headless"
            subprocess.run(cmd, capture_output=True, text=True, timeout=180)
        if not out_path.is_file():
            print("[ERROR] 截图失败。浏览器输出：", file=sys.stderr)
            print((proc.stderr or "")[-1500:], file=sys.stderr)
            return 1

    if not args.no_trim:
        try:
            trim_bottom_blank(out_path)
        except Exception as e:  # noqa: BLE001
            print(f"[WARN] 自动裁边跳过：{e}")

    with Image.open(out_path) as im:
        print(f"[OK] 信息卡已生成：{out_path}（{im.size[0]}x{im.size[1]}）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
