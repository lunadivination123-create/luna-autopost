"""カルーセル画像（1080x1350 JPEG）とリール用フレーム（1080x1920）を描く。

デザイン: 夜空のインディゴ〜紫のグラデーション＋金の三日月と星。
写真やAI画像は使わず、文字デザインだけで統一（AI画像の開示ルールの対象外にするため）。
"""
from __future__ import annotations

import hashlib
import random
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from fontTools.ttLib import TTCollection, TTFont
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from . import palm
from .settings import ROOT, brand, env

W = 1080
FEED_H = 1350   # Instagramフィード 4:5
REEL_H = 1920   # リール / TikTok 9:16
REEL_OFFSET = 230  # リールではフィード用レイアウトをこの分だけ下げる（上下のUIに隠れないように）

BG_TOP = (22, 19, 54)
BG_BOTTOM = (62, 44, 96)
GOLD = (233, 200, 128)
CREAM = (248, 242, 232)
LAVENDER = (204, 190, 242)
MUTED = (168, 158, 204)

MARGIN = 96
NO_LINE_START = set("、。，．,.・：；？！!?ー－）)」』】〉》〕’”ぁぃぅぇぉっゃゅょゎァィゥェォッャュョヮヵヶ々…‥〜")

FONT_CANDIDATES = {
    "serif": [
        (env("FONT_SERIF"), None),
        (str(ROOT / "fonts" / "serif.ttf"), None),
        ("/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc", None),
        ("C:/Windows/Fonts/NotoSerifJP-VF.ttf", b"Bold"),
        ("C:/Windows/Fonts/YuGothB.ttc", None),
        ("/System/Library/Fonts/ヒラギノ明朝 ProN.ttc", None),
    ],
    "sans": [
        (env("FONT_SANS"), None),
        (str(ROOT / "fonts" / "sans.ttf"), None),
        ("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", None),
        ("C:/Windows/Fonts/NotoSansJP-VF.ttf", b"Regular"),
        ("C:/Windows/Fonts/YuGothM.ttc", None),
        ("C:/Windows/Fonts/meiryo.ttc", None),
        ("/System/Library/Fonts/ヒラギノ角ゴシック W4.ttc", None),
    ],
}


@lru_cache(maxsize=None)
def _font_spec(kind: str) -> tuple[str, bytes | None]:
    for path, variation in FONT_CANDIDATES[kind]:
        if path and Path(path).exists():
            return path, variation
    raise RuntimeError(f"日本語フォントが見つかりません（{kind}）。fonts/{kind}.ttf を置くか FONT_{kind.upper()} を設定してください")


@lru_cache(maxsize=None)
def _cmap(path: str) -> frozenset[int]:
    if path.lower().endswith(".ttc"):
        font = TTCollection(path).fonts[0]
    else:
        font = TTFont(path)
    return frozenset(font.getBestCmap().keys())


@lru_cache(maxsize=None)
def _font(kind: str, size: int) -> ImageFont.FreeTypeFont:
    path, variation = _font_spec(kind)
    font = ImageFont.truetype(path, size, index=0)
    if variation:
        font.set_variation_by_name(variation)
    return font


def clean(text: str, kind: str) -> str:
    """フォントに無い文字（絵文字など）を取り除く。"""
    cmap = _cmap(_font_spec(kind)[0])
    out = []
    for ch in text:
        if ch == "\n" or ord(ch) in cmap:
            out.append(ch)
    return "".join(out).strip()


def wrap(text: str, font: ImageFont.FreeTypeFont, max_w: int) -> list[str]:
    """日本語の折り返し（行頭禁則つき）。"""
    lines: list[str] = []
    for para in text.split("\n"):
        if not para:
            lines.append("")
            continue
        line = ""
        i = 0
        while i < len(para):
            ch = para[i]
            if font.getlength(line + ch) <= max_w or not line:
                line += ch
                i += 1
                continue
            # 行頭禁則: 次の文字が句読点などなら今の行にぶら下げる
            if ch in NO_LINE_START:
                line += ch
                i += 1
            lines.append(line)
            line = ""
        if line:
            lines.append(line)
    return lines


@dataclass
class Fitted:
    font: ImageFont.FreeTypeFont
    lines: list[str]
    line_h: int

    @property
    def height(self) -> int:
        return self.line_h * len(self.lines)


def _has_orphan(text: str, font: ImageFont.FreeTypeFont, max_w: int) -> bool:
    """段落の最後の行が2文字以下（「る」だけの行など）になっていないか。"""
    for p in text.split("\n"):
        lines = wrap(p, font, max_w) if p else []
        if len(lines) > 1 and len(lines[-1]) <= 2:
            return True
    return False


