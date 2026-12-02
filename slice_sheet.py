"""Cut a cat's illustrated sprite sheet into clean, transparent frames.

Usage:  python3 slice_sheet.py            # every cat in cats/
        python3 slice_sheet.py white      # just cats/white

Input : cats/<id>/cat.json + the sheet image it names
        (frames on a plain/gradient background, dark outlines, optional section labels)
Output: cats/<id>/frames/<anim>_<n>.png + cats/<id>/frames/sprites.json

cat.json:
  sections  animation -> [x0, y0, x1, y1] box on the sheet (one row of frames each)
  labels    boxes of title text to ignore
  frames    optional animation -> frame count; rows whose sprites touch are cut into that many
  slice     optional settings. "method" picks how sprites are separated from the background:
              "outline" (default): sprites with dark ink outlines. Settings: bg_min/bg_max
                  (background luminance range), outline (luminance below = ink),
                  gap (px of outline gaps to close)
              "texture": soft/fluffy sprites without outlines on a smooth background.
                  Settings: threshold (detail strength that counts as sprite), close,
                  open (removes bridges thinner than this), erode (trims the halo)
Required animations: idle sit walk run sleep jump play stretch
"""
import json, os, sys
from collections import deque
from PIL import Image, ImageChops, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
CATS = os.path.join(HERE, "cats")
REQUIRED = ["idle", "sit", "walk", "run", "sleep", "jump", "play", "stretch"]

im = px = lum = None
LO, HI, OUTLINE, GAP = 85, 214, 110, 2
LABELS = []
METHOD = "outline"
TEX_MASK = None   # bytes, 255 = sprite (texture method)


def texture_mask(img, sl):
    """Mask of everything with fine detail (fur, eyes) on a smooth background, holes filled."""
    L = img.convert("L")
    tex = ImageChops.difference(L, L.filter(ImageFilter.GaussianBlur(2))).filter(ImageFilter.GaussianBlur(2))
    t = sl.get("threshold", 4)
    m = tex.point(lambda v: 255 if v >= t else 0)
    c = sl.get("close", 7)
    m = m.filter(ImageFilter.MaxFilter(c)).filter(ImageFilter.MinFilter(c))
    W, H = m.size
    d = m.tobytes()
    seen = bytearray(W * H)
    q = deque()
    for x in range(W):
        q.append(x); q.append((H - 1) * W + x)
    for y in range(H):
        q.append(y * W); q.append(y * W + W - 1)
    while q:
        i = q.popleft()
        if seen[i] or d[i]:
            continue
        seen[i] = 1
        x = i % W
        if x > 0: q.append(i - 1)
        if x < W - 1: q.append(i + 1)
        if i >= W: q.append(i - W)
        if i < W * (H - 1): q.append(i + W)
    m = Image.frombytes("L", (W, H), bytes(0 if v else 255 for v in seen))
    o = sl.get("open", 7)
    m = m.filter(ImageFilter.MinFilter(o)).filter(ImageFilter.MaxFilter(o))
    e = sl.get("erode", 5)
    if e > 1:
        m = m.filter(ImageFilter.MinFilter(e))
    return m.tobytes()


def load_sheet(path, cfg):
    global im, px, lum, LO, HI, OUTLINE, GAP, LABELS, METHOD, TEX_MASK
    im = Image.open(path).convert("RGBA")
    W, H = im.size
    px = im.load()
    sl = cfg.get("slice", {})
    METHOD = sl.get("method", "outline")
    if METHOD == "texture":
        TEX_MASK = texture_mask(im, sl)
    lum = [[0] * W for _ in range(H)]
    for y in range(H):
        row = lum[y]
        for x in range(W):
            r, g, b, _ = px[x, y]
            row[x] = (r * 299 + g * 587 + b * 114) // 1000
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
    w, h = x1 - x0, y1 - y0
    if METHOD == "texture":
        IW = im.size[0]
        fg = bytearray(1 if TEX_MASK[(y + y0) * IW + x + x0] else 0 for y in range(h) for x in range(w))
    else:
        fg = outline_fg(x0, y0, x1, y1)
    return components(fg, x0, y0, w, h)


def outline_fg(x0, y0, x1, y1):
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
    return fg


def components(fg, x0, y0, w, h):
    """8-connected components of a section mask."""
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


def _blobs(pts, w):
    """8-connected blobs of a pixel list (section indices)."""
    left = set(pts)
    out = []
    while left:
        start = left.pop()
        stack, blob = [start], [start]
        while stack:
            i = stack.pop()
            x = i % w
            for d in (-w - 1, -w, -w + 1, -1, 1, w - 1, w, w + 1):
                j = i + d
                if j in left and abs(j % w - x) <= 1:
                    left.remove(j); stack.append(j); blob.append(j)
        out.append(blob)
    return out


