"""Write engine.path into user_config.json (used by setup_and_run.bat)."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
cfg = ROOT / "user_config.json"
path = sys.argv[1] if len(sys.argv) > 1 else ""

data = {}
if cfg.exists():
    try:
        data = json.loads(cfg.read_text(encoding="utf-8"))
    except Exception:
        data = {}

engine = data.setdefault("engine", {})
if path:
    engine["path"] = path
engine.setdefault("threads", 1)
engine.setdefault("hash_mb", 32)
cfg.write_text(json.dumps(data, indent=2), encoding="utf-8")
print("[OK] user_config.json engine.path =", engine.get("path", ""))