def fit(text: str, kind: str, sizes: range, max_w: int, max_h: int, spacing: float) -> Fitted:
    """入る中で一番大きい文字サイズを選ぶ。1〜2文字だけの行ができるサイズは、なるべく避ける。"""
    fallback: Fitted | None = None
    for size in sizes:
        font = _font(kind, size)
        lines = wrap(text, font, max_w)
        line_h = int(size * spacing)
        if line_h * len(lines) <= max_h:
            fitted = Fitted(font, lines, line_h)
            if not _has_orphan(text, font, max_w):
                return fitted
            fallback = fallback or fitted
    if fallback:
        return fallback
    font = _font(kind, sizes[-1])
    return Fitted(font, wrap(text, font, max_w), int(sizes[-1] * spacing))


def _draw_lines(draw: ImageDraw.ImageDraw, fitted: Fitted, x: int, y: int, fill, align: str = "left", width: int = W) -> int:
    for line in fitted.lines:
        if align == "center":
            lx = (width - fitted.font.getlength(line)) / 2
        else:
            lx = x
        draw.text((lx, y), line, font=fitted.font, fill=fill)
        y += fitted.line_h
    return y


def _background(h: int, seed: str) -> Image.Image:
    img = Image.new("RGB", (W, h))
    px = ImageDraw.Draw(img)
    for yy in range(h):
        t = yy / (h - 1)
        color = tuple(int(BG_TOP[c] + (BG_BOTTOM[c] - BG_TOP[c]) * t) for c in range(3))
        px.line([(0, yy), (W, yy)], fill=color)

    # ぼんやりした光
    glow = Image.new("RGBA", (W, h), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse([W * 0.15, h * 0.05, W * 1.1, h * 0.6], fill=(150, 120, 220, 38))
    glow = glow.filter(ImageFilter.GaussianBlur(120))
    img = Image.alpha_composite(img.convert("RGBA"), glow)

    # 星（日付とページで固定の乱数 → 何度作り直しても同じ画像）
    rnd = random.Random(int(hashlib.md5(seed.encode()).hexdigest()[:8], 16))
    stars = Image.new("RGBA", (W, h), (0, 0, 0, 0))
    sd = ImageDraw.Draw(stars)
    for _ in range(int(110 * h / FEED_H)):
        x, y = rnd.uniform(0, W), rnd.uniform(0, h)
        r = rnd.choice([1, 1, 1, 1.5, 2])
        a = rnd.randint(60, 200)
        sd.ellipse([x - r, y - r, x + r, y + r], fill=(255, 250, 235, a))
    for _ in range(4):  # キラッとした星（文字にかからないよう左右の余白に置く）
        x = rnd.choice([rnd.uniform(24, MARGIN - 30), rnd.uniform(W - MARGIN + 30, W - 24)])
        y = rnd.uniform(40, h - 40)
        s = rnd.uniform(6, 11)
        sd.polygon([(x, y - s), (x + s * 0.22, y), (x, y + s), (x - s * 0.22, y)], fill=(*GOLD, 200))
        sd.polygon([(x - s, y), (x, y + s * 0.22), (x + s, y), (x, y - s * 0.22)], fill=(*GOLD, 200))
    return Image.alpha_composite(img, stars)


def _crescent(img: Image.Image, cx: int, cy: int, r: int) -> None:
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(*GOLD, 255))
    d.ellipse([cx - r + r * 0.45, cy - r - r * 0.15, cx + r + r * 0.45, cy + r - r * 0.15], fill=(0, 0, 0, 0))
    glow = layer.filter(ImageFilter.GaussianBlur(18))
    img.alpha_composite(glow)
    img.alpha_composite(layer)


