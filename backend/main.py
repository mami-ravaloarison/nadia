"""
ChordTube API.

POST /api/analyze {"url": "<youtube link>"} ->
    { videoId, title, artist, duration, chords[], lyrics{} }

The endpoint:
  1. downloads the video's audio (youtube.py),
  2. detects chords from the waveform (chords.py),
  3. looks up lyrics by title/artist (lyrics.py),
then deletes the downloaded audio.
"""
from __future__ import annotations

import os
import shutil

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel

from youtube import fetch_audio, extract_video_id
from chords import detect_chords
from lyrics import fetch_lyrics

app = FastAPI(title="ChordTube", version="0.1.0")

# Open CORS so the frontend can run from anywhere during development.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

FRONTEND_DIR = os.path.join(os.path.dirname(__file__), "..", "frontend")


class AnalyzeRequest(BaseModel):
    url: str


@app.post("/api/analyze")
def analyze(req: AnalyzeRequest):
    url = req.url.strip()
    if not extract_video_id(url):
        raise HTTPException(status_code=400, detail="That doesn't look like a YouTube link.")

    try:
        track = fetch_audio(url)
    except Exception as exc:  # noqa: BLE001  (surface yt-dlp errors to the client)
        raise HTTPException(status_code=502, detail=f"Couldn't pull audio from that video: {exc}")

    work_dir = os.path.dirname(track.audio_path)
    try:
        try:
            chords = detect_chords(track.audio_path)
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(status_code=500, detail=f"Chord detection failed: {exc}")

        lyrics = fetch_lyrics(track.title, track.artist, track.duration)

        return {
            "videoId": track.video_id,
            "title": track.title,
            "artist": track.artist,
            "duration": round(track.duration, 1),
            "chords": [c.as_dict() for c in chords],
            "lyrics": lyrics.as_dict(),
        }
    finally:
        # Never keep the audio around once we've analysed it.
        shutil.rmtree(work_dir, ignore_errors=True)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    path = os.path.join(FRONTEND_DIR, "index.html")
    if os.path.exists(path):
        return FileResponse(path)
    raise HTTPException(status_code=404, detail="frontend/index.html not found")