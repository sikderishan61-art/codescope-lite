from __future__ import annotations

from codescope_analyzer.contracts import AnalyzerInfo


def get_info() -> AnalyzerInfo:
    """Return the name and version of the installed analyzer engine."""
    from codescope_analyzer import __version__

    return AnalyzerInfo(name="codescope-analyzer", version=__version__)
