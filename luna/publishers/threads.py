"""Threads API での投稿（テキスト／画像カルーセル）。"""
from __future__ import annotations

import time
from urllib.parse import urlencode

import requests

from . import PublishError, raise_for_api

# 2025年にドメインが threads.net → threads.com に変わった（旧ドメインも当面使えるが、公式ドキュメントに合わせる）
GRAPH = "https://graph.threads.com"
BASE = f"{GRAPH}/v1.0"
AUTHORIZE = "https://threads.com/oauth/authorize"
SCOPES = "threads_basic,threads_content_publish"


class ThreadsPublisher:
    def __init__(self, user_id: str, token: str, dry_run: bool = False):
        self.user_id = user_id
        self.token = token
        self.dry_run = dry_run

    def _post(self, path: str, data: dict, where: str) -> dict:
        resp = requests.post(f"{BASE}/{path}", data={**data, "access_token": self.token}, timeout=60)
        return raise_for_api(resp, where)

    def _wait(self, container_id: str, timeout: int = 300) -> None:
        start = time.time()
        while time.time() - start < timeout:
            resp = requests.get(
                f"{BASE}/{container_id}",
                params={"fields": "status,error_message", "access_token": self.token},
                timeout=30,
            )
            data = raise_for_api(resp, "Threads 処理状況の確認")
            if data.get("status") in ("FINISHED", "PUBLISHED"):
                return
            if data.get("status") in ("ERROR", "EXPIRED"):
                raise PublishError(f"Threads コンテナ {container_id}: {data.get('error_message')}")
            time.sleep(5)
        raise PublishError("Threads の処理がタイムアウトしました")

    def _publish(self, creation_id: str, tries: int = 4) -> str:
        # 作ったばかりの投稿は、Threads 側の準備ができるまで「見つからない」（code=24）と返されることがある。
        # 公式の目安は「作成から平均30秒待ってから公開」。少し待ってやり直す（見つからない＝未公開なので二重投稿にはならない）。
        for attempt in range(tries):
            try:
                data = self._post(f"{self.user_id}/threads_publish", {"creation_id": creation_id}, "Threads 公開")
                return data["id"]
            except PublishError as e:
                if "code=24" not in str(e) or attempt == tries - 1:
                    raise
                time.sleep(20)
        raise PublishError("Threads の公開に失敗しました")

    def _create(self, data: dict, optional: tuple[str, ...], where: str) -> str:
        """投稿を作る。optional の項目（リンクカード・トピックタグ）で断られたら、外してやり直す。"""
        data = {k: v for k, v in data.items() if v is not None}
        while True:
            try:
                return self._post(f"{self.user_id}/threads", data, where)["id"]
            except PublishError:
                extra = [k for k in optional if k in data]
                if not extra:
                    raise
                data.pop(extra[0])

    def text(self, text: str, topic_tag: str | None = None, link: str | None = None) -> str:
        if self.dry_run:
            print(f"    [dry-run] Threads テキスト {len(text)}字{'（リンクカード: ' + link + '）' if link else ''}: {text[:40]}…")
            return "dry-run"
        data = {"media_type": "TEXT", "text": text, "link_attachment": link, "topic_tag": topic_tag}
        cid = self._create(data, ("link_attachment", "topic_tag"), "Threads 投稿の作成")
        self._wait(cid)
        time.sleep(10)
        return self._publish(cid)

    def carousel(self, image_urls: list[str], text: str, topic_tag: str | None = None) -> str:
        if self.dry_run:
            print(f"    [dry-run] Threads カルーセル {len(image_urls)}枚: {text[:40]}…")
            return "dry-run"
        children = []
        for url in image_urls[:20]:
            c = self._post(
                f"{self.user_id}/threads",
                {"media_type": "IMAGE", "image_url": url, "is_carousel_item": "true"},
                "Threads 画像の登録",
            )
            children.append(c["id"])
        for cid in children:
            self._wait(cid)
        parent = self._create(
            {"media_type": "CAROUSEL", "children": ",".join(children), "text": text, "topic_tag": topic_tag},
            ("topic_tag",),
            "Threads カルーセルの作成",
        )
        self._wait(parent)
        time.sleep(10)
        return self._publish(parent)


def whoami(token: str) -> dict:
    resp = requests.get(f"{BASE}/me", params={"fields": "id,username", "access_token": token}, timeout=30)
    return raise_for_api(resp, "Threads アカウント確認")


def exchange_long_lived(short_token: str, app_secret: str) -> dict:
    resp = requests.get(
        f"{GRAPH}/access_token",
        params={"grant_type": "th_exchange_token", "client_secret": app_secret, "access_token": short_token},
        timeout=30,
    )
    return raise_for_api(resp, "Threads 長期トークン取得")


def refresh_token(token: str) -> dict:
    resp = requests.get(
        f"{GRAPH}/refresh_access_token",
        params={"grant_type": "th_refresh_token", "access_token": token},
        timeout=30,
    )
    return raise_for_api(resp, "Threads トークン更新")


def authorize_url(app_id: str, redirect_uri: str) -> str:
    """ブラウザで開く認証ウィンドウのURL。許可すると redirect_uri に ?code=... が付いて戻ってくる。"""
    q = {"client_id": app_id, "redirect_uri": redirect_uri, "scope": SCOPES, "response_type": "code"}
    return f"{AUTHORIZE}?{urlencode(q)}"


def exchange_code(app_id: str, app_secret: str, code: str, redirect_uri: str) -> dict:
    """認証コード（1時間・1回限り）を短期トークンに交換する。"""
    resp = requests.post(
        f"{GRAPH}/oauth/access_token",
        data={
            "client_id": app_id,
            "client_secret": app_secret,
            "grant_type": "authorization_code",
            "redirect_uri": redirect_uri,
            "code": code,
        },
        timeout=30,
    )
    return raise_for_api(resp, "Threads 認証コードの交換")


def quota(user_id: str, token: str) -> dict:
    """投稿上限の確認（投稿の権限があるかの確認にも使う。実際には投稿しない）。"""
    resp = requests.get(
        f"{BASE}/{user_id}/threads_publishing_limit",
        params={"fields": "quota_usage,config", "access_token": token},
        timeout=30,
    )
    return raise_for_api(resp, "Threads 投稿上限の確認")
