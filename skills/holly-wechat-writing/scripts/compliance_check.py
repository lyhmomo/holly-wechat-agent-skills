#!/usr/bin/env python3
"""生活掌家 · 成稿合规与开头检查（可执行 lint）。

用法（仓库根）：
    python .agents/skills/holly-wechat-writing/scripts/compliance_check.py drafts/YYYYMMDD-xxx/
    python .agents/skills/holly-wechat-writing/scripts/compliance_check.py path/to/draft.md
    python .../compliance_check.py <dir> --strict      # warning 也返回非零
    python .../compliance_check.py <dir> --json

检查项（规则见 .aws-article/compliance-rules.yaml）：
    1. 标题/正文高风险词（广告法极限词、疗效与投资承诺、惊悚标题）
    2. 健康类稿件是否带就医/遵医嘱类免责表述
    3. 开头是否铺垫过长、是否为无信息增量的套话
    4. digest 与首段/导语是否高度雷同
    5. 竖版信息卡 HTML 源字号是否低于适老下限

说明：本脚本只给“高置信线索 + 人工复核”，不替代法律/医学审核；
warning 命中后结合权威来源与限定语判断，不应为了躲词而删掉必要的风险提示。
"""

from __future__ import annotations

import argparse
import difflib
import json
import re
import sys
from pathlib import Path

try:
    import yaml
except ImportError:  # pragma: no cover
    print("[ERROR] 需要 PyYAML：pip install pyyaml", file=sys.stderr)
    sys.exit(2)


# ── 路径与配置 ───────────────────────────────────────────────

def _repo_root() -> Path:
    # scripts/ -> holly-wechat-writing/ -> skills/ -> .agents/ -> 仓库根
    here = Path(__file__).resolve()
    candidate = here.parents[4]
    if (candidate / ".aws-article").is_dir():
        return candidate
    # 回退：从当前工作目录向上找
    cur = Path.cwd().resolve()
    for p in [cur, *cur.parents]:
        if (p / ".aws-article").is_dir():
            return p
    return candidate


ROOT = _repo_root()
DEFAULT_RULES = ROOT / ".aws-article" / "compliance-rules.yaml"
DEFAULT_CONFIG = ROOT / ".aws-article" / "config.yaml"

FALLBACK_RULES = {
    "title_error": [],
    "title_warn": [],
    "body_error": [],
    "body_warn": [],
    "medical_triggers": [],
    "disclaimer_keywords": [],
    "opening": {
        "max_first_paragraph_chars": 150,
        "filler_phrases": [],
    },
    "digest_similarity_threshold": 0.72,
    "elder_image": {"min_body_font_px": 34, "hard_min_font_px": 28},
}


def _load_yaml(path: Path) -> dict:
    if not path.is_file():
        return {}
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception as e:  # noqa: BLE001
        print(f"[WARN] 解析 {path.name} 失败：{e}，使用内置默认", file=sys.stderr)
        return {}


def load_rules() -> dict:
    rules = dict(FALLBACK_RULES)
    user = _load_yaml(DEFAULT_RULES)
    for k, v in user.items():
        if isinstance(v, dict) and isinstance(rules.get(k), dict):
            merged = dict(rules[k])
            merged.update(v)
            rules[k] = merged
        else:
            rules[k] = v
    # config.yaml 里已有的禁用词字段合并进来（当前可能为空）
    cfg = _load_yaml(DEFAULT_CONFIG)
    extra_error: list[str] = []
    for key in ("forbidden_words", "custom_sensitive_words"):
        val = cfg.get(key)
        if isinstance(val, list):
            extra_error.extend(str(x) for x in val if str(x).strip())
    title_extra = cfg.get("forbidden_title_phrases")
    if isinstance(title_extra, list):
        extra_error.extend(str(x) for x in title_extra if str(x).strip())
    if extra_error:
        rules.setdefault("body_error", [])
        rules["body_error"] = list(dict.fromkeys(rules["body_error"] + extra_error))
    return rules


# ── 目标定位与文本提取 ───────────────────────────────────────

def resolve_target(target: str) -> tuple[Path, Path | None, Path | None]:
    """返回 (用于读正文的文件, 文章目录或 None, article.yaml 或 None)。"""
    p = Path(target)
    if not p.exists():
        raise FileNotFoundError(target)
    if p.is_file():
        return p, p.parent, p.parent / "article.yaml"
    d = p
    meta = d / "article.yaml"
    for name in ("draft.md", "article.md"):
        f = d / name
        if f.is_file():
            return f, d, meta if meta.is_file() else None
    raise FileNotFoundError(f"目录 {d} 下未找到 draft.md / article.md")


