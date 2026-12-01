"""Cut a cat's illustrated sprite sheet into clean, transparent frames.

Usage:  python3 slice_sheet.py            # every cat in cats/
        python3 slice_sheet.py white      # just cats/white

Input : cats/<id>/cat.json + the sheet image it names
        (frames on a plain/gradient background, dark outlines, optional section labels)
Output: cats/<id>/frames/<anim>_<n>.png + cats/<id>/frames/sprites.json

cat.json:
  sections  animation -> [x0, y0, x1, y1] box on the sheet (one row of frames each)
  labels    boxes of title text to ignore
  slice     optional thresholds: bg_min/bg_max (background luminance range),
            outline (luminance below = ink), gap (px of outline gaps to close)
Required animations: idle sit walk run sleep jump play stretch
"""
import json, os, sys
from collections import deque
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
CATS = os.path.join(HERE, "cats")
REQUIRED = ["idle", "sit", "walk", "run", "sleep", "jump", "play", "stretch"]

im = px = lum = None
LO, HI, OUTLINE, GAP = 85, 214, 110, 2
LABELS = []


def load_sheet(path, cfg):
    global im, px, lum, LO, HI, OUTLINE, GAP, LABELS
    im = Image.open(path).convert("RGBA")
    W, H = im.size
    px = im.load()
    lum = [[0] * W for _ in range(H)]
    for y in range(H):
        row = lum[y]
        for x in range(W):
            r, g, b, _ = px[x, y]
            row[x] = (r * 299 + g * 587 + b * 114) // 1000
    sl = cfg.get("slice", {})
    LO, HI = sl.get("bg_min", 85), sl.get("bg_max", 214)
    OUTLINE, GAP = sl.get("outline", 110), sl.get("gap", 2)
    LABELS = [tuple(b) for b in cfg.get("labels", [])]


def is_bg(x, y):
    return LO <= lum[y][x] <= HI


def dilate(mask, w, h, r):
    """Square max-filter (separable) on a bytearray mask."""
    tmp = bytearray(w * h)
    for y in range(h):
        row = y * w
        for x in range(w):
            if mask[row + x]:
                for k in range(max(0, x - r), min(w, x + r + 1)):
                    tmp[row + k] = 1
    out = bytearray(w * h)
    for y in range(h):
        row = y * w
        for x in range(w):
            if tmp[row + x]:
                for k in range(max(0, y - r), min(h, y + r + 1)):
                    out[k * w + x] = 1
    return out


