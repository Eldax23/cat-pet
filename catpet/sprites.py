"""Find the cats in cats/, load one cat's frames, remember which cat was chosen."""
import json
import os
import sys

from PIL import Image, ImageOps

DEFAULT_CAT = "sokar"


def base_dir():
    # PyInstaller unpacks bundled data into sys._MEIPASS
    return getattr(sys, "_MEIPASS", None) or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def cats_dir():
    return os.path.join(base_dir(), "cats")


def list_cats():
    """[(id, display name), ...] for every cat that has sliced frames."""
    out = []
    root = cats_dir()
    for cid in sorted(os.listdir(root)):
        d = os.path.join(root, cid)
        if not os.path.isfile(os.path.join(d, "frames", "sprites.json")):
            continue
        name = cid
        try:
            with open(os.path.join(d, "cat.json")) as f:
                name = json.load(f).get("name", cid)
        except OSError:
            pass
        out.append((cid, name))
    return out


class Frame:
    __slots__ = ("image", "flipped", "bbox", "bbox_flipped")

    def __init__(self, image):
        self.image = image
        self.flipped = ImageOps.mirror(image)
        self.bbox = image.getbbox() or (0, 0, image.width, image.height)
        self.bbox_flipped = self.flipped.getbbox() or (0, 0, image.width, image.height)


def load(cat_id, scale=0.7, hard_alpha=False):
    """Return {anim_name: [Frame, ...]} for one cat.

    hard_alpha: snap alpha to 0/255 (needed for colour-key transparency on Windows).
    """
    d = os.path.join(cats_dir(), cat_id, "frames")
    with open(os.path.join(d, "sprites.json")) as f:
        meta = json.load(f)["animations"]
    anims = {}
    for name, a in meta.items():
        frames = []
        for fn in a["frames"]:
            im = Image.open(os.path.join(d, fn)).convert("RGBA")
            if scale != 1:
                size = (max(1, round(im.width * scale)), max(1, round(im.height * scale)))
                im = im.resize(size, Image.LANCZOS)
            if hard_alpha:
                r, g, b, al = im.split()
                al = al.point(lambda v: 255 if v >= 128 else 0)
                im = Image.merge("RGBA", (r, g, b, al))
            frames.append(Frame(im))
        anims[name] = frames
    return anims


# ------------------------------------------------------------------ settings
def _settings_path():
    if sys.platform == "win32":
        root = os.environ.get("APPDATA") or os.path.expanduser("~")
    else:
        root = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    return os.path.join(root, "catpet", "settings.json")


def load_settings():
    try:
        with open(_settings_path()) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save_settings(**changes):
    s = load_settings()
    s.update(changes)
    path = _settings_path()
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            json.dump(s, f, indent=2)
    except OSError:
        pass


def pick_cat(requested=None):
    """CLI choice > last used > sokar > first available."""
    ids = [c for c, _ in list_cats()]
    if not ids:
        sys.exit("catpet: no cats found in cats/ (run slice_sheet.py first)")
    for cid in (requested, load_settings().get("cat"), DEFAULT_CAT):
        if cid and cid in ids:
            return cid
    if requested:
        sys.exit(f"catpet: unknown cat '{requested}'. Available: {', '.join(ids)}")
    return ids[0]