def read_article(meta_path: Path | None) -> dict:
    if not meta_path or not meta_path.is_file():
        return {}
    return _load_yaml(meta_path)


def normalize_text(s: str) -> str:
    return re.sub(r"[\s\W_]+", "", s or "", flags=re.UNICODE)


def first_paragraph(md: str) -> str:
    """取第一个有信息量的文本块（跳过标题/图片/分隔线/表格/embed）。"""
    for raw in md.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith("#"):
            continue
        if line.startswith("![") or line.startswith("{embed"):
            continue
        if re.fullmatch(r"[-*_=\s]{3,}", line):
            continue
        if line.startswith("|"):
            continue
        if line.startswith(">"):
            line = line.lstrip(">").strip()
        line = re.sub(r"^[-*+]\s+", "", line)
        line = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", line)
        line = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", line)
        line = re.sub(r"[*`#]", "", line).strip()
        compact = re.sub(r"\s", "", line)
        if len(compact) >= 20:
            return line
    return ""


def plain_body(md: str) -> str:
    md = re.sub(r"```.*?```", "", md, flags=re.S)
    md = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", md)
    md = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", md)
    md = re.sub(r"\{embed:[^}]*\}", "", md)
    md = re.sub(r"<[^>]+>", "", md)
    return md


# ── 各项检查 ─────────────────────────────────────────────────

def check_words(text: str, words: list[str], level: str, code: str,
                scope: str) -> list[dict]:
    out = []
    for w in words or []:
        w = str(w).strip()
        if w and w in text:
            out.append({
                "level": level,
                "code": code,
                "msg": f"{scope}命中「{w}」，请确认是否为绝对化/疗效/惊悚表述，必要时替换或补权威来源与限定语。",
            })
    return out


def check_disclaimer(body: str, rules: dict) -> list[dict]:
    triggers = rules.get("medical_triggers") or []
    disclaimers = rules.get("disclaimer_keywords") or []
    hit_trigger = next((w for w in triggers if w in body), "")
    if not hit_trigger:
        return []
    if any(w in body for w in disclaimers):
        return []
    return [{
        "level": "warning",
        "code": "medical-disclaimer",
        "msg": f"正文涉及「{hit_trigger}」等健康话题，但未检测到“就医/遵医嘱/咨询医生/不能替代医生”等表述，建议补充适用人群与就医提示。",
    }]


def check_opening(first_para: str, rules: dict) -> list[dict]:
    if not first_para:
        return []
    op = rules.get("opening") or {}
    max_len = int(op.get("max_first_paragraph_chars", 150))
    compact_len = len(re.sub(r"\s", "", first_para))
    out: list[dict] = []
    if compact_len > max_len:
        out.append({
            "level": "warning",
            "code": "opening-too-long",
            "msg": f"开头第一段约 {compact_len} 字（建议 ≤{max_len} 字），铺垫偏长；考虑把结论、数字或人群提醒提到第一句。",
        })
    head = first_para[:60]
    fillers = op.get("filler_phrases") or []
    has_filler = any(f in head for f in fillers)
    has_number = bool(re.search(r"\d", head))
    if has_filler and not has_number:
        out.append({
            "level": "warning",
            "code": "opening-filler",
            "msg": "开头以常见铺垫套话起手且前 60 字缺少具体信息（数字/结论/人群），建议直接给痛点或结论。",
        })
    return out


def check_digest(digest: str, first_para: str, rules: dict) -> list[dict]:
    if not digest or not first_para:
        return []
    threshold = float(rules.get("digest_similarity_threshold", 0.72))
    a = normalize_text(digest)
    b_all = normalize_text(first_para)
    if not a or not b_all:
        return []
    window = b_all[: max(len(a) + 30, 90)]
    ratio = difflib.SequenceMatcher(None, a, window).ratio()
    if ratio >= threshold:
        return [{
            "level": "warning",
            "code": "digest-duplicate",
            "msg": f"摘要与开头相似度约 {ratio:.0%}（阈值 {threshold:.0%}），摘要应提供额外点击理由，避免与首段/导语雷同。",
        }]
    return []


