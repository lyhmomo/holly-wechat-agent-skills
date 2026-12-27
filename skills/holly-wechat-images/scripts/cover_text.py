#!/usr/bin/env python3
"""封面本地叠字工具（不依赖外部生图模型，中文不会被 AI 画错）。

在生成/下载的无文字底图上叠加主副标题，默认采用适合公众号信息流的大字号，
兼顾中老年读者。自动按宽度换行，文字带柔和投影保证在复杂底图上可读。

用法（仓库根）：
    python cover_text.py --bg cover-raw.png --out cover.jpg \
        --title "泡脚别贪烫" --subtitle "3类人要当心 · 水温时长指南"

字号默认按图宽比例（2353px 宽时主标题约 170px）；也可用 --title-size 覆盖。
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

BOLD_FONTS = [
    r"C:\Windows\Fonts\msyhbd.ttc",
    r"C:\Windows\Fonts\simhei.ttf",
    "/System/Library/Fonts/PingFang.ttc",
    "/System/Library/Fonts/STHeiti Medium.ttc",
    "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
]
REGULAR_FONTS = [
    r"C:\Windows\Fonts\msyh.ttc",
    "/System/Library/Fonts/PingFang.ttc",
    "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
]


def load_font(size: int, bold: bool) -> ImageFont.FreeTypeFont:
    candidates = BOLD_FONTS if bold else REGULAR_FONTS
    for p in candidates:
        if Path(p).is_file():
            try:
                return ImageFont.truetype(p, size)
            except Exception:  # noqa: BLE001
                continue
    return ImageFont.load_default()


def hex_rgb(s: str) -> tuple[int, int, int]:
    s = s.lstrip("#")
    if len(s) == 3:
        s = "".join(c * 2 for c in s)
    return tuple(int(s[i:i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]


def wrap_lines(text: str, font, max_width: int, draw: ImageDraw.ImageDraw) -> list[str]:
    out: list[str] = []
    for hard in str(text).split("\n"):
        line = ""
        for ch in hard:
            trial = line + ch
            w = draw.textlength(trial, font=font)
            if w <= max_width or not line:
                line = trial
            else:
                out.append(line)
                line = ch
        if line:
            out.append(line)
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description="封面本地叠字（大字号、自动换行）")
    ap.add_argument("--bg", required=True, help="无文字底图")
    ap.add_argument("--out", required=True, help="输出 jpg/png")
    ap.add_argument("--title", required=True, help="主标题，可用 \\n 手动换行")
    ap.add_argument("--subtitle", default="", help="副标题（可选）")
    ap.add_argument("--title-size", type=int, default=0, help="主标题字号，默认按图宽 0.072")
    ap.add_argument("--sub-size", type=int, default=0, help="副标题字号，默认按图宽 0.032")
    ap.add_argument("--align", choices=["left", "center"], default="left")
    ap.add_argument("--v-align", choices=["bottom", "center", "top"], default="bottom")
    ap.add_argument("--title-color", default="#FFFFFF")
    ap.add_argument("--sub-color", default="#F3E9D2")
    ap.add_argument("--accent", default="#C0532F", help="标题左侧强调竖条颜色；留空关闭")
    ap.add_argument("--no-shadow", action="store_true", help="关闭文字投影（浅底深字时更干净）")
    ap.add_argument("--margin-ratio", type=float, default=0.07)
    args = ap.parse_args()

    bg_path = Path(args.bg)
    if not bg_path.is_file():
        print(f"[ERROR] 底图不存在：{bg_path}", file=sys.stderr)
        return 1

    im = Image.open(bg_path).convert("RGBA")
    W, H = im.size
    overlay = Image.new("RGBA", im.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    title_size = args.title_size or max(48, int(W * 0.072))
    sub_size = args.sub_size or max(30, int(W * 0.032))
    f_title = load_font(title_size, bold=True)
    f_sub = load_font(sub_size, bold=False)

    margin = int(W * args.margin_ratio)
    max_text_w = W - margin * 2 - (int(title_size * 0.35) if args.accent else 0)

    title_lines = wrap_lines(args.title, f_title, max_text_w, draw)
    sub_lines = wrap_lines(args.subtitle, f_sub, max_text_w, draw) if args.subtitle else []

    title_lh = int(title_size * 1.22)
    sub_lh = int(sub_size * 1.5)
    gap = int(title_size * 0.35) if sub_lines else 0
    block_h = len(title_lines) * title_lh + gap + len(sub_lines) * sub_lh

    if args.v_align == "bottom":
        y = H - margin - block_h
    elif args.v_align == "top":
        y = margin
    else:
        y = (H - block_h) // 2

    title_rgb = hex_rgb(args.title_color)
    sub_rgb = hex_rgb(args.sub_color)
    shadow = (0, 0, 0, 150)
    shadow_dx = max(2, title_size // 40)
    shadow_dy = shadow_dx + 1

    bar_x0 = margin
    bar_w = max(8, int(title_size * 0.12))
    text_x = margin + (bar_w + int(title_size * 0.35) if args.accent else 0)

    def draw_line(line: str, font, y: int, rgb, lh: int):
        if args.align == "center":
            w = draw.textlength(line, font=font)
            x = (W - w) // 2
        else:
            x = text_x
        # 投影（浅底深字可用 --no-shadow 关闭，避免显脏）
        if not args.no_shadow:
            draw.text((x + shadow_dx, y + shadow_dy), line, font=font, fill=shadow)
        draw.text((x, y), line, font=font, fill=rgb + (255,))
        return y + lh

    # 强调竖条（与标题块同高）
    if args.accent and args.align == "left":
        bar_h = len(title_lines) * title_lh - int(title_size * 0.25)
        draw.rounded_rectangle(
            [bar_x0, y + int(title_size * 0.08), bar_x0 + bar_w, y + bar_h],
            radius=bar_w // 2,
            fill=hex_rgb(args.accent) + (255,),
        )

    for line in title_lines:
        y = draw_line(line, f_title, y, title_rgb, title_lh)
    if sub_lines:
        y += gap - int(title_size * 0.1)
        for line in sub_lines:
            y = draw_line(line, f_sub, y, sub_rgb, sub_lh)

    out = Image.alpha_composite(im, overlay).convert("RGB")
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if out_path.suffix.lower() in (".jpg", ".jpeg"):
        out.save(out_path, quality=95)
    else:
        out.save(out_path)
    print(f"[OK] 封面已生成：{out_path}（{W}x{H}，主标题 {title_size}px）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
