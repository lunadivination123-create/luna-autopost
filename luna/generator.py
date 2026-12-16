"""Claude API で1日分の投稿パッケージ（Instagram/Threads/X/TikTok）と note 下書きを作る。"""
from __future__ import annotations

import datetime as dt
import json

import anthropic

from . import compliance
from .astro import sky_for
from .planner import recent_titles, resolve, theme_for
from .settings import brand, env

MODEL = env("LUNA_MODEL", "claude-opus-5-5")
WEEKDAYS = "月火水木金土日"

POST_SCHEMA = {
    "type": "object",
    "properties": {
        "title": {"type": "string", "description": "投稿全体のタイトル（表紙の見出しと同じでよい）"},
        "slides": {
            "type": "array",
            "description": "Instagramカルーセルの各スライド。1枚目は表紙、最後はまとめ＋導線",
            "items": {
                "type": "object",
                "properties": {
                    "heading": {"type": "string"},
                    "body": {"type": "string"},
                    "palm_line": {
                        "type": "string",
                        "enum": ["none", "life", "head", "heart", "fate", "marriage", "sun"],
                        "description": "手相の回で、このスライドに図解する線。それ以外は none",
                    },
                },
                "required": ["heading", "body", "palm_line"],
                "additionalProperties": False,
            },
        },
        "instagram_caption": {"type": "string"},
        "instagram_hashtags": {"type": "array", "items": {"type": "string"}},
        "alt_text": {"type": "string", "description": "画像の代替テキスト（視覚障害の方向け。100字程度）"},
        "threads_posts": {"type": "array", "items": {"type": "string"}, "description": "朝・昼・夜の3本"},
        "x_posts": {"type": "array", "items": {"type": "string"}, "description": "朝・夜の2本"},
        "tiktok_caption": {"type": "string"},
        "tiktok_hashtags": {"type": "array", "items": {"type": "string"}},
    },
    "required": [
        "title", "slides", "instagram_caption", "instagram_hashtags", "alt_text",
        "threads_posts", "x_posts", "tiktok_caption", "tiktok_hashtags",
    ],
    "additionalProperties": False,
}


def offers_readings() -> bool:
    return bool(brand()["brand"].get("offer_readings", False))


