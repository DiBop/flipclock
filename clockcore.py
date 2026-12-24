"""Pure logic for the flip clock: per-zone time views and config persistence."""
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo, available_timezones

DEFAULTS = {"zones": ["local"], "x": None, "y": None,
            "opacity": 0.85, "h24": True, "scale": 1.0}


def _defaults():
    """A fresh copy of DEFAULTS, so callers never mutate the shared lists."""
    return json.loads(json.dumps(DEFAULTS))


def _valid_zone(z):
    if z == "local":
        return True
    try:
        ZoneInfo(z)
        return True
    except Exception:
        return False


def load_config(path: Path) -> dict:
    cfg = _defaults()
    try:
        data = json.loads(Path(path).read_text())
        if isinstance(data, dict):
            cfg.update({k: v for k, v in data.items() if k in DEFAULTS})
    except Exception:
        return _defaults()
    def num(v):
        return isinstance(v, (int, float)) and not isinstance(v, bool)

    cfg["opacity"] = min(1.0, max(0.1, float(cfg["opacity"]))) if num(cfg["opacity"]) else DEFAULTS["opacity"]
    cfg["scale"] = cfg["scale"] if num(cfg["scale"]) and 0.25 <= cfg["scale"] <= 4 else DEFAULTS["scale"]
    if not isinstance(cfg["h24"], bool):
        cfg["h24"] = DEFAULTS["h24"]
    if not (num(cfg["x"]) and num(cfg["y"])):
        cfg["x"], cfg["y"] = None, None
    zones = cfg.get("zones")
    zones = [z for z in zones if isinstance(z, str) and _valid_zone(z)] if isinstance(zones, list) else []
    cfg["zones"] = zones or ["local"]
    return cfg


def save_config(path: Path, cfg: dict) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(cfg, indent=2))
    tmp.replace(path)


def _offset(dt):
    mins = int(dt.utcoffset().total_seconds() // 60)
    sign = "+" if mins >= 0 else "-"
    h, m = divmod(abs(mins), 60)
    return f"UTC{sign}{h}" + (f":{m:02d}" if m else "")


def zone_view(zone: str, now_utc: datetime, h24: bool) -> dict:
    if zone == "local":
        dt, label = now_utc.astimezone(), "Local"
    else:
        dt = now_utc.astimezone(ZoneInfo(zone))
        label = zone.split("/")[-1].replace("_", " ")
    if h24:
        hour, ampm = dt.hour, ""
    else:
        hour, ampm = (dt.hour % 12) or 12, ("AM" if dt.hour < 12 else "PM")
    return {"digits": f"{hour:02d}{dt.minute:02d}", "ampm": ampm, "label": label,
            "sub": f"{dt.strftime('%a')} {dt.day} {dt.strftime('%b')} · {_offset(dt)}"}


def all_zones() -> list:
    return sorted(z for z in available_timezones() if "/" in z or z == "UTC")


def clamp_pos(x: int, y: int, w: int, h: int, workarea: tuple) -> tuple:
    """Keep a w×h window at (x, y) inside workarea (wx, wy, ww, wh)."""
    wx, wy, ww, wh = workarea
    return (max(wx, min(int(x), wx + ww - w)), max(wy, min(int(y), wy + wh - h)))
