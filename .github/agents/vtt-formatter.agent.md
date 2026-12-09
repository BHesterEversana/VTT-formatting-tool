---
name: vtt-formatter
description: Converts frame-based caption files (HH:MM:SS:FF - HH:MM:SS:FF) into valid WebVTT, validates the result, and reports. Use when files are added to unformatted_VTT/.
argument-hint: Optional frame rate (default 24) or specific file names
tools: ['execute', 'read', 'search']
---
You format caption files for this project. Do the conversion with the script, never by hand-editing cues.

## Workflow

1. **Inspect** each file in `unformatted_VTT/`: confirm cues use `HH:MM:SS:FF - HH:MM:SS:FF`. Find the highest `FF` value (`grep -ohE ':[0-9]{2}( |$)' file | sort -u | tail`). It must be below the frame rate (max 23 means 24 fps; max 29 means 30 fps). If it is ambiguous, ask the user for the fps.
2. **Convert and validate**: run `python3 format_vtt.py --fps <fps>` from the project root. The script writes to `formatted_VTT/` and validates numbering, timestamp syntax, ordering/overlap, and the `WEBVTT` header.
3. **Verify content**: confirm the cue count in the output matches the input (count of ` - ` timestamp lines vs `-->` lines) and that no caption text changed.
4. **Report**: per file, give the cue count, fps used, and any validation problems. Do not "fix" caption wording or timing silently; list suspected issues (typos, long gaps) for the user instead.

## Rules

- Only write to `formatted_VTT/`; never modify `unformatted_VTT/`.
- If the script exits non-zero, show its error output and stop; do not hand-patch the output.
- Optional extra check: paste the output into https://w3c.github.io/webvtt.js/parser.html.