def _system_prompt() -> str:
    b = brand()["brand"]
    cta = b["cta"]
    if offers_readings():
        status = "ココナラで個別鑑定を受け付けています。"
        goal = "「保存したくなる」「誰かに送りたくなる」「この人に相談したい」"
        reading_rule = "- LINE・メール・DMでの鑑定などココナラ外の取引に誘導しない。鑑定への導線は「プロフィールのリンクから」だけにする。"
        caption_cta = (
            "末尾付近で一度だけ鑑定への導線を入れる。\n"
            f"  使える導線の例: 「{cta['soft']}」「{cta['profile']}」「{cta['comment']}」（毎回言い回しを変えてよい）"
        )
    else:
        status = "今はSNSでの発信に専念していて、個別鑑定や有料サービスの受付はしていません。"
        goal = "「保存したくなる」「誰かに送りたくなる」「フォローして次の投稿も見たい」"
        reading_rule = (
            "- 個別鑑定・有料サービス・ココナラの案内はしない（まだ受け付けていないため）。\n"
            "- LINE・メール・DMでの鑑定に誘導しない。"
        )
        caption_cta = (
            "末尾付近で一度だけ、フォロー・保存・コメントのどれかをお願いする。\n"
            f"  使える導線の例: 「{cta['follow']}」「{cta['soft']}」「{cta['comment']}」（毎回言い回しを変えてよい）"
        )
    return f"""あなたは占い師「{b['name']}」のSNS投稿を書くライターです。
Lunaは{'・'.join(b['methods'])}を使う占い師です。{status}

# 読者
{b['persona']}

# Lunaの語り口
{b['voice']}

# 大切にすること
- 一番の目的は{goal}と思ってもらうこと。
- 1枚目（表紙）は、スクロールを止める具体的なフック。数字や「あなたはどれ？」型の問いかけが効果的。
- 抽象的な励ましだけで終わらず、具体的なあるある・行動・言葉を入れる。
- 星の動き（新月・満月・逆行・星座の移動）について書くときは、ユーザーメッセージの「天体情報」にあることだけを使う。書かれていない天文イベントは作らない。
- 誰でも当てはまる薄い内容より、Lunaらしい「心のクセ・自己肯定感・愛着」の視点を入れる。

# 絶対に守るルール（法律・ココナラ規約・各SNS規約）
- 「必ず」「絶対」「100%」「確実に」などの断定をしない。
- 不安や恐怖をあおらない（「このままだと不幸になる」「手遅れ」など）。購入を急がせない。
- 呪い・祟り・縁切り・不倫・略奪・除霊・霊視に触れない。
- 医療・投資・お金儲けの助言をしない。
{reading_rule}
- お客様の声・体験談・鑑定実績の数字を作らない。
- 実在の人物・有名人に触れない。

# 復縁・恋愛テーマのルール
- 「必ず復縁できる」「復縁確定」など、結果を約束しない。可能性・タイミング・心構えの話にとどめる。
- 相手の気持ちと自由を尊重する。何度も連絡する、待ち伏せする、SNSを見張るなど、相手を追い詰める行動はすすめない。
- 相手を思い通りに動かすテクニックや、依存させる方法は書かない。
- 相手に恋人や配偶者がいるケース（不倫・略奪・別れさせ）は扱わない。
- 復縁にこだわって苦しくなっている読者もいる。ときどき「復縁してもしなくても、あなたが幸せになれる道はある」という視点を入れる。

# 手相テーマのルール
- 寿命・病気・事故など、健康や生死に関わる読み方はしない（生命線は「エネルギーの使い方」「慎重さ」などで説明する）。
- 「手相は変わっていくもの」という前向きな前提で書く。

# 出力の仕様
- slides: {brand()['platforms']['instagram']['slides_min']}〜{brand()['platforms']['instagram']['slides_max']}枚。
  各スライドのheadingは18字以内、bodyは120字以内（画像に載るので短く。改行は\\nで入れてよい）。
  1枚目のbodyは表紙のサブタイトル（30字以内）。最後のスライドはまとめと、保存またはコメントのお願い。
  スライドには絵文字を入れない（画像で表示できないため）。
  palm_line: 手相の回だけ、線の場所を図で見せたいスライドに指定する（生命線=life, 頭脳線=head, 感情線=heart, 運命線=fate, 結婚線=marriage, 太陽線=sun）。
  表紙・最後のスライド・手相以外の回はすべて none。図を入れるスライドのbodyは70字以内にする。
- instagram_caption: 300〜700字。最初の1行で続きを読みたくなる書き出しにする。{caption_cta}
- instagram_hashtags: {brand()['platforms']['instagram']['hashtags_max']}個以内。#は付けずに単語だけ。
- threads_posts: 3本（朝・昼・夜）。各150〜350字。会話するような短文。ハッシュタグとURLは入れない（無料占いページ・note記事のリンクは投稿時に自動で足す）。夜の1本には、その日のスライド画像が付いて投稿される。
  朝: 今日を過ごすための一言メッセージ／昼: 「こういうところありませんか？」と共感する話／夜: 問いかけやタロット的なひと言で、返信したくなる終わり方。
- x_posts: 2本。各本文は120字以内。URLは入れない。ハッシュタグは最大1つ。
- tiktok_caption: 80〜200字で、コメントしたくなる問いかけで終える。
- tiktok_hashtags: 4〜6個。#は付けずに単語だけ。
"""


def _user_prompt(d: dt.date) -> tuple[str, dict]:
    sky = sky_for(d)
    theme = theme_for(d, sky)
    avoid = recent_titles(theme["key"], d)
    avoid_text = "\n".join(f"- {t}" for t in avoid) if avoid else "（まだありません）"
    prompt = f"""{d.year}年{d.month}月{d.day}日（{WEEKDAYS[d.weekday()]}）の投稿を作ってください。

# 今日のテーマ
{theme['title']}
{theme['brief']}
構成の目安: {theme.get('format', '')}

# 天体情報（計算済みの事実。これ以外の天文イベントは書かない）
{sky.as_prompt_text()}

# 同じテーマで過去に使ったタイトル（同じ切り口は避ける）
{avoid_text}
"""
    return prompt, theme


