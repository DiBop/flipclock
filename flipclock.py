#!/usr/bin/env python3
"""Floating, translucent flip-card clock with multiple timezones (GTK3 + Cairo)."""
import math
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

# Floating/always-on-top/self-positioning need X11; on Wayland run via XWayland.
os.environ.setdefault("GDK_BACKEND", "x11")

import gi  # noqa: E402
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GLib, Gtk  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))  # find clockcore via symlink
import clockcore as cc  # noqa: E402

CONFIG = Path.home() / ".config" / "flipclock" / "config.json"
FLIP_SECS = 0.4

# Base geometry (multiplied by scale)
CW, CH, GAP, COLON, PAD, ZGAP, TOP, BOT = 46, 70, 5, 18, 14, 26, 22, 22


def rounded(cr, x, y, w, h, r):
    cr.new_sub_path()
    cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    cr.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
    cr.close_path()


class FlipClock(Gtk.Window):
    def __init__(self):
        super().__init__(title="Flip Clock")
        self.cfg = cc.load_config(CONFIG)
        self.shown = {}      # (zone_idx, card_idx) -> digit currently displayed
        self.anims = {}      # (zone_idx, card_idx) -> (old, new, start_time)
        self.views = []
        self._save_id = None
        self._anim_id = None
        self._menu = None

        screen = self.get_screen()
        visual = screen.get_rgba_visual()
        if visual and screen.is_composited():
            self.set_visual(visual)
        self.set_app_paintable(True)
        self.set_decorated(False)
        self.set_keep_above(True)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.set_resizable(False)
        self.stick()
        Gtk.Widget.set_opacity(self, self.cfg["opacity"])

        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        self.connect("draw", self.on_draw)
        self.connect("button-press-event", self.on_button)
        self.connect("configure-event", self.on_configure)
        self.connect("popup-menu", lambda *_: (self.open_menu(None), True)[1])
        self.connect("destroy", lambda *_: Gtk.main_level() and Gtk.main_quit())

        self.refresh(animate=False)
        self.apply_size()
        self.place()
        GLib.timeout_add(1000, self.on_tick)

    # ---------- geometry ----------
    def s(self, v):
        return v * self.cfg["scale"]

    def zone_width(self):
        return self.s(4 * CW + 2 * GAP + COLON)

    def apply_size(self):
        n = len(self.cfg["zones"])
        w = self.s(2 * PAD) + n * self.zone_width() + (n - 1) * self.s(ZGAP)
        h = self.s(2 * PAD + TOP + CH + BOT)
        self.set_size_request(int(w), int(h))
        self.resize(int(w), int(h))
        if self.get_realized():
            self.clamp_to_screen(*self.get_position())
        self.queue_draw()

    def place(self):
        x, y = self.cfg["x"], self.cfg["y"]
        display = Gdk.Display.get_default()
        if x is None or y is None:
            mon = display.get_primary_monitor() or display.get_monitor(0)
            wa = mon.get_workarea()
            w, _ = self.get_size_request()
            x, y = wa.x + wa.width - w - 40, wa.y + 40
        self.clamp_to_screen(x, y)

    def clamp_to_screen(self, x, y):
        display = Gdk.Display.get_default()
        mon = display.get_monitor_at_point(int(x), int(y)) or display.get_monitor(0)
        wa = mon.get_workarea()
        w, h = self.get_size_request()
        self.move(*cc.clamp_pos(x, y, w, h, (wa.x, wa.y, wa.width, wa.height)))

    # ---------- time ----------
    def refresh(self, animate=True):
        now = datetime.now(timezone.utc)
        self.views = [cc.zone_view(z, now, self.cfg["h24"]) for z in self.cfg["zones"]]
        t = time.monotonic()
        for zi, v in enumerate(self.views):
            for ci, d in enumerate(v["digits"]):
                if ci == 0 and d == "0" and not self.cfg["h24"]:
                    d = " "
                key = (zi, ci)
                old = self.shown.get(key)
                if old is not None and old != d and animate:
                    self.anims[key] = (old, d, t)
                self.shown[key] = d
        if self.anims and self._anim_id is None:
            self._anim_id = GLib.timeout_add(16, self.on_anim)
        self.queue_draw()

    def reset_digits(self):
        self.shown.clear()
        self.anims.clear()
        self.refresh(animate=False)

    def on_tick(self):
        self.refresh()
        return True

    def on_anim(self):
        t = time.monotonic()
        for k in [k for k, (_, _, st) in self.anims.items() if t - st >= FLIP_SECS]:
            del self.anims[k]
        self.queue_draw()
        if not self.anims:
            self._anim_id = None
            return False
        return True

    # ---------- drawing ----------
    def on_draw(self, _w, cr):
        cr.set_operator(0)  # CLEAR
        cr.paint()
        cr.set_operator(2)  # OVER
        w, h = self.get_size_request()
        rounded(cr, 0, 0, w, h, self.s(16))
        cr.set_source_rgba(0.08, 0.08, 0.09, 0.55)
        cr.fill()

        x = self.s(PAD)
        for zi, v in enumerate(self.views):
            if zi:
                cr.set_source_rgba(1, 1, 1, 0.12)
                cr.rectangle(x - self.s(ZGAP) / 2, self.s(PAD + 6), 1, h - self.s(2 * PAD + 12))
                cr.fill()
            self.draw_zone(cr, x, self.s(PAD), zi, v)
            x += self.zone_width() + self.s(ZGAP)
        return False

    def text(self, cr, s, x, y, size, rgba, align="left", bold=False):
        cr.select_font_face("Sans", 0, 1 if bold else 0)
        cr.set_font_size(size)
        ext = cr.text_extents(s)
        if align == "center":
            x -= ext.x_advance / 2
        elif align == "right":
            x -= ext.x_advance
        cr.set_source_rgba(*rgba)
        cr.move_to(x, y)
        cr.show_text(s)

    def draw_zone(self, cr, x, y, zi, v):
        zw = self.zone_width()
        self.text(cr, v["label"].upper(), x + 2, y + self.s(14), self.s(12),
                  (1, 1, 1, 0.85), bold=True)
        if v["ampm"]:
            self.text(cr, v["ampm"], x + zw - 2, y + self.s(14), self.s(11),
                      (1, 0.72, 0.3, 0.9), align="right", bold=True)
        cy = y + self.s(TOP)
        cx = x
        for ci in range(4):
            if ci == 2:
                for dy in (0.33, 0.67):
                    cr.arc(cx + self.s(COLON) / 2, cy + self.s(CH) * dy, self.s(3.2), 0, 2 * math.pi)
                    cr.set_source_rgba(1, 1, 1, 0.75)
                    cr.fill()
                cx += self.s(COLON)
            self.draw_card(cr, cx, cy, (zi, ci))
            cx += self.s(CW) + (self.s(GAP) if ci in (0, 2) else 0)
        self.text(cr, v["sub"], x + zw / 2, cy + self.s(CH) + self.s(16), self.s(11),
                  (1, 1, 1, 0.6), align="center")

    def draw_half(self, cr, x, y, digit, top, k=1.0):
        cw, ch = self.s(CW), self.s(CH)
        hinge = y + ch / 2
        cr.save()
        cr.translate(0, hinge)
        cr.scale(1, max(k, 0.001))
        cr.translate(0, -hinge)
        cr.rectangle(x, y if top else hinge, cw, ch / 2)
        cr.clip()
        rounded(cr, x, y, cw, ch, self.s(6))
        shade = 0.20 if top else 0.17
        cr.set_source_rgba(shade, shade, shade + 0.01, 0.96)
        cr.fill()
        if digit.strip():
            cr.select_font_face("Sans", 0, 1)
            cr.set_font_size(ch * 0.78)
            ext = cr.text_extents(digit)
            cr.set_source_rgba(0.95, 0.95, 0.95, 1)
            cr.move_to(x + (cw - ext.width) / 2 - ext.x_bearing,
                       hinge - (ext.height / 2) - ext.y_bearing)
            cr.show_text(digit)
        if k < 1:
            cr.rectangle(x, y, cw, ch)
            cr.set_source_rgba(0, 0, 0, (1 - k) * 0.5)
            cr.fill()
        cr.restore()

    def draw_card(self, cr, x, y, key):
        cw, ch = self.s(CW), self.s(CH)
        new = self.shown.get(key, " ")
        anim = self.anims.get(key)
        if anim:
            old, new, st = anim
            p = min(1.0, (time.monotonic() - st) / FLIP_SECS)
            p = 1 - (1 - p) ** 2  # ease-out
            self.draw_half(cr, x, y, new, True)        # new top revealed behind
            self.draw_half(cr, x, y, old, False)       # old bottom until covered
            if p < 0.5:
                self.draw_half(cr, x, y, old, True, 1 - 2 * p)   # old top folds down
            else:
                self.draw_half(cr, x, y, new, False, 2 * p - 1)  # new bottom unfolds
        else:
            self.draw_half(cr, x, y, new, True)
            self.draw_half(cr, x, y, new, False)
        hinge = y + ch / 2
        cr.set_source_rgba(0, 0, 0, 0.7)
        cr.rectangle(x, hinge - self.s(0.8), cw, self.s(1.6))
        cr.fill()

    # ---------- interaction ----------
    def on_button(self, _w, ev):
        if ev.type != Gdk.EventType.BUTTON_PRESS:
            return False
        if ev.button == 1:
            self.begin_move_drag(ev.button, int(ev.x_root), int(ev.y_root), ev.time)
        elif ev.button == 3:
            self.open_menu(ev)
        return True

    def open_menu(self, ev):
        # Build a fresh menu each time (zone list changes) and destroy it once
        # it closes. Destroy on idle: "deactivate" fires before the chosen
        # item's "activate", and destroying earlier would swallow the click.
        if self._menu is not None:
            self._menu.destroy()
        menu = self._menu = self.build_menu()
        menu.attach_to_widget(self)
        menu.connect("deactivate", lambda m: GLib.idle_add(self._drop_menu, m))
        if ev is None:
            menu.popup_at_widget(self, Gdk.Gravity.NORTH_WEST, Gdk.Gravity.NORTH_WEST, None)
        else:
            menu.popup_at_pointer(ev)

    def _drop_menu(self, menu):
        if self._menu is menu:
            self._menu = None
        menu.destroy()
        return False

    def on_configure(self, *_):
        if self._save_id:
            GLib.source_remove(self._save_id)
        self._save_id = GLib.timeout_add(500, self.save_position)
        return False

    def save_position(self):
        self._save_id = None
        self.cfg["x"], self.cfg["y"] = self.get_position()
        cc.save_config(CONFIG, self.cfg)
        return False

    def save(self):
        cc.save_config(CONFIG, self.cfg)

    def build_menu(self):
        menu = Gtk.Menu()

        def item(label, cb, parent=menu, sensitive=True):
            mi = Gtk.MenuItem(label=label)
            mi.connect("activate", lambda *_: cb())
            mi.set_sensitive(sensitive)
            parent.append(mi)
            return mi

        def submenu(label):
            mi = Gtk.MenuItem(label=label)
            sub = Gtk.Menu()
            mi.set_submenu(sub)
            menu.append(mi)
            return sub

        def radio(parent, label, active, cb):
            mi = Gtk.CheckMenuItem(label=label)
            mi.set_draw_as_radio(True)
            mi.set_active(active)
            mi.connect("activate", lambda *_: cb())
            parent.append(mi)

        item("Add timezone…", self.add_zone_dialog)
        rm = submenu("Remove timezone")
        for i, z in enumerate(self.cfg["zones"]):
            item(z, lambda i=i: self.remove_zone(i), rm, len(self.cfg["zones"]) > 1)
        mv = submenu("Move timezone left")
        for i, z in enumerate(self.cfg["zones"]):
            item(z, lambda i=i: self.move_zone(i), mv, i > 0)

        menu.append(Gtk.SeparatorMenuItem())
        op = submenu("Opacity")
        for pct in (100, 85, 70, 55, 40):
            radio(op, f"{pct}%", abs(self.cfg["opacity"] - pct / 100) < 0.01,
                  lambda pct=pct: self.set_opacity_pct(pct))
        sz = submenu("Size")
        for name, sc in (("Small", 0.75), ("Medium", 1.0), ("Large", 1.4), ("Extra large", 2.0)):
            radio(sz, name, abs(self.cfg["scale"] - sc) < 0.01, lambda sc=sc: self.set_scale(sc))
        h24 = Gtk.CheckMenuItem(label="24-hour time")
        h24.set_active(self.cfg["h24"])
        h24.connect("toggled", lambda mi: self.set_h24(mi.get_active()))
        menu.append(h24)

        menu.append(Gtk.SeparatorMenuItem())
        item("Quit", self.destroy)
        menu.show_all()
        return menu

    # ---------- settings ----------
    def zones_changed(self):
        self.save()
        self.reset_digits()
        self.apply_size()

    def remove_zone(self, i):
        if len(self.cfg["zones"]) > 1:
            del self.cfg["zones"][i]
            self.zones_changed()

    def move_zone(self, i):
        z = self.cfg["zones"]
        if i > 0:
            z[i - 1], z[i] = z[i], z[i - 1]
            self.zones_changed()

    def add_zone(self, zone):
        if zone and zone not in self.cfg["zones"]:
            self.cfg["zones"].append(zone)
            self.zones_changed()

    def set_opacity_pct(self, pct):
        self.cfg["opacity"] = pct / 100
        Gtk.Widget.set_opacity(self, self.cfg["opacity"])
        self.save()

    def set_scale(self, sc):
        self.cfg["scale"] = sc
        self.save()
        self.apply_size()

    def set_h24(self, on):
        self.cfg["h24"] = on
        self.save()
        self.reset_digits()

    def add_zone_dialog(self):
        dlg = Gtk.Dialog(title="Add timezone", transient_for=self, modal=True)
        dlg.set_keep_above(True)
        dlg.set_default_size(360, 460)
        dlg.add_buttons("Cancel", Gtk.ResponseType.CANCEL, "Add", Gtk.ResponseType.OK)
        dlg.set_default_response(Gtk.ResponseType.OK)
        box = dlg.get_content_area()
        box.set_spacing(6)
        box.set_border_width(8)
        search = Gtk.SearchEntry(placeholder_text="Search city or region…")
        box.pack_start(search, False, False, 0)
        lb = Gtk.ListBox()
        for z in ["local"] + cc.all_zones():
            row = Gtk.ListBoxRow()
            row.zone = z
            lab = Gtk.Label(label=z.replace("_", " "), xalign=0)
            lab.set_margin_start(6)
            lab.set_margin_top(3)
            lab.set_margin_bottom(3)
            row.add(lab)
            lb.add(row)
        query = {"q": ""}
        lb.set_filter_func(lambda row: query["q"] in row.zone.lower().replace("_", " "))

        def on_search(_e):
            query["q"] = search.get_text().strip().lower()
            lb.invalidate_filter()
            first = next((r for r in lb.get_children()
                          if query["q"] in r.zone.lower().replace("_", " ")), None)
            if first:
                lb.select_row(first)

        search.connect("search-changed", on_search)
        search.connect("activate", lambda *_: dlg.response(Gtk.ResponseType.OK))
        lb.connect("row-activated", lambda *_: dlg.response(Gtk.ResponseType.OK))
        sw = Gtk.ScrolledWindow()
        sw.set_vexpand(True)
        sw.add(lb)
        box.pack_start(sw, True, True, 0)
        dlg.show_all()
        resp = dlg.run()
        row = lb.get_selected_row()
        dlg.destroy()
        if resp == Gtk.ResponseType.OK and row is not None:
            self.add_zone(row.zone)


def acquire_lock():
    """Return an open, locked file, or None if another instance holds it."""
    import fcntl
    run = os.environ.get("XDG_RUNTIME_DIR") or "/tmp"
    f = open(Path(run) / "flipclock.lock", "w")
    try:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        f.close()
        return None
    return f


def main():
    lock = acquire_lock()
    if lock is None:
        print("Flip Clock is already running.", file=sys.stderr)
        return
    FlipClock().show_all()
    Gtk.main()


if __name__ == "__main__":
    main()
