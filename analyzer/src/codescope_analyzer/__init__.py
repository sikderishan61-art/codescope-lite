"""CodeScope analyzer: a framework-independent, read-only static analysis engine.

The backend depends on this package; this package never imports the backend. Nothing here ever
imports, executes or evaluates the code it analyses.
"""

from codescope_analyzer.config import AnalysisConfig
from codescope_analyzer.contracts import Analyzer, AnalyzerInfo
from codescope_analyzer.info import get_info

__version__ = "0.4.0"

def __getattr__(name: str):  # lazy: importing the package must stay cheap and radon-free
    if name in {"analyze_directory", "NoSourceFilesError"}:
        from codescope_analyzer import engine

        return getattr(engine, name)
    raise AttributeError(name)


__all__ = [
    "AnalysisConfig",
    "Analyzer",
    "AnalyzerInfo",
    "NoSourceFilesError",
    "__version__",
    "analyze_directory",
    "get_info",
]
