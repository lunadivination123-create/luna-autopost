"""Threads API での投稿（テキスト／画像カルーセル）。"""
from __future__ import annotations

import time

import requests

from . import PublishError, raise_for_api

BASE = "https://graph.threads.net/v1.0"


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

    def _publish(self, creation_id: str) -> str:
        data = self._post(f"{self.user_id}/threads_publish", {"creation_id": creation_id}, "Threads 公開")
        return data["id"]

    def text(self, text: str, topic_tag: str | None = None) -> str:
        if self.dry_run:
            print(f"    [dry-run] Threads テキスト {len(text)}字: {text[:40]}…")
            return "dry-run"
        data = {"media_type": "TEXT", "text": text}
        if topic_tag:
            data["topic_tag"] = topic_tag
        try:
            container = self._post(f"{self.user_id}/threads", data, "Threads 投稿の作成")
        except PublishError:
            if not topic_tag:
                raise
            data.pop("topic_tag")
            container = self._post(f"{self.user_id}/threads", data, "Threads 投稿の作成")
        return self._publish(container["id"])

    def carousel(self, image_urls: list[str], text: str) -> str:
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
        parent = self._post(
            f"{self.user_id}/threads",
            {"media_type": "CAROUSEL", "children": ",".join(children), "text": text},
            "Threads カルーセルの作成",
        )
        self._wait(parent["id"])
        return self._publish(parent["id"])


def whoami(token: str) -> dict:
    resp = requests.get(f"{BASE}/me", params={"fields": "id,username", "access_token": token}, timeout=30)
    return raise_for_api(resp, "Threads アカウント確認")


def exchange_long_lived(short_token: str, app_secret: str) -> dict:
    resp = requests.get(
        "https://graph.threads.net/access_token",
        params={"grant_type": "th_exchange_token", "client_secret": app_secret, "access_token": short_token},
        timeout=30,
    )
    return raise_for_api(resp, "Threads 長期トークン取得")


def refresh_token(token: str) -> dict:
    resp = requests.get(
        "https://graph.threads.net/refresh_access_token",
        params={"grant_type": "th_refresh_token", "access_token": token},
        timeout=30,
    )
    return raise_for_api(resp, "Threads トークン更新")
