"""Rough indie budget estimation from parsed screenplay structure.

Rates are configurable flat defaults (USD, indie short-film scale):
crew day rate, equipment per day, per-location cost, post per finished
minute. Shoot days assume 5 pages/day.
"""

from __future__ import annotations

import math
from .parser import ScreenplayParser

DEFAULT_RATES = {
    "crew_day_rate": 2500,        # indie crew package per shoot day
    "location_fee": 500,          # per distinct location
    "equipment_per_day": 800,
    "post_per_minute": 500,
    "pages_per_day": 5.0,
}


class BudgetEstimator:
    def __init__(self, parser: ScreenplayParser, rates: dict | None = None):
        self.parser = parser
        self.rates = dict(DEFAULT_RATES)
        if rates:
            self.rates.update(rates)

    # ------------------------------------------------------------------ #
    def estimate(self) -> dict:
        p = self.parser
        total_minutes = sum(s.estimated_minutes for s in p.scenes)
        total_shots = sum(len(s.shots) for s in p.scenes)
        shoot_days = max(1.0, math.ceil(p.total_pages / self.rates["pages_per_day"]))

        breakdown = {
            "crew": int(shoot_days * self.rates["crew_day_rate"]),
            "locations": len(p.locations) * self.rates["location_fee"],
            "equipment": int(shoot_days * self.rates["equipment_per_day"]),
            "post_production": int(total_minutes * self.rates["post_per_minute"]),
        }

        return {
            "total_scenes": len(p.scenes),
            "total_pages": round(p.total_pages, 2),
            "estimated_runtime_minutes": round(total_minutes, 2),
            "total_shots": total_shots,
            "estimated_shoot_days": round(shoot_days, 1),
            "cost_breakdown": breakdown,
            "estimated_total": sum(breakdown.values()),
            "cost_saving_suggestions": self.suggestions(),
        }

    # ------------------------------------------------------------------ #
    def suggestions(self) -> list[str]:
        """Dynamic suggestions derived from the actual scene structure."""
        p = self.parser
        out: list[str] = []

        by_loc: dict[str, list[int]] = {}
        for s in p.scenes:
            by_loc.setdefault(s.location, []).append(s.number)
        shared = {loc: nums for loc, nums in by_loc.items() if len(nums) > 1}
        if shared:
            detail = "; ".join(f"{loc} (sc{','.join(map(str, nums))})"
                               for loc, nums in sorted(shared.items()))
            out.append(f"Group scenes that share a location to kill company "
                       f"moves: {detail}.")
        else:
            out.append("Every scene is at a unique location — consider "
                       "consolidating sets to cut location fees.")

        heavy = [s for s in p.scenes if len(s.shots) >= 10]
        if heavy:
            nums = ", ".join(f"sc{s.number} ({len(s.shots)} shots)"
                             for s in heavy[:5])
            out.append(f"High shot-count scenes are schedule risk: {nums}. "
                       f"Trim coverage or board them first.")
        else:
            out.append("Shot counts are lean — coverage can be boarded as "
                       "written.")

        out.append("Shoot all dialogue coverage at one location before "
                   "moving on, even if it breaks script order.")
        return out
