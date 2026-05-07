"""支持 ``python -m neonframe``。"""

from .main import main

if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