def _seam(fg, w, h, cut, band):
    """Top-to-bottom path near column `cut` crossing as little sprite as possible. Returns x per row."""
    lo, hi = max(1, cut - band), min(w - 1, cut + band)
    xs = range(lo, hi + 1)
    INF = float("inf")
    cost = {x: fg[x] * 20 + abs(x - cut) * 0.02 for x in xs}
    back = []
    for y in range(1, h):
        new, bk = {}, {}
        for x in xs:
            best, arg = INF, x
            for dx in (-1, 0, 1):
                v = cost.get(x + dx, INF) + (0.3 if dx else 0)
                if v < best:
                    best, arg = v, x + dx
            new[x] = best + fg[y * w + x] * 20 + abs(x - cut) * 0.02
            bk[x] = arg
        cost = new
        back.append(bk)
    x = min(cost, key=cost.get)
    path = [x]
    for bk in reversed(back):
        x = bk[x]
        path.append(x)
    path.reverse()
    return path


def split_by_count(comps, x0, y0, w, n):
    """Split a row of sprites into exactly n frames at the n-1 columns with the least sprite in them.

    Used when neighbouring sprites touch on the sheet and connectivity alone can't separate them.
    """
    prof = [0] * w
    for c in comps:
        for i in c["pts"]:
            prof[i % w] += 1
    occ = [x for x in range(w) if prof[x]]
    lo, hi = occ[0], occ[-1]
    minw = max(1, int(0.55 * (hi - lo) / n))
    # smooth a little so a single thin column of fur doesn't look like a gap
    sm = [sum(prof[max(0, x - 2):x + 3]) for x in range(w)]
    INF = float("inf")
    # dp[k][x]: best cost with the k-th cut (1-based) at column x
    dp = [[INF] * w for _ in range(n)]
    back = [[-1] * w for _ in range(n)]
    for x in range(lo + minw, hi - minw + 1):
        dp[1][x] = sm[x]
    for k in range(2, n):
        best, arg = INF, -1
        for x in range(lo + minw, hi - minw + 1):
            j = x - minw
            if j >= 0 and dp[k - 1][j] < best:
                best, arg = dp[k - 1][j], j
            if best < INF:
                dp[k][x] = best + sm[x]
                back[k][x] = arg
    cand = [x for x in range(lo, hi - minw + 1) if dp[n - 1][x] < INF]
    x = min(cand, key=lambda c: dp[n - 1][c])
    cuts = []
    for k in range(n - 1, 0, -1):
        cuts.append(x)
        x = back[k][x]
    cuts.sort()
    # turn each straight cut into a seam that can curve around tails/paws (min fur crossed)
    h = max(i // w for c in comps for i in c["pts"]) + 1
    fg = bytearray(w * h)
    for c in comps:
        for i in c["pts"]:
            fg[i] = 1
    seams = [_seam(fg, w, h, cut, band=max(6, minw // 3)) for cut in cuts]

    def piece_of(i):
        x, y = i % w, i // w
        return sum(1 for sm_ in seams if x >= sm_[y])

    pieces = [[] for _ in range(n)]
    for c in comps:
        seg = {}
        for i in c["pts"]:
            seg.setdefault(piece_of(i), []).append(i)
        main = max(seg, key=lambda k: len(seg[k]))
        for k, pts in seg.items():
            # a cut that only clips a small piece (e.g. a neighbour's tail tip) gives it back
            pieces[main if len(pts) < 0.15 * len(c["pts"]) else k].extend(pts)
    # inside each frame, small detached blobs that touch a cut belong to the neighbour across it
    for k in range(n):
        blobs = _blobs(pieces[k], w)
        if len(blobs) < 2:
            continue
        keep = max(blobs, key=len)
        for bl in blobs:
            if bl is keep or len(bl) >= 0.15 * len(pieces[k]):
                continue
            # which seam is it pressed against?
            dl = min(i % w - seams[k - 1][i // w] for i in bl) if k > 0 else 1 << 30
            dr = min(seams[k][i // w] - i % w for i in bl) if k < n - 1 else 1 << 30
            if min(dl, dr) > 3:
                continue
            dest = k - 1 if dl <= dr else k + 1
            gone = set(bl)
            pieces[k] = [i for i in pieces[k] if i not in gone]
            pieces[dest].extend(bl)
    groups = []
    for pts in pieces:
        if not pts:
            continue
        xs = [i % w for i in pts]; ys = [i // w for i in pts]
        groups.append([{"pts": pts, "bbox": [min(xs) + x0, min(ys) + y0, max(xs) + x0 + 1, max(ys) + y0 + 1]}])
    return groups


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
        want = cfg.get("frames", {}).get(name)
        if want and len(big) != want:
            # sprites touch on the sheet: cut the row into the expected number of frames
            groups = split_by_count(big + small, x0, y0, w, want)
            small = []
        else:
            groups = [[c] for c in big]
        # attach props (yarn, zzz, sparkles) to the nearest cat horizontally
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
