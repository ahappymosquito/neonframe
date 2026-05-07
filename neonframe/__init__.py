from __future__ import annotations

from pathlib import Path

_PROJECT_ROOT = str(Path(__file__).resolve().parent.parent)
if _PROJECT_ROOT not in __path__:
    __path__.append(_PROJECT_ROOT)

__all__ = ["__version__"]
__version__ = "1.0.0"
