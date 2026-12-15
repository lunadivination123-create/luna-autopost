"""スライドを縦動画（リール / TikTok 用 1080x1920 MP4）にする。

音は無音トラックを入れています。TikTokに手動で上げるときに、アプリ内で流行りの音源を付けると伸びやすいです。
"""
from __future__ import annotations

import subprocess
from pathlib import Path

import imageio_ffmpeg

COVER_SEC = 2.8
SLIDE_SEC = 4.2
FADE_SEC = 0.45


def make_reel(frames: list[Path], out: Path) -> Path:
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    durations = [COVER_SEC] + [SLIDE_SEC] * (len(frames) - 1)
    total = sum(durations) - FADE_SEC * (len(frames) - 1)

    cmd = [ffmpeg, "-y", "-loglevel", "error"]
    for frame, dur in zip(frames, durations):
        cmd += ["-loop", "1", "-framerate", "30", "-t", f"{dur:.2f}", "-i", str(frame)]
    cmd += ["-f", "lavfi", "-t", f"{total:.2f}", "-i", "anullsrc=channel_layout=stereo:sample_rate=48000"]

    # スライド間をふわっとクロスフェード
    parts, prev, offset = [], "0:v", 0.0
    for i in range(1, len(frames)):
        offset += durations[i - 1] - FADE_SEC
        label = f"v{i}"
        parts.append(f"[{prev}][{i}:v]xfade=transition=fade:duration={FADE_SEC}:offset={offset:.2f}[{label}]")
        prev = label
    # JPEG由来のフルレンジ色をInstagram/TikTokが期待する通常レンジ(yuv420p)に変換
    parts.append(f"[{prev}]scale=in_range=full:out_range=limited,format=yuv420p[vout]")

    cmd += [
        "-filter_complex", ";".join(parts),
        "-map", "[vout]", "-map", f"{len(frames)}:a",
        "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-profile:v", "high", "-r", "30",
        "-pix_fmt", "yuv420p", "-color_range", "tv",
        "-c:a", "aac", "-b:a", "128k", "-ar", "48000",
        "-t", f"{total:.2f}", "-movflags", "+faststart", str(out),
    ]
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(cmd, check=True)
    return out
