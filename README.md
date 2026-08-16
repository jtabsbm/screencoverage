# ScreenCoverage

**Screenplay text → shot list, continuity report, and budget estimate as a PDF — in one command, zero dependencies.**

```bash
python -m screencoverage script.txt --project "My Short"
```

You write in standard screenplay format. ScreenCoverage parses the scenes, boards a
suggested shot list for each one, flags continuity risks before they cost you a
reshoot, prices the shoot at indie rates, and renders everything into a clean,
branded PDF you can hand to your 1st AD, your DP, or your producer.

![License: MIT](https://img.shields.io/badge/license-MIT-blue)
![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-green)
![No dependencies](https://img.shields.io/badge/dependencies-0-success)

## Why this exists

Indie filmmakers and short-film crews routinely prep from a text file: the
screenplay. Turning that into a shot list, a continuity checklist, and a budget
is hours of manual work — usually done the night before the shoot. Coverage
services charge $200+ and take days. ScreenCoverage does the mechanical part
instantly, locally, for free: your script never leaves your machine.

## Install

Requires Python 3.10+. No third-party packages — stdlib only.

```bash
git clone https://github.com/jtabsbm/screencoverage.git
cd screencoverage
python -m screencoverage examples/the_meeting.txt --project "The Meeting"
```

Or install as a package (optional):

```bash
pip install git+https://github.com/jtabsbm/screencoverage.git
screencoverage examples/the_meeting.txt
```

## Usage

```
usage: screencoverage [-h] [--project NAME] [--out OUT] [--json PATH]
                      [--quiet] [--version]
                      script
```

| Flag | What it does |
|---|---|
| `script` | Path to your screenplay `.txt` (standard INT./EXT. headings, ALL-CAPS character cues) |
| `--project NAME` | Project title on the report (default: filename, title-cased) |
| `--out PATH` | Output PDF path (default: `<script>_coverage.pdf`) |
| `--json PATH` | Also dump the raw report as JSON — great for pipelines |
| `--quiet` | Suppress the terminal summary, still write the PDF |
| `--version` | Print version |

**Exit codes:** `0` success · `2` script file not found.

### Real run

Pasted from an actual run against [`examples/the_meeting.txt`](examples/the_meeting.txt)
(Python 3.11, macOS):

```
──────────────────────────────────────────────────────────────
  SCREENCOVERAGE — The Meeting
──────────────────────────────────────────────────────────────
  scenes 4  ·  pages 0.62  ·  locations 3  ·  characters 2  ·  shots 28

  SHOT LIST (first shot per scene)
      1. INT. COFFEE SHOP - MORNING                      8 shots
         e.g. Establishing: COFFEE SHOP
      2. INT. SARAH'S APARTMENT - NIGHT                  6 shots
         e.g. Establishing: SARAH'S APARTMENT
      3. EXT. CITY ROOFTOP - SUNSET                      6 shots
         e.g. Establishing: CITY ROOFTOP
      4. EXT. CITY ROOFTOP - NIGHT                       8 shots
         e.g. Establishing: CITY ROOFTOP

  CONTINUITY
    [INFO] location_time_mismatch: CITY ROOFTOP is visited at different times (sc3=SUNSET, sc4=NIGHT) — veri...

  BUDGET ESTIMATE (indie rates)
    total $5,112  ·  1 shoot days  ·  0.62 min runtime
      crew               $2,500
      locations          $1,500
      equipment          $800
      post_production    $312

  PDF report → docs/sample-report.pdf
──────────────────────────────────────────────────────────────
```

A generated sample: [`docs/sample-report.pdf`](docs/sample-report.pdf) (3 pages).

## What goes into the report

| Section | Contents |
|---|---|
| **Summary** | Scene / page / location / character / shot counts |
| **Scenes** | Heading, eighths-of-page estimate, cast list, shot count per scene |
| **Shot list** | Numbered shots: type (WIDE/MEDIUM/CLOSE/INSERT…), subject, camera move, duration, note |
| **Continuity** | Location/time mismatches, character gaps, singleton characters |
| **Budget** | Crew, locations, equipment, post + dynamic cost-cutting suggestions |

### How each part works

- **Parsing** — Recognizes `INT.` / `EXT.` / `INT./EXT.` / `I/E.` headings with
  `-`-separated time-of-day, ALL-CAPS character cues with `(V.O.)`/`(CONT'D)`
  extensions, and dialogue. Pages are estimated at 1 page ≈ 1 minute ≈ 250
  words with a 1/8-page floor per scene.
- **Shot generation** — Deterministic template: establishing wide → per-character
  medium + close coverage → keyword extras (movement → tracking, devices →
  insert, vehicles → dolly, violence → handheld) → scene closer.
- **Continuity** — Same location visited at different times of day; characters
  absent ≥3 scenes then reappearing; one-scene-only characters (often typos).
- **Budget** — Flat indie rates (crew $2,500/shoot-day, $500/location,
  $800/day equipment, $500/finished-minute post), 5 pages/day shooting pace.
  All rates are configurable in code (`BudgetEstimator(parser, rates={...})`).

## Library use

```python
from screencoverage import build_report

report = build_report(open("script.txt").read(), project_name="My Short")
print(report["summary"])
# {'total_scenes': 4, 'total_pages': 0.62, 'total_locations': 3,
#  'total_characters': 2, 'total_shots': 28}

from screencoverage.report_pdf import build_pdf
build_pdf(report, "out.pdf")
```

Each stage is importable on its own: `ScreenplayParser`, `ShotListGenerator`,
`ContinuityChecker`, `BudgetEstimator`, `CoverageReport`, `PDFWriter`.

## Testing

```bash
python -m unittest discover -s tests -v
```

30 tests covering the parser (headings, cues, eighths, CRLF, edge cases), shot
generation, all three continuity checks, budget math, the PDF writer (valid
header/xref, wrapping, pagination), and CLI end-to-end including exit codes
and JSON/PDF consistency. CI runs the suite on Python 3.10–3.13
([status](https://github.com/jtabsbm/screencoverage/actions)).

## Scope & honesty

- Estimates are planning heuristics, not bids. Rates are defaults you should
  override for your market.
- Parses plain text in standard screenplay conventions (Fountain-friendly);
  it does not read FDX/PDF.
- The budget model is deliberately simple: flat day rates, no union rules,
  no tax incentives.
- Your script is processed entirely locally — no network calls, no telemetry.

## License

MIT — see [LICENSE](LICENSE).
