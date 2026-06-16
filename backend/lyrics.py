"""
Lyrics via LRCLIB (https://lrclib.net) — a free, no-auth, crowd-sourced lyrics
database that returns both plain and time-synced (LRC) lyrics.

Why an API instead of bundling lyrics: song lyrics are copyrighted. This app
never stores or ships lyrics itself; it looks them up at request time from a
lyrics provider. For a commercial product you'd want a properly licensed source
(e.g. Musixmatch). LRCLIB is great for personal use and prototyping.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import List

import requests

LRCLIB = "https://lrclib.net/api/get"
LRCLIB_SEARCH = "https://lrclib.net/api/search"

_LRC_LINE = re.compile(r"\[(\d+):(\d+(?:\.\d+)?)\]\s?(.*)")


@dataclass
class SyncedLine:
    time: float   # seconds
    text: str


@dataclass
class Lyrics:
    found: bool
    plain: str = ""
    synced: List[SyncedLine] = field(default_factory=list)
    source: str = "lrclib.net"

    def as_dict(self) -> dict:
        return {
            "found": self.found,
            "plain": self.plain,
            "synced": [{"time": round(l.time, 2), "text": l.text} for l in self.synced],
            "source": self.source,
        }


def _parse_lrc(lrc: str) -> List[SyncedLine]:
    lines: List[SyncedLine] = []
    for raw in lrc.splitlines():
        m = _LRC_LINE.match(raw.strip())
        if not m:
            continue
        minutes, seconds, text = m.groups()
        t = int(minutes) * 60 + float(seconds)
        lines.append(SyncedLine(time=t, text=text.strip()))
    return lines


def fetch_lyrics(
    track_name: str,
    artist_name: str | None = None,
    duration: float | None = None,
    timeout: float = 10.0,
) -> Lyrics:
    """Look up lyrics by track/artist. Falls back to fuzzy search if exact miss."""
    # 1) Exact get (best chance at correctly-synced lyrics)
    if artist_name:
        params = {
            "track_name": track_name,
            "artist_name": artist_name,
        }
        if duration:
            params["duration"] = int(duration)
        try:
            r = requests.get(LRCLIB, params=params, timeout=timeout,
                             headers={"User-Agent": "ChordTube (personal use)"})
            if r.status_code == 200:
                return _from_payload(r.json())
        except requests.RequestException:
            pass

    # 2) Fuzzy search fallback
    try:
        q = track_name if not artist_name else f"{track_name} {artist_name}"
        r = requests.get(LRCLIB_SEARCH, params={"q": q}, timeout=timeout,
                         headers={"User-Agent": "ChordTube (personal use)"})
        if r.status_code == 200:
            results = r.json()
            if results:
                # prefer a result that has synced lyrics
                results.sort(key=lambda x: bool(x.get("syncedLyrics")), reverse=True)
                return _from_payload(results[0])
    except requests.RequestException:
        pass

    return Lyrics(found=False)


def _from_payload(data: dict) -> Lyrics:
    synced_raw = data.get("syncedLyrics") or ""
    plain = data.get("plainLyrics") or ""
    synced = _parse_lrc(synced_raw) if synced_raw else []
    return Lyrics(
        found=bool(plain or synced),
        plain=plain,
        synced=synced,
    )