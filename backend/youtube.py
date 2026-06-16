"""
Pull audio + basic metadata for a YouTube URL using yt-dlp.

Heads-up: programmatically downloading audio from YouTube is against YouTube's
Terms of Service. This is fine for local/personal experimentation, but a public
product needs proper music licensing (this is the genuinely hard part of a
"chords from any song" service — see README). Keep that in mind before shipping.
"""

from __future__ import annotations

import os
import re
import tempfile
from dataclasses import dataclass

import yt_dlp

_YT_ID = re.compile(
    r"(?:v=|/shorts/|youtu\.be/|/embed/|/v/)([0-9A-Za-z_-]{11})"
)


def extract_video_id(url: str) -> str | None:
    m = _YT_ID.search(url)
    if m:
        return m.group(1)
    # bare 11-char id
    if re.fullmatch(r"[0-9A-Za-z_-]{11}", url.strip()):
        return url.strip()
    return None


@dataclass
class Track:
    video_id: str
    title: str
    artist: str | None
    duration: float
    audio_path: str  # local wav/m4a path on disk


def fetch_audio(url: str, out_dir: str | None = None) -> Track:
    """Download bestaudio and transcode to 22.05kHz mono wav (good for analysis)."""
    out_dir = out_dir or tempfile.mkdtemp(prefix="chordtube_")
    outtmpl = os.path.join(out_dir, "%(id)s.%(ext)s")

    ydl_opts = {
        "format": "bestaudio/best",
        "outtmpl": outtmpl,
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "postprocessors": [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "wav",
            }
        ],
        # 22.05kHz mono is plenty for chroma analysis and keeps files small
        "postprocessor_args": ["-ar", "22050", "-ac", "1"],
    }

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=True)

    vid = info["id"]
    audio_path = os.path.join(out_dir, f"{vid}.wav")

    # yt-dlp fills `artist`/`track` for some music videos; fall back to channel/title.
    title = info.get("track") or info.get("title") or vid
    artist = info.get("artist") or info.get("uploader")

    return Track(
        video_id=vid,
        title=title,
        artist=artist,
        duration=float(info.get("duration") or 0.0),
        audio_path=audio_path,
    )