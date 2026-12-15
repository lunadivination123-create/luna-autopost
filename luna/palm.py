"""手相の図解（手のひらの線画に、説明する線を金色で強調する）。

写真やAI画像は使わず線画で描く（AI画像の開示ルールの対象外にするため）。
座標は 幅100 × 高さ130 の箱で定義し、描くときに拡大する。
見ている人が「自分の右手のひらを見たとき」の向き（親指が右側）。
"""
from __future__ import annotations

from PIL import Image, ImageDraw, ImageFilter, ImageFont

PALM_LINES = {
    "life": "生命線",
    "head": "頭脳線",
    "heart": "感情線",
    "fate": "運命線",
    "marriage": "結婚線",
    "sun": "太陽線",
}

# 手の輪郭（小指側の手首から時計回り）。指の股は点を重ねて、くびれをはっきりさせる
_V = lambda p: [p, p]  # noqa: E731  指の股（重ねた点＝角）
OUTLINE = [
    (23, 129), (21, 112), (18, 92), (17, 72), (17, 58),
    (17, 44), (18, 32), (21, 25.5), (25, 23.5), (28, 26), (29.5, 35), *_V((30.5, 53)),
    (31.5, 28), (32.5, 14), (35.5, 9), (39, 8), (42, 11), (43.5, 22), *_V((44.5, 48)),
    (45.5, 18), (47, 7), (50, 3.5), (54, 3.5), (56.5, 7), (57.5, 20), *_V((58.5, 49)),
    (59.5, 26), (61, 16.5), (64, 12.5), (67.5, 13.5), (69.5, 18), (70.5, 34), (72, 56),
    *_V((76, 65)),
    (81, 60), (86.5, 53), (91, 48.5), (95, 46.5), (97.5, 49.5), (96.5, 55.5), (92, 63.5), (87, 73.5), (83, 86), (80.5, 100),
    (79, 115), (78, 129),
]

LINES = {
    "life": [(73, 67), (66, 73), (62, 84), (62, 97), (65, 108), (68, 116)],
    "head": [(73, 67), (63, 72), (50, 76), (37, 80), (27, 86)],
    "heart": [(17.5, 67), (28, 65), (40, 63), (51, 59), (59, 53)],
    "fate": [(47, 117), (47, 102), (48, 86), (49, 70), (50, 57)],
    "sun": [(37, 100), (37, 86), (38, 72), (38, 58)],
}
MARRIAGE = [[(17, 60), (24.5, 59.4)], [(17.1, 63), (22.5, 62.6)]]

# 図の上で、強調した線のラベルを置く位置（線のそば）
LABEL_AT = {
    "life": (67, 104, "right"),
    "head": (26, 86, "left"),
    "heart": (16, 67, "left"),
    "fate": (45, 112, "left"),
    "marriage": (15, 58, "left"),
    "sun": (35, 94, "left"),
}


def _catmull_rom(points: list[tuple[float, float]], closed: bool, steps: int = 12) -> list[tuple[float, float]]:
    pts = list(points)
    n = len(pts)
    out: list[tuple[float, float]] = []
    rng = range(n) if closed else range(n - 1)
    for i in rng:
        p0 = pts[(i - 1) % n] if closed else pts[max(i - 1, 0)]
        p1 = pts[i]
        p2 = pts[(i + 1) % n] if closed else pts[i + 1]
        p3 = pts[(i + 2) % n] if closed else pts[min(i + 2, n - 1)]
        for s in range(steps):
            t = s / steps
            t2, t3 = t * t, t * t * t
            x = 0.5 * ((2 * p1[0]) + (-p0[0] + p2[0]) * t + (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2 + (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3)
            y = 0.5 * ((2 * p1[1]) + (-p0[1] + p2[1]) * t + (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2 + (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3)
            out.append((x, y))
    if not closed:
        out.append(pts[-1])
    return out


def draw_palm(
    img: Image.Image,
    left: int,
    top: int,
    height: int,
    highlight: str,
    label_font: ImageFont.FreeTypeFont,
    gold: tuple[int, int, int],
    soft: tuple[int, int, int],
) -> None:
    scale = height / 130
    width = int(100 * scale)

    def tr(pts):
        return [(left + x * scale, top + y * scale) for x, y in pts]

    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)

    outline = tr(_catmull_rom(OUTLINE, closed=True, steps=10))
    d.polygon(outline, fill=(255, 255, 255, 16))
    d.line(outline + [outline[0]], fill=(*soft, 170), width=max(2, int(scale * 0.7)), joint="curve")

    # 基本の線（うすく）
    for name, pts in LINES.items():
        if name in ("sun",) and highlight != "sun":
            continue
        d.line(tr(_catmull_rom(pts, closed=False)), fill=(*soft, 95), width=max(2, int(scale * 0.8)), joint="curve")

    # 強調する線（金色＋光）
    glow = Image.new("RGBA", img.size, (0, 0, 0, 0))
    g = ImageDraw.Draw(glow)
    targets = MARRIAGE if highlight == "marriage" else ([LINES[highlight]] if highlight in LINES else [])
    for pts in targets:
        curve = tr(_catmull_rom(pts, closed=False)) if len(pts) > 2 else tr(pts)
        g.line(curve, fill=(*gold, 200), width=int(scale * 3.2), joint="curve")
        d.line(curve, fill=(*gold, 255), width=max(3, int(scale * 1.5)), joint="curve")
    glow = glow.filter(ImageFilter.GaussianBlur(scale * 2.2))

    img.alpha_composite(glow)
    img.alpha_composite(layer)

    if highlight in LABEL_AT:
        lx, ly, side = LABEL_AT[highlight]
        text = PALM_LINES[highlight]
        x, y = left + lx * scale, top + ly * scale
        dd = ImageDraw.Draw(img)
        tw = label_font.getlength(text)
        if side == "left":
            x = x - tw - scale * 2
        else:
            x = x + scale * 2
        dd.text((x, y - label_font.size / 2), text, font=label_font, fill=gold)
    return None


def palm_width(height: int) -> int:
    return int(100 * height / 130)
