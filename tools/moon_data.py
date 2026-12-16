"""無料占いページ（web/uranai/）用の月データを作る。

ブラウザ側で月の位置を「だいたい」で計算すると星座の境目でずれるため、
ephem で日本時間の正午の月を計算して moon.js に書き出す。

    python tools/moon_data.py 2026-12-01 2028-12-31

出力: web/uranai/moon.js
    window.LUNA_MOON = {start, days: [[月の星座0-11, 月齢, 輝面比%], ...],
                        newMoons: [[日本時間ISO, 星座], ...], fullMoons: [...]}
期間が切れたら、もう一度実行して延ばす（ページ側は期間外なら月の欄を隠す）。
"""
from __future__ import annotations

import datetime as dt
import json
import sys
from pathlib import Path

import ephem

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from luna.astro import _ecl_lon, _jst_noon, _sign_of  # noqa: E402

OUT = Path(__file__).resolve().parent.parent / "web" / "uranai" / "moon.js"
JST = dt.timezone(dt.timedelta(hours=9))


def _jst_iso(d: ephem.Date) -> str:
    t = d.datetime().replace(tzinfo=dt.timezone.utc).astimezone(JST)
    return t.strftime("%Y-%m-%dT%H:%M")


def build(start: dt.date, end: dt.date) -> dict:
    days = []
    d = start
    while d <= end:
        when = _jst_noon(d)
        moon = ephem.Moon(when)
        age = float(when - ephem.previous_new_moon(when))
        days.append([_sign_of(_ecl_lon(ephem.Moon, when)), round(age, 1), round(moon.phase)])
        d += dt.timedelta(days=1)

    def events(fn) -> list:
        out, t = [], ephem.Date(dt.datetime(start.year, start.month, start.day) - dt.timedelta(days=1))
        stop = ephem.Date(dt.datetime(end.year, end.month, end.day) + dt.timedelta(days=40))
        while True:
            t = fn(t)
            if t > stop:
                return out
            out.append([_jst_iso(t), _sign_of(_ecl_lon(ephem.Moon, t))])
            t = ephem.Date(t + 1)

    return {"start": start.isoformat(), "days": days,
            "newMoons": events(ephem.next_new_moon), "fullMoons": events(ephem.next_full_moon)}


if __name__ == "__main__":
    a = dt.date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else dt.date.today()
    b = dt.date.fromisoformat(sys.argv[2]) if len(sys.argv) > 2 else a + dt.timedelta(days=730)
    data = build(a, b)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("window.LUNA_MOON = " + json.dumps(data, separators=(",", ":")) + ";\n", encoding="utf-8")
    print(f"{OUT}  {len(data['days'])} days, {len(data['newMoons'])} new / {len(data['fullMoons'])} full moons")
