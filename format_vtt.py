#!/usr/bin/env python3
"""Convert frame-based caption files into valid WebVTT.

Input cues look like:
    00:00:47:15 - 00:00:49:11
    Caption text

MM:SS cues ("00:07 --> 00:21") are also accepted.

Output cues look like:
    1
    00:00:47.625 --> 00:00:49.458
    Caption text

Usage:
    python3 format_vtt.py [--fps 24] [--input unformatted_VTT] [--output formatted_VTT]
    python3 format_vtt.py --validate-only      # validate files in the output folder

Exit code is non-zero if any file fails to convert or validate.
"""

import argparse
import re
import sys
from pathlib import Path

FRAME_TS = r"(\d{2,}):(\d{2}):(\d{2}):(\d{2})"
FRAME_RANGE = re.compile(rf"^{FRAME_TS}\s+-+>?\s+{FRAME_TS}$")
# MM:SS --> MM:SS cues; a stray trailing digit (e.g. "00:071") is tolerated and dropped.
MMSS_TS = r"(\d{2,}):([0-5]\d)\d?"
MMSS_RANGE = re.compile(rf"^{MMSS_TS}\s+-->\s+{MMSS_TS}$")
VTT_TS = r"(\d{2,}):([0-5]\d):([0-5]\d)\.(\d{3})"
VTT_RANGE = re.compile(rf"^{VTT_TS} --> {VTT_TS}$")


def frames_to_timestamp(h, m, s, frames, fps):
    """Return an HH:MM:SS.mmm string; raises ValueError for invalid frame counts."""
    h, m, s, frames = int(h), int(m), int(s), int(frames)
    if m > 59 or s > 59:
        raise ValueError("minutes/seconds out of range")
    if frames >= round(fps):
        raise ValueError(f"frame {frames} is not valid at {fps} fps")
    total_ms = round(((h * 60 + m) * 60 + s) * 1000 + frames * 1000 / fps)
    h, rem = divmod(total_ms, 3_600_000)
    m, rem = divmod(rem, 60_000)
    s, ms = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{s:02d}.{ms:03d}"


def mmss_to_ms(m, s):
    return (int(m) * 60 + int(s)) * 1000


def ms_to_timestamp(total_ms):
    h, rem = divmod(total_ms, 3_600_000)
    m, rem = divmod(rem, 60_000)
    s, ms = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{s:02d}.{ms:03d}"


def convert(content, fps):
    """Convert caption cues to WebVTT text. Returns (text, cue_count, warnings)."""
    lines = content.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n").split("\n")
    cues = []
    warnings = []
    current = None
    for lineno, raw in enumerate(lines, 1):
        line = raw.strip()
        if not line or line.upper().startswith("WEBVTT"):
            continue
        match = FRAME_RANGE.match(line)
        mmss = None if match else MMSS_RANGE.match(line)
        if match:
            g = match.groups()
            try:
                start = frames_to_timestamp(*g[:4], fps)
                end = frames_to_timestamp(*g[4:], fps)
            except ValueError as exc:
                raise ValueError(f"line {lineno}: {exc}") from exc
            current = {"start": start, "end": end, "text": []}
            cues.append(current)
        elif mmss:
            g = mmss.groups()
            if re.search(r"\d{2}:\d{3}\b", line):
                warnings.append(f"line {lineno}: dropped stray digit in timestamp {line!r}")
            current = {"start": mmss_to_ms(*g[:2]), "end": mmss_to_ms(*g[2:]), "text": []}
            cues.append(current)
        elif current is not None:
            current["text"].append(line)
        else:
            raise ValueError(f"line {lineno}: text before first timestamp: {line!r}")

    for i, cue in enumerate(cues):
        if isinstance(cue["start"], int) and i + 1 < len(cues):
            nxt = cues[i + 1]
            if isinstance(nxt["start"], int) and cue["end"] > nxt["start"]:
                warnings.append(
                    f"cue {i + 1}: end {ms_to_timestamp(cue['end'])} overlapped cue {i + 2}; "
                    f"clamped to {ms_to_timestamp(nxt['start'])}"
                )
                cue["end"] = nxt["start"]
    for cue in cues:
        for key in ("start", "end"):
            if isinstance(cue[key], int):
                cue[key] = ms_to_timestamp(cue[key])

    out = ["WEBVTT", ""]
    for i, cue in enumerate(cues, 1):
        out += [str(i), f"{cue['start']} --> {cue['end']}", *cue["text"], ""]
    return "\n".join(out), len(cues), warnings


def to_ms(h, m, s, ms):
    return ((int(h) * 60 + int(m)) * 60 + int(s)) * 1000 + int(ms)


def validate(text):
    """Return a list of problems found in a WebVTT document."""
    problems = []
    lines = text.split("\n")
    if not lines or lines[0] != "WEBVTT":
        problems.append("first line must be exactly 'WEBVTT'")
    if len(lines) > 1 and lines[1] != "":
        problems.append("line 2 must be blank")

    blocks = [b for b in re.split(r"\n{2,}", text.strip("\n")) if b.strip()][1:]
    prev_end = -1
    for expected, block in enumerate(blocks, 1):
        rows = block.split("\n")
        if rows[0] != str(expected):
            problems.append(f"cue {expected}: expected number {expected}, got {rows[0]!r}")
        match = VTT_RANGE.match(rows[1]) if len(rows) > 1 else None
        if not match:
            problems.append(f"cue {expected}: bad timestamp line")
            continue
        g = match.groups()
        start, end = to_ms(*g[:4]), to_ms(*g[4:])
        if end <= start:
            problems.append(f"cue {expected}: end is not after start")
        if start < prev_end:
            problems.append(f"cue {expected}: overlaps previous cue")
        prev_end = end
        if len(rows) < 3:
            problems.append(f"cue {expected}: no caption text")
    if not blocks:
        problems.append("no cues found")
    return problems


def main():
    base = Path(__file__).parent
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--input", type=Path, default=base / "unformatted_VTT")
    parser.add_argument("--output", type=Path, default=base / "formatted_VTT")
    parser.add_argument("--fps", type=float, default=24.0, help="frame rate of the FF field (default: 24)")
    parser.add_argument("--validate-only", action="store_true", help="only validate files in --output")
    args = parser.parse_args()

    failed = False
    if not args.validate_only:
        sources = sorted(args.input.glob("*.vtt"))
        if not sources:
            sys.exit(f"No .vtt files found in {args.input}")
        args.output.mkdir(exist_ok=True)
        for src in sources:
            try:
                text, count, warnings = convert(src.read_text(encoding="utf-8"), args.fps)
                (args.output / src.name).write_text(text, encoding="utf-8")
                print(f"converted {src.name}: {count} cues at {args.fps:g} fps")
                for w in warnings:
                    print(f"  warning: {w}")
            except ValueError as exc:
                failed = True
                print(f"ERROR {src.name}: {exc}", file=sys.stderr)

    for path in sorted(args.output.glob("*.vtt")):
        problems = validate(path.read_text(encoding="utf-8"))
        if problems:
            failed = True
            print(f"INVALID {path.name}", file=sys.stderr)
            for p in problems:
                print(f"  - {p}", file=sys.stderr)
        else:
            print(f"valid {path.name}")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
