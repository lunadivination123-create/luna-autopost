"""投稿前チェック（NG表現・文字数）。

占い・スピリチュアル系で特に気をつけること:
- 消費者契約法（霊感商法規定）: 不安をあおって購入させる表現
- ココナラ規約: 縁切り・不倫成就・呪い、ココナラ外取引への誘導
- 断定表現、医療・投資の助言
"""
from __future__ import annotations

import re

NG_PATTERNS: list[tuple[str, str]] = [
    (r"必ず|絶対|100\s*[%％]|１００[%％]|確実に|間違いなく", "断定表現（必ず・絶対・100%など）"),
    (r"呪い|呪う|呪術|祟り|たたり|生霊", "呪い・祟り系（不安をあおる／ココナラ禁止）"),
    (r"縁切り|不倫|略奪|別れさせ|奪い返", "ココナラで禁止されているテーマ（縁切り・不倫・略奪など）"),
    (r"既婚|(新しい|今の)(彼女|彼氏|恋人|奥さん|旦那)がいる", "相手にパートナーがいる復縁（略奪につながる）"),
    (r"復縁(確定|保証)|成就率|復縁できる確率", "復縁の結果を約束する表現"),
    (r"操る|思い通りに(させ|動か|なる)|洗脳|依存させ", "相手を操作する表現"),
    (r"待ち伏せ|毎日(連絡|LINE)を?(し|送)|鬼(LINE|電話)|追いLINE|SNSを(見張|チェックし続)", "相手を追い詰める行動をすすめる表現"),
    (r"寿命|早死|短命|大病", "健康・寿命に関する表現（手相）"),
    (r"除霊|お祓い|霊視|霊が(見え|憑)|守護霊が言", "霊感の表現（霊視と誤認させる）"),
    (r"不幸にな|不幸が(訪|起)|災いが|地獄|悪いことが起き|運気が(下が|落ち)り続け", "不安をあおる表現"),
    (r"今すぐ(鑑定|購入|申し?込)|急いで(鑑定|申し?込)|手遅れ|残りわずか|先着", "購入をあおる表現"),
    (r"病気が?治|治療|完治|薬を(やめ|飲)", "医療に関する表現"),
    (r"儲か|投資|宝くじ|株価|仮想通貨", "金銭・投資に関する表現"),
    (r"公式LINE|LINEで|ＬＩＮＥ|メールで(連絡|相談|鑑定)|DMで鑑定|直接(取引|やりとり)", "ココナラ外取引への誘導"),
]

URL_RE = re.compile(r"https?://|www\.")


def x_weighted_length(text: str) -> int:
    """X(Twitter)の文字数カウント（日本語は1文字=2）。"""
    total = 0
    for ch in text:
        cp = ord(ch)
        if cp <= 4351 or 8192 <= cp <= 8205 or 8208 <= cp <= 8223 or 8242 <= cp <= 8247:
            total += 1
        else:
            total += 2
    return total


def find_ng(text: str) -> list[str]:
    issues = []
    for pattern, reason in NG_PATTERNS:
        m = re.search(pattern, text)
        if m:
            issues.append(f"{reason}：「{m.group(0)}」")
    return issues


READING_AD_RE = re.compile(r"個別鑑定|ココナラ|有料鑑定|鑑定の?(受付|受け付け|ご依頼|依頼|お申し込み|申し込み|メニュー)")


def check_post(content: dict, platform_cfg: dict, offer_readings: bool | None = None) -> list[str]:
    """生成された投稿パッケージをチェックし、問題点のリストを返す（空ならOK）。"""
    issues: list[str] = []
    if offer_readings is None:
        from .settings import brand
        offer_readings = bool(brand()["brand"].get("offer_readings", False))

    def ng(where: str, text: str) -> None:
        for item in find_ng(text):
            issues.append(f"[{where}] {item}")
        if not offer_readings:
            m = READING_AD_RE.search(text)
            if m:
                issues.append(f"[{where}] 鑑定の案内（今は受け付けていない設定です）：「{m.group(0)}」")

    slides = content.get("slides", [])
    ig = platform_cfg.get("instagram", {})
    smin, smax = ig.get("slides_min", 5), ig.get("slides_max", 8)
    if not (smin <= len(slides) <= smax):
        issues.append(f"[スライド] 枚数が{len(slides)}枚です（{smin}〜{smax}枚にしてください）")
    for i, s in enumerate(slides, 1):
        if len(s["heading"]) > 22:
            issues.append(f"[スライド{i}] 見出しが長すぎます（{len(s['heading'])}字／22字以内）")
        has_palm = s.get("palm_line", "none") not in ("none", "", None)
        limit = 80 if has_palm else 140
        if len(s["body"]) > limit:
            note = "（手相の図解つきスライド）" if has_palm else ""
            issues.append(f"[スライド{i}] 本文が長すぎます{note}（{len(s['body'])}字／{limit}字以内）")
        ng(f"スライド{i}", s["heading"] + "\n" + s["body"])

    cap = content.get("instagram_caption", "")
    if len(cap) > 2000:
        issues.append(f"[Instagramキャプション] 長すぎます（{len(cap)}字）")
    ng("Instagramキャプション", cap)
    tags = content.get("instagram_hashtags", [])
    if len(tags) > ig.get("hashtags_max", 5):
        issues.append(f"[Instagramハッシュタグ] {len(tags)}個あります（{ig.get('hashtags_max', 5)}個以内）")

    th = platform_cfg.get("threads", {})
    posts = content.get("threads_posts", [])
    if len(posts) < th.get("posts_per_day", 3):
        issues.append(f"[Threads] 投稿が{len(posts)}本しかありません（{th.get('posts_per_day', 3)}本必要）")
    for i, p in enumerate(posts, 1):
        if len(p) > th.get("max_chars", 500):
            issues.append(f"[Threads{i}] {len(p)}字あります（500字以内）")
        ng(f"Threads{i}", p)

    xc = platform_cfg.get("x", {})
    xposts = content.get("x_posts", [])
    if len(xposts) < xc.get("posts_per_day", 2):
        issues.append(f"[X] 投稿が{len(xposts)}本しかありません（{xc.get('posts_per_day', 2)}本必要）")
    for i, p in enumerate(xposts, 1):
        w = x_weighted_length(p)
        if w > xc.get("max_weighted_chars", 280):
            issues.append(f"[X{i}] 長すぎます（日本語換算{w // 2}字／140字以内）")
        if URL_RE.search(p):
            issues.append(f"[X{i}] URLが入っています（XはURL入り投稿の料金が約13倍なので入れない）")
        ng(f"X{i}", p)

    ng("TikTokキャプション", content.get("tiktok_caption", ""))
    return issues
