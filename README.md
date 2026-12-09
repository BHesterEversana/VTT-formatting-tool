# VTT Format Tool

Converts frame-based caption exports into valid WebVTT files.
The tool reads caption files with frame-based timestamps and converts them into the WebVTT format, which is widely supported for video subtitles.

## What it does

- Adds the `WEBVTT` header and numbers cues sequentially.
- Converts `HH:MM:SS:FF - HH:MM:SS:FF` to `HH:MM:SS.mmm --> HH:MM:SS.mmm`. The `FF` field is a **frame count**, converted as `FF × 1000 / fps` ms. Frame rate defaults to 24, since the sample file's frames never exceed 23. Pass `--fps` if your source differs.
- Also accepts `MM:SS --> MM:SS` cues (e.g. `01:03 --> 01:08`). A stray trailing digit (`00:071`) is dropped, and a cue that overlaps the next one is clamped to the next cue's start. Each fix is printed as a `warning:` so you can review it.
- Validates header, cue numbering, timestamp syntax, `end > start`, no overlapping cues, and non-empty text.
- Never changes caption text.

## Prerequisites

- **Python 3.8+** (`python3 --version`). No packages to install; the script uses only the standard library.
- **Input files** in `unformatted_VTT/` with `.vtt` extension, UTF-8 encoded, in the `HH:MM:SS:FF - HH:MM:SS:FF` cue format.
- **Frame rate** of the source video, if it isn't 24 fps (see `--fps`).
- **Agentic mode only:** VS Code with GitHub Copilot Chat (agent mode) and this folder opened as the workspace. The command-line mode needs none of this.
- **Output folder** `formatted_VTT/` must exist and will contain the converted WebVTT files.

## Project structure

```text
VTT_Format_Tool/
├── README.md                           # this file
├── format_vtt.py                       # the converter + validator (Python 3, stdlib only)
├── unformatted_VTT/                    # drop source caption files here
├── formatted_VTT/                      # converted output
└── .github/
    ├── agents/vtt-formatter.agent.md   # agent: inspect → convert → validate → report
    └── prompts/vtt-format.prompt.md    # /vtt-format: launches the agent
```

**Input** (`unformatted_VTT/*.vtt`):
Place the unformatted caption files here.

```text
00:00:47:15 - 00:00:49:11
I’m Antonio Anzueto,
```

**Output** (`formatted_VTT/*.vtt`):

```text
WEBVTT 

1
00:00:47.625 --> 00:00:49.458
I’m Antonio Anzueto,
```

## Usage

### Agentic (recommended)

Run `/vtt-format` in Copilot Chat (or select the `vtt-formatter` agent). The agent checks the frame rate, runs the script, validates the output, verifies cue counts, and reports.

### Command line

```bash
python3 format_vtt.py                  # convert everything, then validate (24 fps)
python3 format_vtt.py --fps 30         # different frame rate
python3 format_vtt.py --validate-only  # only validate formatted_VTT/
```

The script exits non-zero if any file fails conversion or validation.

## Validation

Optionally cross-check with the W3C parser: <https://w3c.github.io/webvtt.js/parser.html>
