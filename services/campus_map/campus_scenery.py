"""Read the bundled NTHU boundary and landscape snapshot."""

from functools import lru_cache
import json
from pathlib import Path


SCENERY_FILE = Path(__file__).resolve().parents[2] / "data" / "campus_scenery.json"


@lru_cache(maxsize=2)
def _load_scenery(mtime_ns: int) -> dict:
    del mtime_ns
    return json.loads(SCENERY_FILE.read_text(encoding="utf-8"))


def load_scenery() -> dict:
    return _load_scenery(SCENERY_FILE.stat().st_mtime_ns)
