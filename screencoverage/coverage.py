"""Assemble the full coverage report: parse -> shots -> continuity -> budget."""

from __future__ import annotations

from .parser import ScreenplayParser
from .shots import ShotListGenerator
from .continuity import ContinuityChecker
from .budget import BudgetEstimator


class CoverageReport:
    """Build a complete report dict from screenplay text in one call."""

    def __init__(self, project_name: str = "Untitled Project",
                 rates: dict | None = None):
        self.project_name = project_name
        self.rates = rates

    def build(self, text: str) -> dict:
        parser = ScreenplayParser()
        parser.parse(text)

        shots = ShotListGenerator()
        shots.generate_all(parser.scenes)

        continuity = ContinuityChecker(parser).check_all()
        budget = BudgetEstimator(parser, self.rates).estimate()

        return {
            "project_name": self.project_name,
            "summary": {
                "total_scenes": len(parser.scenes),
                "total_pages": round(parser.total_pages, 2),
                "total_characters": len(parser.characters),
                "total_locations": len(parser.locations),
                "total_shots": sum(len(s.shots) for s in parser.scenes),
            },
            "characters": parser.characters,
            "locations": parser.locations,
            "scenes": [
                {
                    "number": s.number,
                    "heading": s.heading,
                    "pages": s.estimated_pages,
                    "minutes": s.estimated_minutes,
                    "characters": s.characters,
                    "shot_count": len(s.shots),
                    "shots": s.shots,
                }
                for s in parser.scenes
            ],
            "continuity_issues": continuity,
            "budget_estimate": budget,
        }
