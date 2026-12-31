"""Local JSON store with atomic writes and a .bak copy. No account, no cloud."""
import json, os, shutil, tempfile
from datetime import datetime, timezone

DEFAULT_SETTINGS = {
    "own_seller": "", "fee_bps": 1325, "fixed_fee_cents": 30,
    "min_profit_cents": 300, "min_margin_pct": 15.0,
    "max_change_pct": 20.0, "min_change_cents": 5, "cooldown_hours": 12,
    "stale_days": 7,
}

def now_iso():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()

def empty_store():
    return {"settings": dict(DEFAULT_SETTINGS), "listings": {}, "competitors": [],
            "history": [], "created_at": now_iso()}

class Store:
    def __init__(self, path):
        self.path = path
        self.data = empty_store()
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                self.data = json.load(f)
            for k, v in DEFAULT_SETTINGS.items():
                self.data.setdefault("settings", {}).setdefault(k, v)
            self.data.setdefault("listings", {})
            self.data.setdefault("competitors", [])
            self.data.setdefault("history", [])

    def save(self):
        d = os.path.dirname(os.path.abspath(self.path))
        os.makedirs(d, exist_ok=True)
        if os.path.exists(self.path):
            shutil.copyfile(self.path, self.path + ".bak")
        fd, tmp = tempfile.mkstemp(dir=d, suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(self.data, f, indent=2, ensure_ascii=False)
            os.replace(tmp, self.path)
        except BaseException:
            if os.path.exists(tmp):
                os.remove(tmp)
            raise
