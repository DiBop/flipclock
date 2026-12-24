# Flip Clock

A floating, translucent flip-card world clock for the Linux desktop. It stays above your other windows, you can drag it anywhere, and it shows as many timezones as you like, side by side.

![Flip Clock showing Los Angeles, London and Tokyo](docs/screenshot.png)

- Split-flap cards that flip when the time changes
- Several timezones in a row, picked from a searchable list
- Always on top, on every workspace, kept out of the taskbar
- Adjustable opacity and size, 12- or 24-hour time
- Plain Python + GTK 3, with no pip packages and no background services

## Requirements

- An X11 desktop with a compositor (Cinnamon, MATE, Xfce with compositing, KDE, GNOME on Xorg). On Wayland it runs through XWayland, but staying on top depends on your compositor.
- Python 3.9+ and GTK 3 bindings. On Debian, Ubuntu or Linux Mint:

  ```bash
  sudo apt install python3-gi python3-gi-cairo gir1.2-gtk-3.0
  ```

  Fedora: `sudo dnf install python3-gobject gtk3`. Arch: `sudo pacman -S python-gobject gtk3`.

## Install

```bash
git clone https://github.com/DiBop/flipclock.git
cd flipclock
./install.sh              # add --autostart to start it at login
```

This installs for your user only (no sudo): the program goes in `~/.local/share/flipclock`, a `flipclock` command in `~/.local/bin`, and **Flip Clock** appears in your app menu.

To try it without installing, run `python3 flipclock.py`.

## Use

| Action | How |
|---|---|
| Move | Left-click and drag |
| Menu | Right-click (or the Menu key) |
| Add a timezone | Menu → *Add timezone…*, type to search, Enter |
| Remove / reorder | Menu → *Remove timezone* / *Move timezone left* |
| Opacity, size, 12/24-hour | Menu |

Settings and position are saved in `~/.config/flipclock/config.json`. Only one copy runs at a time.

## Uninstall

```bash
./uninstall.sh            # add --purge to also delete your settings
```

## Development

```bash
python3 -m unittest discover tests
```

`clockcore.py` holds the time and settings logic and has tests. `flipclock.py` is the GTK window and drawing. The menu test needs an X display and is skipped without one.

## License

[MIT](LICENSE)