def check_card_fonts(article_dir: Path | None, rules: dict) -> list[dict]:
    if article_dir is None:
        return []
    elder = rules.get("elder_image") or {}
    hard_min = float(elder.get("hard_min_font_px", 28))
    suggested = float(elder.get("min_body_font_px", 34))
    pattern = elder.get("scan_glob", "card*.html")
    small: list[tuple[str, float]] = []
    for html_file in article_dir.glob(f"**/{pattern}"):
        if html_file.name in ("article.html", "preview.html"):
            continue
        try:
            txt = html_file.read_text(encoding="utf-8", errors="ignore")
        except Exception:  # noqa: BLE001
            continue
        for m in re.finditer(r"font-size\s*:\s*(\d+(?:\.\d+)?)\s*px", txt):
            size = float(m.group(1))
            if size < hard_min:
                small.append((html_file.name, size))
    if not small:
        return []
    names = "、".join(sorted({n for n, _ in small}))
    minimum = min(s for _, s in small)
    return [{
        "level": "warning",
        "code": "elder-image-font",
        "msg": f"信息卡 {names} 中存在约 {minimum:.0f}px 字号（低于适老下限 {hard_min:.0f}px）；"
               f"1080px 宽成图建议正文 ≥{suggested:.0f}px、注释 ≥30px，避免中老年读者看不清。",
    }]


# ── 主流程 ───────────────────────────────────────────────────

def lint_one(target: str, rules: dict) -> dict:
    src, article_dir, meta_path = resolve_target(target)
    meta = read_article(meta_path)
    md = src.read_text(encoding="utf-8", errors="ignore")

    title = str(meta.get("title") or "").strip()
    if not title:
        m = re.search(r"^#\s+(.+)$", md, flags=re.M)
        title = m.group(1).strip() if m else ""
    digest = str(meta.get("digest") or "").strip()

    body = plain_body(md)
    first = first_paragraph(md)

    issues: list[dict] = []
    issues += check_words(title, rules.get("title_error"), "error", "title-word", "标题")
    issues += check_words(title, rules.get("title_warn"), "warning", "title-warn", "标题")
    issues += check_words(body, rules.get("body_error"), "error", "body-word", "正文")
    issues += check_words(body, rules.get("body_warn"), "warning", "body-warn", "正文")
    issues += check_disclaimer(body, rules)
    issues += check_opening(first, rules)
    issues += check_digest(digest, first, rules)
    issues += check_card_fonts(article_dir or src.parent, rules)

    return {
        "target": str(src),
        "title": title,
        "digest": digest,
        "first_paragraph": first[:120],
        "issues": issues,
        "errors": [i for i in issues if i["level"] == "error"],
        "warnings": [i for i in issues if i["level"] == "warning"],
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="生活掌家成稿合规/开头/摘要/适老图检查")
    ap.add_argument("targets", nargs="*", help="文章目录或 draft.md/article.md；默认当前目录")
    ap.add_argument("--strict", action="store_true", help="存在 warning 也返回非零退出码")
    ap.add_argument("--json", action="store_true", help="输出 JSON")
    args = ap.parse_args()

    rules = load_rules()
    targets = args.targets or ["."]
    reports = []
    for t in targets:
        try:
            reports.append(lint_one(t, rules))
        except (FileNotFoundError, OSError) as e:
            print(f"[ERROR] {t}: {e}", file=sys.stderr)
            return 2

    if args.json:
        print(json.dumps(reports, ensure_ascii=False, indent=2))
    else:
        total_e = total_w = 0
        for rep in reports:
            print(f"\n=== 合规与开头检查：{rep['target']} ===")
            if rep["title"]:
                print(f"标题：{rep['title']}")
            if not rep["issues"]:
                print("[OK] 未发现高风险词、开头/摘要/免责/字号提示。")
            for i in rep["issues"]:
                mark = "ERROR" if i["level"] == "error" else "WARN "
                print(f"[{mark}] ({i['code']}) {i['msg']}")
            e, w = len(rep["errors"]), len(rep["warnings"])
            total_e += e
            total_w += w
            print(f"小结：{e} 个 error，{w} 个 warning。")
        print(f"\n总计：{total_e} error，{total_w} warning。")
        if total_e:
            print("建议先处理 error 再推送草稿；warning 请结合来源与语境人工确认。")

    has_error = any(r["errors"] for r in reports)
    has_warn = any(r["warnings"] for r in reports)
    if has_error:
        return 1
    if args.strict and has_warn:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