def render_slide(slide: dict, index: int, total: int, seed: str, reel: bool = False) -> Image.Image:
    h = REEL_H if reel else FEED_H
    oy = REEL_OFFSET if reel else 0
    img = _background(h, f"{seed}-{index}-{'r' if reel else 'f'}")
    d = ImageDraw.Draw(img)
    b = brand()["brand"]
    handle = b["handles"]["instagram"]
    heading = clean(slide["heading"], "serif")
    body = clean(slide["body"], "sans")
    is_cover = index == 0
    is_last = index == total - 1

    if is_cover:
        label = _font("serif", 30)
        text = f"Luna  {b.get('tagline', '復縁の星読み')}"
        tw = label.getlength(text)
        d.text(((W - tw) / 2, oy + 110), text, font=label, fill=LAVENDER)
        d.line([(W / 2 - tw / 2 - 90, oy + 130), (W / 2 - tw / 2 - 24, oy + 130)], fill=GOLD, width=2)
        d.line([(W / 2 + tw / 2 + 24, oy + 130), (W / 2 + tw / 2 + 90, oy + 130)], fill=GOLD, width=2)
        _crescent(img, W // 2, oy + 340, 78)
        title = fit(heading, "serif", range(96, 54, -4), W - MARGIN * 2, 460, 1.38)
        sub = fit(body, "sans", range(42, 28, -2), W - MARGIN * 2, 200, 1.6) if body else None
        block_h = title.height + ((sub.height + 56) if sub else 0)
        top, bottom = oy + 480, oy + FEED_H - 200  # 月の下〜フッターの上の範囲で上下中央に置く
        y = top + max(0, (bottom - top - block_h) // 2)
        y = _draw_lines(d, title, 0, y, CREAM, align="center")
        if sub:
            d.line([(W / 2 - 40, y + 26), (W / 2 + 40, y + 26)], fill=GOLD, width=2)
            _draw_lines(d, sub, 0, y + 56, LAVENDER, align="center")
        hint = _font("sans", 28)
        hint_text = "スワイプして読む  ›"
        d.text((W - MARGIN - hint.getlength(hint_text), oy + FEED_H - 120), hint_text, font=hint, fill=GOLD)
        d.text((MARGIN, oy + FEED_H - 120), handle, font=_font("sans", 28), fill=MUTED)
    else:
        num = _font("serif", 40)
        d.text((MARGIN, oy + 88), f"{index + 1:02d}", font=num, fill=GOLD)
        d.text((MARGIN + num.getlength(f"{index + 1:02d}") + 12, oy + 100), f"/ {total:02d}", font=_font("sans", 26), fill=MUTED)
        small = _font("serif", 28)
        d.text((W - MARGIN - small.getlength("Luna"), oy + 98), "Luna", font=small, fill=LAVENDER)

        text_w = W - MARGIN * 2 - (80 if reel else 0)  # リールは右側のボタン列を避ける
        head = fit(heading, "serif", range(64, 42, -2), text_w, 250, 1.35)
        y = _draw_lines(d, head, MARGIN, oy + 200, GOLD)
        d.line([(MARGIN, y + 26), (MARGIN + 110, y + 26)], fill=GOLD, width=3)
        y += 76

        bottom_reserved = 330 if is_last else 150
        bottom = oy + FEED_H - bottom_reserved
        palm_line = slide.get("palm_line") or "none"
        if palm_line in palm.PALM_LINES:
            # 手相の図解: 本文を上に短く、下に手のひらの図
            text = fit(body, "sans", range(46, 30, -2), text_w, 300, 1.7)
            y = _draw_lines(d, text, MARGIN, y, CREAM) + 30
            ph = min(bottom - y, 640)
            if ph >= 280:
                px = (W - palm.palm_width(ph)) // 2 + 40
                palm.draw_palm(img, px, y + (bottom - y - ph) // 2, ph, palm_line, _font("serif", 36), GOLD, LAVENDER)
        else:
            text = fit(body, "sans", range(54, 30, -2), text_w, bottom - y, 1.75)
            _draw_lines(d, text, MARGIN, y, CREAM)

        if is_last:
            box_top = oy + FEED_H - 300
            d.rounded_rectangle([MARGIN, box_top, W - MARGIN, box_top + 150], radius=28, outline=GOLD, width=3)
            cta = _font("sans", 32)
            if brand()["brand"].get("offer_readings", False):
                lines = ["もっと深く知りたい方は", "プロフィールのリンクから個別鑑定へ"]
            else:
                lines = ["恋と心のメッセージを毎日お届け", "フォローして、また見に来てね"]
            ly = box_top + 30
            for line in lines:
                d.text(((W - cta.getlength(line)) / 2, ly), line, font=cta, fill=CREAM)
                ly += 48
        d.text((MARGIN, oy + FEED_H - 110), handle, font=_font("sans", 28), fill=MUTED)

    return img.convert("RGB")


def render_post(post: dict, out_dir: Path) -> dict:
    """post.json からフィード画像とリール用フレームを書き出す。"""
    slides = post["content"]["slides"]
    seed = post["date"]
    feed_dir = out_dir / "slides"
    reel_dir = out_dir / "reel_frames"
    feed_dir.mkdir(parents=True, exist_ok=True)
    reel_dir.mkdir(parents=True, exist_ok=True)
    feed, frames = [], []
    for i, slide in enumerate(slides):
        img = render_slide(slide, i, len(slides), seed)
        p = feed_dir / f"{i + 1:02d}.jpg"
        img.save(p, "JPEG", quality=92, optimize=True, progressive=False)
        feed.append(p)
        frame = render_slide(slide, i, len(slides), seed, reel=True)
        fp = reel_dir / f"{i + 1:02d}.jpg"
        frame.save(fp, "JPEG", quality=92)
        frames.append(fp)
    return {"feed": feed, "frames": frames}
