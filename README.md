# Cat Pet 🐾

A little white pixel-art cat that lives on your desktop. She wanders along the
bottom of the screen, sits, plays with a ball of yarn, naps (and stretches when
she wakes up), runs, and jumps. You can pick her up and throw her.

<p align="center"><img src="packaging/icon.png" width="128" alt="the cat"></p>

## Controls

| Action | What happens |
|---|---|
| **Left-click** the cat | She reacts (jumps, plays or sits). If she's asleep she wakes up, and sometimes turns her back on you. |
| **Drag** the cat | Pick her up. Let go mid-swing to throw her. |
| **Right-click** the cat | Menu: Walk / Run / Sit / Play / Jump / Stretch / Sleep / Quit |

Clicks anywhere else go straight through to your windows.

## Windows: download & run

### ⬇️ [Download CatPet.exe](https://github.com/Eldax23/cat-pet/releases/latest/download/CatPet.exe)

Nothing to install: download it and double-click it. She'll drop onto the bottom of your screen.

> **"Windows protected your PC"?** The app isn't code-signed (that costs money),
> so SmartScreen warns about it the first time. Click **More info → Run anyway**.

**Start her with Windows:** press <kbd>Win</kbd>+<kbd>R</kbd>, type `shell:startup`,
press Enter, and put `CatPet.exe` (or a shortcut to it) in the folder that opens.

**Quit:** right-click the cat and choose **Quit**.

<details>
<summary>Run or build from source (developers)</summary>

Install Python 3.10+ from python.org, then:

```bat
pip install -r requirements.txt
pythonw start_catpet.pyw
```

To build the .exe yourself: `packaging\build_windows.bat` (output: `dist\CatPet.exe`).
New releases are built automatically by GitHub Actions whenever a `v*` tag is pushed.
</details>

## Linux (Wayland)

Uses GTK4 + [gtk4-layer-shell](https://github.com/wmww/gtk4-layer-shell), so it
works on niri, Sway, Hyprland, river, KDE Plasma and other compositors with the
layer-shell protocol. GNOME does not support it.

```sh
# Ubuntu / Debian
sudo apt install python3-gi python3-gi-cairo gir1.2-gtk-4.0 gir1.2-gtk4layershell-1.0 python3-pil
# Arch
sudo pacman -S python-gobject python-cairo gtk4 gtk4-layer-shell python-pillow

python3 -m catpet
```

Autostart on **niri**: add this to `~/.config/niri/config.kdl`:

```kdl
spawn-at-startup "sh" "-c" "cd ~/Coding/cat-pet && python3 -m catpet"
```

On X11 you can try `python3 -m catpet --backend tk` (needs `python3-tk`).

## Options

```
python3 -m catpet --scale 0.5     # smaller cat (default 0.7)
python3 -m catpet --scale 1.0     # bigger cat
```

## Project layout

```
catpet/brain.py        behaviour / state machine (shared by both platforms)
catpet/sprites.py      loads + scales the frames in assets/
catpet/linux_app.py    Wayland frontend (GTK4 layer-shell overlay)
catpet/windows_app.py  Windows frontend (Tkinter, colour-key transparency)
assets/                transparent animation frames + sprites.json
src/sheet_source.png   the original illustrated sprite sheet
slice_sheet.py         cuts src/sheet_source.png into assets/ (re-run after editing the sheet)
packaging/             Windows build script + icon
```
