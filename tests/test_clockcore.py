import sys, tempfile, unittest
from datetime import datetime, timezone
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import clockcore as cc

NOW = datetime(2026, 12, 21, 15, 5, tzinfo=timezone.utc)


class ZoneView(unittest.TestCase):
    def test_tokyo_24h(self):
        self.assertEqual(cc.zone_view("Asia/Tokyo", NOW, True)["digits"], "0005")

    def test_tokyo_12h_midnight(self):
        v = cc.zone_view("Asia/Tokyo", NOW, False)
        self.assertEqual((v["digits"], v["ampm"]), ("1205", "AM"))

    def test_noon_12h(self):
        v = cc.zone_view("UTC", datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc), False)
        self.assertEqual((v["digits"], v["ampm"]), ("1200", "PM"))

    def test_label(self):
        self.assertEqual(cc.zone_view("America/New_York", NOW, True)["label"], "New York")
        self.assertEqual(cc.zone_view("local", NOW, True)["label"], "Local")

    def test_sub(self):
        self.assertEqual(cc.zone_view("Asia/Tokyo", NOW, True)["sub"], "Tue 22 Dec · UTC+9")
        self.assertEqual(cc.zone_view("Asia/Kolkata", NOW, True)["sub"], "Mon 21 Dec · UTC+5:30")

    def test_no_seconds(self):
        self.assertEqual(len(cc.zone_view("UTC", NOW, True)["digits"]), 4)


class Clamp(unittest.TestCase):
    def test_grows_past_right_edge(self):
        self.assertEqual(cc.clamp_pos(3124, 40, 760, 140, (0, 0, 3840, 2100)), (3080, 40))

    def test_offscreen_saved_pos(self):
        self.assertEqual(cc.clamp_pos(-500, 5000, 200, 100, (0, 30, 1920, 1050)), (0, 980))


class Config(unittest.TestCase):
    def setUp(self):
        self.p = Path(tempfile.mkdtemp()) / "sub" / "config.json"

    def test_missing(self):
        self.assertEqual(cc.load_config(self.p), cc.DEFAULTS)

    def test_corrupt(self):
        self.p.parent.mkdir(parents=True); self.p.write_text("{bad")
        self.assertEqual(cc.load_config(self.p), cc.DEFAULTS)

    def test_invalid_zone_dropped(self):
        self.p.parent.mkdir(parents=True); self.p.write_text('{"zones": ["Nope/Zone"]}')
        self.assertEqual(cc.load_config(self.p)["zones"], ["local"])

    def test_bad_value_types_fall_back(self):
        self.p.parent.mkdir(parents=True)
        self.p.write_text('{"opacity": "0.5", "scale": 0, "h24": "false", "x": "abc", "y": null, "zones": ["UTC"]}')
        cfg = cc.load_config(self.p)
        self.assertEqual(cfg, dict(cc.DEFAULTS, zones=["UTC"]))

    def test_opacity_clamped(self):
        self.p.parent.mkdir(parents=True)
        self.p.write_text('{"opacity": 5, "scale": 1.4}')
        cfg = cc.load_config(self.p)
        self.assertEqual((cfg["opacity"], cfg["scale"]), (1.0, 1.4))

    def test_defaults_not_shared(self):
        cc.load_config(self.p)["zones"].append("Asia/Tokyo")
        self.p.parent.mkdir(parents=True); self.p.write_text("{bad")
        cc.load_config(self.p)["zones"].append("Asia/Tokyo")
        self.assertEqual(cc.DEFAULTS["zones"], ["local"])

    def test_roundtrip(self):
        cfg = dict(cc.DEFAULTS, zones=["Asia/Tokyo", "local"], h24=False, x=10, y=20)
        cc.save_config(self.p, cfg)
        self.assertEqual(cc.load_config(self.p), cfg)

    def test_all_zones(self):
        z = cc.all_zones()
        self.assertIn("Europe/London", z); self.assertEqual(z, sorted(z))


if __name__ == "__main__":
    unittest.main()
