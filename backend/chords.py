"""
Chord detection.

Approach: separate the harmonic content, compute a chromagram (energy in each of
the 12 pitch classes over time), then match each frame against a bank of chord
templates and keep the best fit. Adjacent frames with the same label are merged
into timed segments.

This is intentionally dependency-light (librosa only) so it runs anywhere. It is
not as accurate as a trained model — for higher quality, swap in `autochord` or
Chordino (see README). The function signature stays the same, so the rest of the
app does not change.
"""

from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import List

import librosa
import numpy as np
from scipy.ndimage import median_filter

# Pitch classes, sharps. Index 0 == C.
NOTES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]


@dataclass
class ChordSegment:
    start: float   # seconds
    end: float     # seconds
    label: str     # e.g. "G", "Em", "Cmaj7", "N" (no chord / silence)

    def as_dict(self) -> dict:
        d = asdict(self)
        d["start"] = round(self.start, 3)
        d["end"] = round(self.end, 3)
        return d


def _build_templates() -> tuple[np.ndarray, List[str]]:
    """Binary pitch-class templates for the chord vocabulary."""
    # interval sets relative to the root
    qualities = {
        "":     [0, 4, 7],        # major
        "m":    [0, 3, 7],        # minor
        "7":    [0, 4, 7, 10],    # dominant 7
        "maj7": [0, 4, 7, 11],    # major 7
        "m7":   [0, 3, 7, 10],    # minor 7
    }
    templates, labels = [], []
    for root in range(12):
        for suffix, intervals in qualities.items():
            vec = np.zeros(12)
            for iv in intervals:
                vec[(root + iv) % 12] = 1.0
            templates.append(vec / np.linalg.norm(vec))
            labels.append(NOTES[root] + suffix)
    return np.array(templates), labels


_TEMPLATES, _LABELS = _build_templates()


def detect_chords(
    audio_path: str,
    *,
    sr: int = 22050,
    hop_length: int = 4096,
    smoothing: int = 7,
    silence_db: float = -45.0,
) -> List[ChordSegment]:
    """Return a list of timed chord segments for an audio file."""
    y, sr = librosa.load(audio_path, sr=sr, mono=True)
    if y.size == 0:
        return []

    # Keep the harmonic part — drums/percussion muddy the chroma otherwise.
    y_harm = librosa.effects.harmonic(y, margin=4)

    chroma = librosa.feature.chroma_cqt(
        y=y_harm, sr=sr, hop_length=hop_length
    )  # shape (12, n_frames)

    # Loudness per frame, used to mark silent / non-chord stretches.
    rms = librosa.feature.rms(
        y=y, frame_length=hop_length * 2, hop_length=hop_length
    )[0]
    rms_db = librosa.amplitude_to_db(rms + 1e-9, ref=np.max)

    # Normalise each frame so matching is about shape, not volume.
    norms = np.linalg.norm(chroma, axis=0, keepdims=True)
    chroma_n = chroma / (norms + 1e-9)

    # Cosine similarity to every template; best template wins per frame.
    sims = _TEMPLATES @ chroma_n              # (n_templates, n_frames)
    best = np.argmax(sims, axis=0)            # (n_frames,)

    # Smooth out single-frame jitter.
    best = median_filter(best, size=smoothing, mode="nearest")

    times = librosa.frames_to_time(
        np.arange(chroma.shape[1] + 1), sr=sr, hop_length=hop_length
    )

    # Build labels per frame, marking quiet frames as "N" (no chord).
    frame_labels = []
    for i, idx in enumerate(best):
        db = rms_db[i] if i < len(rms_db) else -120.0
        frame_labels.append("N" if db < silence_db else _LABELS[idx])

    # Merge consecutive identical labels into segments.
    segments: List[ChordSegment] = []
    run_start = 0
    for i in range(1, len(frame_labels) + 1):
        if i == len(frame_labels) or frame_labels[i] != frame_labels[run_start]:
            label = frame_labels[run_start]
            seg = ChordSegment(
                start=float(times[run_start]),
                end=float(times[i]),
                label=label,
            )
            segments.append(seg)
            run_start = i

    # Drop very short blips by absorbing them into the previous segment.
    cleaned: List[ChordSegment] = []
    min_dur = 0.4
    for seg in segments:
        if cleaned and (seg.end - seg.start) < min_dur:
            cleaned[-1].end = seg.end
        elif cleaned and cleaned[-1].label == seg.label:
            cleaned[-1].end = seg.end
        else:
            cleaned.append(seg)

    return cleaned


if __name__ == "__main__":
    import sys
    for s in detect_chords(sys.argv[1]):
        print(f"{s.start:7.2f} - {s.end:7.2f}  {s.label}")