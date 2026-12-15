"""天文計算（実際の天体位置）。

AIに星の動きを「想像で」書かせると、存在しない新月日や逆行を書いてしまう。
そこで投稿日の天体情報はここで正確に計算し、生成プロンプトに事実として渡す。
"""
from __future__ import annotations

import datetime as dt
import math
from dataclasses import dataclass, field

import ephem

JST = dt.timezone(dt.timedelta(hours=9))

SIGNS = [
    "おひつじ座", "おうし座", "ふたご座", "かに座", "しし座", "おとめ座",
    "てんびん座", "さそり座", "いて座", "やぎ座", "みずがめ座", "うお座",
]
SIGN_EMOJI = ["♈", "♉", "♊", "♋", "♌", "♍", "♎", "♏", "♐", "♑", "♒", "♓"]

PLANETS = {
    "太陽": ephem.Sun,
    "月": ephem.Moon,
    "水星": ephem.Mercury,
    "金星": ephem.Venus,
    "火星": ephem.Mars,
    "木星": ephem.Jupiter,
    "土星": ephem.Saturn,
}


@dataclass
class SkyInfo:
    date: dt.date
    positions: dict[str, str]  # 天体名 -> 星座
    retrograde: list[str]  # 逆行中の天体
    moon_phase_name: str
    moon_age: float
    is_new_moon_day: bool
    is_full_moon_day: bool
    next_new_moon: dt.date
    next_full_moon: dt.date
    sign_ingress_today: list[str] = field(default_factory=list)  # 例: "太陽がやぎ座へ"
    retro_station_today: list[str] = field(default_factory=list)  # 例: "水星が逆行開始"

    def as_prompt_text(self) -> str:
        lines = [f"日付: {self.date.isoformat()}（日本時間）"]
        lines.append("天体の位置: " + "、".join(f"{k}={v}" for k, v in self.positions.items()))
        lines.append(f"月相: {self.moon_phase_name}（月齢{self.moon_age:.1f}）")
        if self.is_new_moon_day:
            lines.append(f"★今日は{self.positions['月']}の新月")
        if self.is_full_moon_day:
            lines.append(f"★今日は{self.positions['月']}の満月")
        lines.append(f"次の新月: {self.next_new_moon.isoformat()} / 次の満月: {self.next_full_moon.isoformat()}")
        lines.append("逆行中の天体: " + ("、".join(self.retrograde) if self.retrograde else "なし"))
        if self.sign_ingress_today:
            lines.append("今日の星座移動: " + "、".join(self.sign_ingress_today))
        if self.retro_station_today:
            lines.append("今日の逆行/順行切替: " + "、".join(self.retro_station_today))
        return "\n".join(lines)


def _ecl_lon(body_cls, when: ephem.Date) -> float:
    body = body_cls()
    body.compute(when)
    # 黄道座標（その日の春分点基準＝トロピカル）
    ecl = ephem.Ecliptic(body, epoch=when)
    return math.degrees(float(ecl.lon)) % 360.0


def _sign_of(lon: float) -> int:
    return int(lon // 30) % 12


def _jst_noon(d: dt.date) -> ephem.Date:
    # 日本時間の正午をUTCに変換して計算基準にする
    return ephem.Date(dt.datetime(d.year, d.month, d.day, 3, 0, 0))


def _to_jst_date(e: ephem.Date) -> dt.date:
    return e.datetime().replace(tzinfo=dt.timezone.utc).astimezone(JST).date()


def _is_retro(body_cls, d: dt.date) -> bool:
    a = _ecl_lon(body_cls, _jst_noon(d) - 0.5)
    b = _ecl_lon(body_cls, _jst_noon(d) + 0.5)
    diff = (b - a + 540) % 360 - 180
    return diff < 0


def sky_for(d: dt.date) -> SkyInfo:
    noon = _jst_noon(d)
    positions: dict[str, str] = {}
    ingress: list[str] = []
    for name, cls in PLANETS.items():
        idx = _sign_of(_ecl_lon(cls, noon))
        positions[name] = SIGNS[idx]
        if name != "月":
            prev_idx = _sign_of(_ecl_lon(cls, _jst_noon(d - dt.timedelta(days=1))))
            if prev_idx != idx:
                ingress.append(f"{name}が{SIGNS[idx]}へ移動")

    retro, stations = [], []
    for name in ("水星", "金星", "火星", "木星", "土星"):
        cls = PLANETS[name]
        today = _is_retro(cls, d)
        yesterday = _is_retro(cls, d - dt.timedelta(days=1))
        if today:
            retro.append(name)
        if today and not yesterday:
            stations.append(f"{name}が逆行開始")
        if yesterday and not today:
            stations.append(f"{name}が順行に戻る")

    # 月相
    start_of_day = ephem.Date(dt.datetime(d.year, d.month, d.day) - dt.timedelta(hours=9))
    end_of_day = ephem.Date(start_of_day + 1)
    prev_new = ephem.previous_new_moon(noon)
    moon_age = float(noon - prev_new)
    next_new = ephem.next_new_moon(start_of_day)
    next_full = ephem.next_full_moon(start_of_day)
    is_new = start_of_day <= next_new < end_of_day
    is_full = start_of_day <= next_full < end_of_day

    if is_new:
        phase = "新月"
    elif is_full:
        phase = "満月"
    elif moon_age < 7.4:
        phase = "上弦に向かう三日月"
    elif moon_age < 14.8:
        phase = "上弦〜満月に向かう月"
    elif moon_age < 22.1:
        phase = "満月から下弦に向かう月"
    else:
        phase = "下弦〜新月に向かう月"

    return SkyInfo(
        date=d,
        positions=positions,
        retrograde=retro,
        moon_phase_name=phase,
        moon_age=moon_age,
        is_new_moon_day=is_new,
        is_full_moon_day=is_full,
        next_new_moon=_to_jst_date(next_new),
        next_full_moon=_to_jst_date(next_full),
        sign_ingress_today=ingress,
        retro_station_today=stations,
    )


if __name__ == "__main__":
    import sys

    target = dt.date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else dt.datetime.now(JST).date()
    print(sky_for(target).as_prompt_text())
