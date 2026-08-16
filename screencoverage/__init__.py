"""ScreenCoverage — screenplay text -> shot list, continuity report, budget PDF.

Zero-dependency Python package + CLI. Parses standard screenplay format
(INT./EXT. scene headings, ALL-CAPS character cues, dialogue), generates:

  * per-scene shot lists (establishing, coverage, inserts, closers)
  * continuity checks (location/time mismatches, character gaps)
  * indie budget estimates with cost-saving suggestions
  * a self-contained PDF coverage report (pure-Python PDF writer)
"""

__version__ = "1.0.0"

from .parser import ScreenplayParser, Scene  # noqa: F401
from .shots import ShotListGenerator  # noqa: F401
from .continuity import ContinuityChecker  # noqa: F401
from .budget import BudgetEstimator  # noqa: F401
from .coverage import CoverageReport  # noqa: F401


def build_report(text: str, project_name: str = "Untitled Project") -> dict:
    """One-call helper: screenplay text -> full report dict."""
    return CoverageReport(project_name).build(text)
