"""GUI check: right-click menus must not pile up. Skipped without a display."""
import os, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


@unittest.skipUnless(os.environ.get("DISPLAY"), "needs an X display")
class MenuLeak(unittest.TestCase):
    def test_menus_are_destroyed(self):
        import flipclock as fc
        from gi.repository import Gtk
        fc.CONFIG = Path(tempfile.mkdtemp()) / "c.json"
        w = fc.FlipClock()
        w.show_all()

        def menus():
            while Gtk.events_pending():
                Gtk.main_iteration()
            return sum(1 for t in Gtk.Window.list_toplevels()
                       if isinstance(t.get_child(), Gtk.Menu))

        before = menus()
        for _ in range(20):
            w.open_menu(None)
            menus()
            w._menu.deactivate()
        self.assertEqual(menus(), before)
        w.destroy()


if __name__ == "__main__":
    unittest.main()
