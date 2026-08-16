"""Continuity checks across parsed scenes."""

from __future__ import annotations

from .parser import ScreenplayParser

DAY_ORDER = ["DAWN", "SUNRISE", "MORNING", "DAY", "AFTERNOON",
             "SUNSET", "DUSK", "EVENING", "NIGHT", "MAGIC HOUR"]


class ContinuityChecker:
    """Flag likely continuity problems before they cost a reshoot."""

    def __init__(self, parser: ScreenplayParser):
        self.parser = parser

    # ------------------------------------------------------------------ #
    def check_all(self) -> list[dict]:
        issues: list[dict] = []
        issues += self.check_location_times()
        issues += self.check_character_gaps()
        issues += self.check_singleton_characters()
        return issues

    # ------------------------------------------------------------------ #
    def check_location_times(self) -> list[dict]:
        """Same location visited at different times of day -> verify props,
        light, and wardrobe continuity between the visits."""
        issues = []
        by_loc: dict[str, list] = {}
        for s in self.parser.scenes:
            if s.location:
                by_loc.setdefault(s.location, []).append(s)
        for loc, scenes in sorted(by_loc.items()):
            times = []
            for s in scenes:
                t = s.time_of_day.upper()
                if t and t not in times:
                    times.append(t)
            if len(times) > 1:
                visits = ", ".join(
                    f"sc{s.number}={s.time_of_day or '?'}" for s in scenes)
                issues.append({
                    "type": "location_time_mismatch",
                    "severity": "info",
                    "location": loc,
                    "times": times,
                    "scenes": [s.number for s in scenes],
                    "note": f"{loc} is visited at different times "
                            f"({visits}) — verify light, props and wardrobe "
                            f"carry over correctly.",
                })
        return issues

    # ------------------------------------------------------------------ #
    def check_character_gaps(self, max_gap: int = 3) -> list[dict]:
        """A character who vanishes for many scenes then reappears."""
        issues = []
        for ch in self.parser.characters:
            appears = [s.number for s in self.parser.scenes if ch in s.characters]
            for a, b in zip(appears, appears[1:]):
                gap = b - a - 1  # scenes skipped in between
                if gap >= max_gap:
                    issues.append({
                        "type": "character_gap",
                        "severity": "warning",
                        "character": ch,
                        "from_scene": a,
                        "to_scene": b,
                        "gap_scenes": gap,
                        "note": f"{ch} is absent for {gap} scenes "
                                f"(sc{a} -> sc{b}) — confirm the absence is "
                                f"intended and cast availability covers it.",
                    })
        return issues

    # ------------------------------------------------------------------ #
    def check_singleton_characters(self) -> list[dict]:
        """Characters who appear in exactly one scene (often a typo'd name)."""
        issues = []
        counts: dict[str, int] = {}
        for s in self.parser.scenes:
            for ch in s.characters:
                counts[ch] = counts.get(ch, 0) + 1
        for ch, n in sorted(counts.items()):
            if n == 1:
                issues.append({
                    "type": "singleton_character",
                    "severity": "info",
                    "character": ch,
                    "note": f"{ch} appears in only one scene — check the "
                            f"spelling matches the rest of the script.",
                })
        return issues