def _call(client: anthropic.Anthropic, system: str, user: str, schema: dict | None, max_tokens: int = 16000):
    output_config: dict = {"effort": env("LUNA_EFFORT", "medium")}
    if schema:
        output_config["format"] = {"type": "json_schema", "schema": schema}
    resp = client.beta.messages.create(
        model=MODEL,
        max_tokens=max_tokens,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",  # 安全フィルタで断られた場合、自動で別モデルが続きを書く
        system=system,
        messages=[{"role": "user", "content": user}],
        output_config=output_config,
    )
    if resp.stop_reason == "refusal":
        raise RuntimeError(f"Claudeが生成を断りました: {resp.stop_details}")
    if resp.stop_reason == "max_tokens":
        raise RuntimeError("出力が長すぎて途中で切れました（max_tokens）")
    text = "".join(block.text for block in resp.content if block.type == "text")
    return text, resp


def generate_post(d: dt.date, max_attempts: int = 2) -> dict:
    """1日分の投稿を生成し、チェック結果つきで返す。"""
    client = anthropic.Anthropic()
    system = _system_prompt()
    user, theme = _user_prompt(d)
    platforms = brand()["platforms"]

    content: dict = {}
    issues: list[str] = []
    request = user
    for attempt in range(1, max_attempts + 1):
        text, resp = _call(client, system, request, POST_SCHEMA)
        content = json.loads(text)
        content["instagram_hashtags"] = [t.lstrip("#") for t in content["instagram_hashtags"]]
        content["tiktok_hashtags"] = [t.lstrip("#") for t in content["tiktok_hashtags"]]
        issues = compliance.check_post(content, platforms)
        print(f"  生成 {attempt}回目: 問題 {len(issues)}件 (model={resp.model}, tokens in/out={resp.usage.input_tokens}/{resp.usage.output_tokens})")
        if not issues:
            break
        request = (
            user
            + "\n\n# 前回の案\n"
            + json.dumps(content, ensure_ascii=False)
            + "\n\n# 前回の案の問題点（すべて直して、全体を出し直してください）\n"
            + "\n".join(f"- {i}" for i in issues)
        )

    sky = sky_for(d)
    return {
        "date": d.isoformat(),
        "theme": theme,
        "sky": sky.as_prompt_text(),
        "content": content,
        "issues": issues,
        "status": "ready" if not issues else "needs_review",
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "model": MODEL,
    }


NOTE_SYSTEM_SUFFIX = """
# note記事の仕様
- 2,500〜4,000字のnote記事を、Markdownで書く。1行目は「# タイトル」。
- 構成: 導入（読者の悩みへの共感）→ 本題（見出し3〜5個）→ 今日からできること → 結び。
- {closing}
- SNSより丁寧に、検索で読まれることを意識して、具体例を多めにする。
"""


def generate_note_draft(week_start: dt.date) -> str:
    """週1本のnote記事の下書き（Markdown）。今週のテーマから一つ選んで深掘りする。"""
    client = anthropic.Anthropic()
    sky = sky_for(week_start)
    themes = brand()["weekly_themes"]
    pick = resolve(themes[(week_start.isocalendar().week) % 7], week_start)
    user = f"""今週（{week_start.isoformat()}〜）のnote記事を1本書いてください。

テーマ: {pick['title']} — {pick['brief']}
今週の天体情報（事実。これ以外の天文イベントは書かない）:
{sky.as_prompt_text()}
"""
    closing = (
        "最後に一度だけ「個別鑑定はプロフィールのリンク（ココナラ）から受け付けています」と添える。"
        if offers_readings()
        else "最後に一度だけ、SNS（Instagram・Threads）のフォローをやさしくお願いする。鑑定や有料サービスの案内はしない。"
    )
    system = _system_prompt() + NOTE_SYSTEM_SUFFIX.replace("{closing}", closing)
    text, _ = _call(client, system, user, None, max_tokens=20000)
    issues = compliance.find_ng(text)
    if issues:
        text += "\n\n<!-- 自動チェックで見つかった要確認箇所:\n" + "\n".join(issues) + "\n-->\n"
    return text
