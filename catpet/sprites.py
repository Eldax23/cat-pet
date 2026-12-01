"""Load the sliced sprite frames (assets/) and prepare scaled / mirrored copies."""
import json
import os
import sys

from PIL import Image, ImageOps


def asset_dir():
    # PyInstaller unpacks bundled data into sys._MEIPASS
    base = getattr(sys, "_MEIPASS", None) or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, "assets")


class Frame:
    __slots__ = ("image", "flipped", "bbox", "bbox_flipped")

    def __init__(self, image):
        self.image = image
        self.flipped = ImageOps.mirror(image)
        self.bbox = image.getbbox() or (0, 0, image.width, image.height)
        self.bbox_flipped = self.flipped.getbbox() or (0, 0, image.width, image.height)


def load(scale=0.7, hard_alpha=False):
    """Return {anim_name: [Frame, ...]}.

    hard_alpha: snap alpha to 0/255 (needed for colour-key transparency on Windows).
    """
    d = asset_dir()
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
