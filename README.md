# ChordTube

Paste a YouTube link, get the **chords and lyrics** of the song laid out as a
lead sheet you can play along to. Transposition is the next step (the data is
already structured for it — see Roadmap).

```
youtube link ──▶ yt-dlp (audio) ──▶ librosa (chord detection) ──▶ chords[]
                          │
                          └────────▶ title/artist ──▶ lrclib.net ──▶ lyrics
```

The browser can't download YouTube audio or analyse a waveform, so this is a
small backend (does the work) plus a single-file frontend (shows the lead
sheet and embeds the player).

## Requirements

- **Python 3.10+**
- **ffmpeg** on your PATH (yt-dlp uses it to extract audio)
  - macOS: `brew install ffmpeg`
  - Debian/Ubuntu: `sudo apt install ffmpeg`
  - Windows: `choco install ffmpeg` or grab a build from ffmpeg.org

## Run it

```bash
cd backend
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt

uvicorn main:app --reload --port 8000
```

Then open **http://localhost:8000** and paste a link.

The backend serves the frontend at `/`, so you don't need a second server. (You
can also just open `frontend/index.html` directly — it'll call the API at
`localhost:8000`.)

## How it works

**`youtube.py`** — `yt-dlp` downloads best audio and transcodes to 22 kHz mono
WAV (plenty for chord analysis, small files). Returns id, title, artist,
duration, and the local audio path.

**`chords.py`** — isolates the harmonic part of the signal, computes a CQT
chromagram (energy in each of the 12 pitch classes over time), and matches each
frame against a bank of chord templates (major, minor, 7, maj7, m7) by cosine
similarity. Adjacent matching frames are merged into timed segments. It's a
classic, dependency-light approach: good enough to play along with, not
transcription-grade.

**`lyrics.py`** — looks up lyrics at request time from
[lrclib.net](https://lrclib.net) (free, no key, returns time-synced LRC when
available). Nothing is stored or bundled.

**`frontend/index.html`** — when synced lyrics exist, chords that land within
each lyric line are stacked above it, and the current line lights up as the
embedded video plays. Otherwise it falls back to a chord timeline + plain
lyrics.

## A note on sources / licensing

Lyrics are copyrighted, and programmatically pulling YouTube audio is against
YouTube's ToS. This is fine for personal practice, but a public product would
need a properly licensed lyrics source (e.g. Musixmatch) and a legitimate audio
source — that licensing, not the code, is the genuinely hard part of a "chords
for any song" service. Build accordingly before shipping.

## Known limits

- Chord accuracy drops on dense mixes, heavy distortion, or key changes. Quiet
  intros may read as "no chord".
- Title → artist/track guessing relies on the usual "Artist - Song" pattern;
  odd titles may miss the lyrics lookup.
- Chord and lyric timings come from two independent sources, so alignment is
  approximate, not bar-accurate.

## Roadmap

- **Transposition** (next): each chord already carries its root index and
  quality, so transposing is a root shift (`(root + n) % 12`) — add a +/-
  control and a capo readout, no re-analysis needed.
- Richer chord vocabulary (sus, dim, aug, slash chords).
- Swap the detector for a trained model (e.g. Chordino / `autochord`) behind the
  same `detect_chords()` signature for better accuracy.
- Cache results by video id so re-opening a song is instant.
```