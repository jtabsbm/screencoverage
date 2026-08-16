"""Parse standard screenplay / Fountain-ish plain text into structured scenes.

Heuristics (no external deps):

* Scene headings: lines starting with INT. / EXT. / INT./EXT. / I/E.
  Format: ``INT. LOCATION - TIME OF DAY`` (``-`` separator; falls back to
  treating a trailing ALL-CAPS token cluster as time of day).
* Character cues: a short ALL-CAPS line (optionally with ``(V.O.)`` /
  ``(CONT'D)`` / ``#2`` extensions) followed by a non-empty line of dialogue.
* Page estimate: the 1 page = 1 minute = ~250 words convention, with a
  1/8-page floor per scene (industry eighths).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

SCENE_HEADING_RE = re.compile(
    r"^(INT\.|EXT\.|INT\./EXT\.|EXT\./INT\.|I/E\.|INT/EXT|EXT/INT)\s*(?P<rest>.+)$",
    re.IGNORECASE,
)

TIME_TOKENS = {
    "DAY", "NIGHT", "MORNING", "AFTERNOON", "EVENING", "SUNSET", "SUNRISE",
    "DAWN", "DUSK", "CONTINUOUS", "LATER", "MOMENTS LATER", "MAGIC HOUR",
}

CHARACTER_RE = re.compile(
    r"^(?P<name>[A-Z0-9][A-Z0-9 .'\-#]*[A-Z0-9.)#])"
    r"(?P<ext>\s*\((?:V\.?O\.?|O\.?S\.?|CONT'D|CONTD|OFF|PRE-LAP)\))?\.?$"
)


@dataclass
class Scene:
    number: int
    scene_type: str = ""          # INT / EXT / INT/EXT
    location: str = ""            # bare location, heading prefix stripped
    time_of_day: str = ""         # DAY / NIGHT / ...
    heading: str = ""             # full original heading line
    description: str = ""         # body text of the scene
    characters: list[str] = field(default_factory=list)   # first-appearance order
    dialogue_lines: dict[str, int] = field(default_factory=dict)  # name -> line count
    estimated_pages: float = 0.0
    estimated_minutes: float = 0.0
    shots: list[dict] = field(default_factory=list)

    @property
    def words(self) -> int:
        return len(self.description.split())


class ScreenplayParser:
    """Parse screenplay text into a list of :class:`Scene` objects."""

    def __init__(self) -> None:
        self.scenes: list[Scene] = []
        self.characters: list[str] = []
        self.locations: list[str] = []
        self.total_pages: float = 0.0

    # ------------------------------------------------------------------ #
    def parse(self, text: str) -> list[Scene]:
        self.scenes = []
        self.characters = []
        self.locations = []
        self.total_pages = 0.0

        blocks = self._split_by_heading(text)
        for idx, (heading_match, heading_line, body_lines) in enumerate(blocks, 1):
            scene = self._build_scene(idx, heading_match, heading_line, body_lines)
            self.scenes.append(scene)
            for ch in scene.characters:
                if ch not in self.characters:
                    self.characters.append(ch)
            if scene.location not in self.locations:
                self.locations.append(scene.location)
            self.total_pages += scene.estimated_pages
        return self.scenes

    # ------------------------------------------------------------------ #
    @staticmethod
    def _split_by_heading(text: str):
        """Yield (match, heading_line, body_lines) for each scene heading."""
        lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
        current = None  # (match, heading_line, body_lines)
        out = []
        for line in lines:
            stripped = line.strip()
            m = SCENE_HEADING_RE.match(stripped) if stripped else None
            if m:
                if current:
                    out.append(current)
                current = (m, stripped, [])
            elif current is not None:
                current[2].append(line)
        if current:
            out.append(current)
        return out

    # ------------------------------------------------------------------ #
    def _build_scene(self, number: int, match: re.Match, heading_line: str,
                     body_lines: list[str]) -> Scene:
        rest = match.group("rest").strip()
        prefix = match.group(1).upper().rstrip(".")
        scene_type = "INT/EXT" if "/" in prefix else prefix

        location, time_of_day = self._split_location_time(rest)

        body = "\n".join(body_lines).strip()
        characters, dialogue_counts = self._extract_characters(body_lines)

        words = len(body.split())
        pages = max(round(words / 250, 3), 0.125)  # 1/8-page floor
        pages = round(pages * 8) / 8               # industry eighths

        return Scene(
            number=number,
            scene_type=scene_type,
            location=location,
            time_of_day=time_of_day,
            heading=heading_line,
            description=body,
            characters=characters,
            dialogue_lines=dialogue_counts,
            estimated_pages=round(pages, 3),
            estimated_minutes=round(pages, 3),  # 1 page = 1 minute convention
        )

    # ------------------------------------------------------------------ #
    @staticmethod
    def _split_location_time(rest: str) -> tuple[str, str]:
        """Split 'COFFEE SHOP - MORNING' into ('COFFEE SHOP', 'MORNING')."""
        # Preferred: dash separator
        for sep in (" - ", " – ", " — ", "-"):
            if sep in rest:
                left, _, right = rest.partition(sep)
                loc = left.strip().rstrip("-").strip()
                tod = right.strip().rstrip("-").strip()
                if loc:
                    return loc, tod
        # Fallback: trailing known time token
        tokens = rest.split()
        if len(tokens) > 1 and tokens[-1].upper().replace(".", "") in {
                t.replace(" ", "") for t in TIME_TOKENS}:
            return " ".join(tokens[:-1]).strip(), tokens[-1].upper()
        return rest.strip(), ""

    # ------------------------------------------------------------------ #
    @staticmethod
    def _extract_characters(body_lines: list[str]) -> tuple[list[str], dict[str, int]]:
        """Find character cues: short ALL-CAPS line with dialogue after it."""
        chars: list[str] = []
        counts: dict[str, int] = {}
        lines = [l.strip() for l in body_lines]
        for i, line in enumerate(lines):
            if not line or line.startswith("("):
                continue
            if SCENE_HEADING_RE.match(line):
                continue
            m = CHARACTER_RE.match(line)
            if not m:
                continue
            name_raw = m.group("name").strip()
            # Screenplay names: 2-30 chars, at least one letter, mostly caps
            if not (2 <= len(name_raw) <= 30):
                continue
            if not any(c.isalpha() for c in name_raw):
                continue
            # next non-blank line should be dialogue (not another cue/heading)
            nxt = next((l for l in lines[i + 1:] if l), "")
            if not nxt or SCENE_HEADING_RE.match(nxt) or CHARACTER_RE.match(nxt):
                continue
            if name_raw not in chars:
                chars.append(name_raw)
            counts[name_raw] = counts.get(name_raw, 0) + 1
        return chars, counts

    # ------------------------------------------------------------------ #
    def find_scene(self, number: int) -> Scene | None:
        for s in self.scenes:
            if s.number == number:
                return s
        return None
