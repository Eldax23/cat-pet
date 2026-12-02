# Cat Pet 🐾

A little pixel-art cat who lives on your desktop. It wanders along the bottom of
the screen, sits, plays, naps (and stretches when it wakes up), runs, and jumps.
You can pick it up and throw it.

## Meet the cats

<table>
  <tr>
    <td align="center" width="50%"><img src="docs/sokar.png" height="140" alt="Sokar"><br><b>Sokar</b></td>
    <td align="center" width="50%"><img src="docs/keto.png" height="140" alt="Keto"><br><b>Keto</b></td>
  </tr>
  <tr>
    <td>A white cat with green eyes and a pink nose. Plays with a ball of yarn, and
    sometimes turns his back on you if you wake him up.</td>
    <td>A fluffy grey kitten with big blue-grey eyes. Chases butterflies, and
    sleeps curled up in a ball.</td>
  </tr>
</table>

One cat is on screen at a time. **Right-click the cat → Cat** to switch; your
choice is remembered next time.

## Controls

| Action | What happens |
|---|---|
| **Left-click** the cat | The cat reacts (jumps, plays or sits). If it's asleep it wakes up, and sometimes turns its back on you. |
| **Drag** the cat | Pick the cat up. Let go mid-swing to throw it. |
| **Right-click** the cat | Menu: **Cat** (switch cats, when you have more than one) / Walk / Run / Sit / Play / Jump / Stretch / Sleep / Quit |

Clicks anywhere else go straight through to your windows.

## Windows: download & run

### ⬇️ [Download CatPet.exe](https://github.com/Eldax23/cat-pet/releases/latest/download/CatPet.exe)

Nothing to install: download it and double-click it. Your cat drops onto the bottom of your screen.

> **"Windows protected your PC"?** The app isn't code-signed (that costs money),
> so SmartScreen warns about it the first time. Click **More info → Run anyway**.

**Start the cat with Windows:** press <kbd>Win</kbd>+<kbd>R</kbd>, type `shell:startup`,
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
New releases (Windows + Mac) are built automatically by GitHub Actions whenever a `v*` tag is pushed.
</details>

## macOS: download & run

### ⬇️ [Download CatPet for Mac](https://github.com/Eldax23/cat-pet/releases/latest/download/CatPet-macOS.zip)

For Apple Silicon Macs (M1 or newer). On an Intel Mac, use the "from source"
steps below.

1. Download the zip and double-click it to unzip. You get **CatPet.app**.
2. Drag **CatPet.app** into your **Applications** folder.
3. Double-click it. The first time, macOS will say it *"can't be opened"* or
   *"can't verify the developer"*, because the app isn't notarized by Apple (that needs a paid
   developer account). To allow it:
   - Open **System Settings → Privacy & Security**, scroll down, and click
     **Open Anyway** next to the CatPet message. Then confirm with **Open**.
   - *Or*, in Terminal: `xattr -dr com.apple.quarantine /Applications/CatPet.app`
4. Your cat drops onto the bottom of your screen, just above the Dock.

There's no Dock icon. To **quit**, right-click (or Control-click) the cat and choose **Quit**.

**Start the cat at login:** System Settings → General → **Login Items** → click **+**
under "Open at Login" and choose CatPet.

<details>
<summary>Run from source (Intel Macs, or if you'd rather not run an unsigned app)</summary>

1. Install Python 3.10+ from [python.org](https://www.python.org/downloads/macos/).
   It includes Tk, which the app uses. Homebrew's Python needs `brew install python-tk` too.
2. Download this repo (green **Code** button → **Download ZIP**) and unzip it.
3. In Terminal:

```sh
cd ~/Downloads/cat-pet-main
python3 -m pip install -r requirements.txt
python3 -m catpet
```

To build the .app yourself: `bash packaging/build_macos.sh` (output: `dist/CatPet.app`).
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
python3 -m catpet --list          # show available cats
python3 -m catpet --cat sokar     # pick a cat (it's remembered for next time)
python3 -m catpet --scale 0.5     # smaller cat (default 0.7)
python3 -m catpet --scale 1.0     # bigger cat
```

## Adding another cat

Only one cat is on screen at a time; you switch between them from the
right-click **Cat** menu, and the app remembers your choice.

1. Make a sprite sheet laid out like `cats/sokar/sheet_source.png`: eight
   labelled rows of frames (idle, sit, walk, run, sleep, jump, play, stretch),
   cats with dark outlines on a plain background, walking/running cats facing right.
2. Create `cats/<id>/` (e.g. `cats/mochi/`), put the sheet in it as `sheet_source.png`,
   and copy `cats/sokar/cat.json` next to it. Change `"name"`, and if your
   layout differs, the `sections` boxes (`[x0, y0, x1, y1]` around each row of
   frames) and the `labels` boxes (title text to ignore).
3. Run `python3 slice_sheet.py mochi`. The frames land in `cats/mochi/frames/`.
   Check them, then commit. The next Windows build bundles the new cat automatically.

## Project layout

```
cats/<id>/cat.json            name + where each animation is on the sheet
cats/<id>/sheet_source.png    the illustrated sprite sheet
cats/<id>/frames/             transparent frames cut by slice_sheet.py
slice_sheet.py                cuts a sheet into frames
catpet/brain.py               behaviour / state machine (shared by both platforms)
catpet/sprites.py             finds cats, loads frames, remembers your choice
catpet/linux_app.py           Wayland frontend (GTK4 layer-shell overlay)
catpet/tk_app.py              Windows + macOS frontend (Tkinter transparent window)
packaging/                    Windows + macOS build scripts, icon
```
