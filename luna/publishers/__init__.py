"""各SNSへの投稿（公式APIのみ）。"""
from __future__ import annotations

import requests


class PublishError(RuntimeError):
    pass


def raise_for_api(resp: requests.Response, where: str) -> dict:
    try:
        data = resp.json()
    except ValueError:
        data = {"raw": resp.text[:500]}
    if resp.status_code >= 400 or (isinstance(data, dict) and "error" in data and data["error"]):
        err = data.get("error", data) if isinstance(data, dict) else data
        if isinstance(err, dict):
            msg = err.get("error_user_msg") or err.get("message") or str(err)
            code = err.get("code")
        else:
            msg, code = str(err), None
        raise PublishError(f"{where} 失敗 (HTTP {resp.status_code}, code={code}): {msg}")
    return data