def segment(x0, y0, x1, y1):
    """Close outline gaps, flood background from the border; unreached = sprite."""
    w, h = x1 - x0, y1 - y0
    dark = bytearray(1 if lum[y + y0][x + x0] < OUTLINE else 0 for y in range(h) for x in range(w))
    wall = dilate(dark, w, h, GAP)
    seen = bytearray(w * h)
    q = deque()
    for x in range(w):
        q.append((x, 0)); q.append((x, h - 1))
    for y in range(h):
        q.append((0, y)); q.append((w - 1, y))
    while q:
        x, y = q.popleft()
        i = y * w + x
        if seen[i] or wall[i]:
            continue
        seen[i] = 1
        if x > 0: q.append((x - 1, y))
        if x < w - 1: q.append((x + 1, y))
        if y > 0: q.append((x, y - 1))
        if y < h - 1: q.append((x, y + 1))
    fg = bytearray(0 if s_ else 1 for s_ in seen)
    # peel the grey halo that the thickened wall left around each sprite
    for _ in range(GAP + 1):
        kill = []
        for y in range(h):
            for x in range(w):
                i = y * w + x
                if not fg[i] or dark[i]:
                    continue
                if not is_bg(x + x0, y + y0):
                    continue
                for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
                    if nx < 0 or ny < 0 or nx >= w or ny >= h or not fg[ny * w + nx]:
                        kill.append(i); break
        for i in kill:
            fg[i] = 0
    # connected components (8-conn)
    lab = [0] * (w * h)
    comps = []
    for start in range(w * h):
        if not fg[start] or lab[start]:
            continue
        cid = len(comps) + 1
        stack = [start]; lab[start] = cid
        pts = []
        while stack:
            i = stack.pop(); pts.append(i)
            cx, cy = i % w, i // w
            for dy in (-1, 0, 1):
                ny = cy + dy
                if ny < 0 or ny >= h: continue
                for dx in (-1, 0, 1):
                    nx = cx + dx
                    if 0 <= nx < w:
                        j = ny * w + nx
                        if fg[j] and not lab[j]:
                            lab[j] = cid; stack.append(j)
        xs = [i % w for i in pts]; ys = [i // w for i in pts]
        comps.append({"pts": pts, "bbox": [min(xs) + x0, min(ys) + y0, max(xs) + x0 + 1, max(ys) + y0 + 1]})
    return comps


def slice_cat(cat_id):
    cat_dir = os.path.join(CATS, cat_id)
    with open(os.path.join(cat_dir, "cat.json")) as f:
        cfg = json.load(f)
    missing = [a for a in REQUIRED if a not in cfg["sections"]]
    if missing:
        sys.exit(f"{cat_id}: cat.json is missing sections for {missing}")
    load_sheet(os.path.join(cat_dir, cfg.get("sheet", "sheet_source.png")), cfg)
    OUT = os.path.join(cat_dir, "frames")
    print(f"== {cat_id} ({cfg.get('name', cat_id)})")
    os.makedirs(OUT, exist_ok=True)
    for f in os.listdir(OUT):
        if f.endswith(".png"):
            os.remove(os.path.join(OUT, f))
    meta = {"animations": {}}
    for name, (x0, y0, x1, y1) in cfg["sections"].items():
        w = x1 - x0
        comps = segment(x0, y0, x1, y1)
        def in_label(c):
            cx = (c["bbox"][0] + c["bbox"][2]) / 2; cy = (c["bbox"][1] + c["bbox"][3]) / 2
            return any(a <= cx <= c_ and b <= cy <= d for a, b, c_, d in LABELS)
        comps = [c for c in comps if not in_label(c)]
        big = [c for c in comps if len(c["pts"]) > 2500]
        small = [c for c in comps if 30 < len(c["pts"]) <= 2500]
        big.sort(key=lambda c: c["bbox"][0])
        # attach props (yarn, zzz, sparkles) to the nearest cat horizontally
        groups = [[c] for c in big]
        for s in small:
            scx = (s["bbox"][0] + s["bbox"][2]) / 2
            best = min(range(len(big)), key=lambda k: abs(scx - (big[k]["bbox"][0] + big[k]["bbox"][2]) / 2)
                       if not (big[k]["bbox"][0] <= scx <= big[k]["bbox"][2]) else 0)
            # prefer the cat whose right edge is just left of the prop
            cands = [k for k in range(len(big)) if big[k]["bbox"][0] < scx]
            if cands:
                best = max(cands, key=lambda k: big[k]["bbox"][0])
            groups[best].append(s)
        # union bbox per frame; common baseline for the section
        frames = []
        for g in groups:
            bx0 = min(c["bbox"][0] for c in g); by0 = min(c["bbox"][1] for c in g)
            bx1 = max(c["bbox"][2] for c in g); by1 = max(c["bbox"][3] for c in g)
            frames.append((g, [bx0, by0, bx1, by1]))
        base = max(b[3] for _, b in frames)
        fw = max(b[2] - b[0] for _, b in frames) + 8
        top = min(b[1] for _, b in frames)
        fh = base - top + 4
        names = []
        for n, (g, b) in enumerate(frames):
            cell = Image.new("RGBA", (fw, fh), (0, 0, 0, 0))
            cp = cell.load()
            ox = (fw - (b[2] - b[0])) // 2 - b[0]
            oy = fh - 2 - base
            for c in g:
                for i in c["pts"]:
                    sx, sy = i % w + x0, i // w + y0
                    cp[sx + ox, sy + oy] = px[sx, sy]
            fn = f"{name}_{n}.png"
            cell.save(os.path.join(OUT, fn))
            names.append(fn)
        meta["animations"][name] = {"frames": names, "width": fw, "height": fh}
        print(f"{name:8s} {len(names)} frames  cell {fw}x{fh}  props {len(small)}")
    with open(os.path.join(OUT, "sprites.json"), "w") as f:
        json.dump(meta, f, indent=2)


def main():
    ids = sys.argv[1:] or sorted(d for d in os.listdir(CATS) if os.path.isfile(os.path.join(CATS, d, "cat.json")))
    for cat_id in ids:
        slice_cat(cat_id)


if __name__ == "__main__":
    main()
