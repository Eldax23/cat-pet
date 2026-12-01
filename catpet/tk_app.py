"""Windows + macOS frontend: a borderless, always-on-top Tk window that moves with the cat.

Windows: colour-key transparency. Pixels in the key colour are invisible *and*
         click-through, so only the cat catches the mouse.
macOS:   a real transparent window ("systemTransparent"); fully transparent
         pixels let clicks through.
"""
import sys
import time
import tkinter as tk

from PIL import Image, ImageTk

from . import sprites
from .brain import Pet

MAC = sys.platform == "darwin"
KEY = (255, 0, 254)
KEY_HEX = "#ff00fe"
BG = "systemTransparent" if MAC else KEY_HEX


def _mac_work_area():
    """NSScreen.mainScreen.visibleFrame (excludes menu bar + Dock), top-left origin."""
    import ctypes
    import ctypes.util
    import platform

    objc = ctypes.cdll.LoadLibrary(ctypes.util.find_library("objc"))
    ctypes.cdll.LoadLibrary(ctypes.util.find_library("AppKit"))
    objc.objc_getClass.restype = ctypes.c_void_p
    objc.objc_getClass.argtypes = [ctypes.c_char_p]
    objc.sel_registerName.restype = ctypes.c_void_p
    objc.sel_registerName.argtypes = [ctypes.c_char_p]

    class NSRect(ctypes.Structure):
        _fields_ = [("x", ctypes.c_double), ("y", ctypes.c_double),
                    ("w", ctypes.c_double), ("h", ctypes.c_double)]

    send_id = ctypes.CFUNCTYPE(ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)(
        ctypes.cast(objc.objc_msgSend, ctypes.c_void_p).value)
    # big structs come back via objc_msgSend_stret on Intel, plain objc_msgSend on Apple Silicon
    fn = objc.objc_msgSend if platform.machine() == "arm64" else objc.objc_msgSend_stret
    send_rect = ctypes.CFUNCTYPE(NSRect, ctypes.c_void_p, ctypes.c_void_p)(
        ctypes.cast(fn, ctypes.c_void_p).value)

    screen = send_id(objc.objc_getClass(b"NSScreen"), objc.sel_registerName(b"mainScreen"))
    full = send_rect(screen, objc.sel_registerName(b"frame"))
    vis = send_rect(screen, objc.sel_registerName(b"visibleFrame"))
    if vis.w <= 0 or vis.h <= 0:
        raise ValueError("empty visibleFrame")
    return (round(vis.x - full.x), round(full.h - (vis.y + vis.h)), round(vis.w), round(vis.h))


def work_area(root):
    """Usable desktop rectangle (excludes the taskbar) as (x, y, w, h)."""
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes
        rect = wintypes.RECT()
        ctypes.windll.user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(rect), 0)  # SPI_GETWORKAREA
        return rect.left, rect.top, rect.right - rect.left, rect.bottom - rect.top
    if MAC:
        try:
            return _mac_work_area()
        except Exception:
            # fallback: assume a bottom Dock of ~80pt and a 25pt menu bar
            return 0, 25, root.winfo_screenwidth(), root.winfo_screenheight() - 105
    return 0, 0, root.winfo_screenwidth(), root.winfo_screenheight()


def run(cat_id, scale):
    hard = not MAC          # colour-key needs 0/255 alpha; macOS blends real alpha
    frames = sprites.load(cat_id, scale, hard_alpha=hard)

    root = tk.Tk()
    root.title("Cat Pet")
    root.overrideredirect(True)          # no border, no taskbar button
    root.attributes("-topmost", True)
    if MAC:
        root.attributes("-transparent", True)
    root.config(bg=BG)
    if sys.platform == "win32":
        root.attributes("-transparentcolor", KEY_HEX)

    # one fixed-size window big enough for every frame; the cat is drawn bottom-centre
    def window_size(fr):
        return (max(f.image.width for a in fr.values() for f in a),
                max(f.image.height for a in fr.values() for f in a))

    cw, ch = window_size(frames)
    canvas = tk.Canvas(root, width=cw, height=ch, bg=BG, highlightthickness=0, bd=0)
    canvas.pack()

    photos = {}

    def photo(img):
        p = photos.get(id(img))
        if p is None:
            if MAC:
                p = ImageTk.PhotoImage(img)
            else:
                bg = Image.new("RGB", img.size, KEY)
                bg.paste(img, mask=img.split()[3])
                p = ImageTk.PhotoImage(bg)
            photos[id(img)] = p
        return p

    ax, ay, aw, ah = work_area(root)
    pet = Pet(frames, aw, ah, scale)
    item = canvas.create_image(cw // 2, ch, anchor="s")
    state = {"last": time.monotonic(), "geom": None, "img": None,
             "press": None, "dragging": False, "topmost_t": 0.0}

    def tick():
        nonlocal ax, ay, aw, ah, cw, ch
        now = time.monotonic()
        dt, state["last"] = now - state["last"], now
        state["topmost_t"] += dt
        if state["topmost_t"] > 3:       # re-assert periodically; some apps steal topmost
            state["topmost_t"] = 0
            ax, ay, aw, ah = work_area(root)
            pet.resize(aw, ah)
            root.attributes("-topmost", True)
        pet.update(dt)
        img, left, top, _flipped, _f = pet.draw_info()
        if img is not state["img"]:
            state["img"] = img
            canvas.itemconfig(item, image=photo(img))
        # window bottom-centre == pet feet
        gx = ax + round(pet.x) - cw // 2
        gy = ay + round(pet.y) - ch
        geom = f"{cw}x{ch}+{gx}+{gy}"
        if geom != state["geom"]:
            state["geom"] = geom
            root.geometry(geom)
        root.after(16, tick)

    # ---- mouse --------------------------------------------------------------
    def to_area(e):
        return e.x_root - ax, e.y_root - ay

    def on_press(e):
        state["press"] = to_area(e)
        state["dragging"] = False

    def on_motion(e):
        if not state["press"]:
            return
        x, y = to_area(e)
        px, py = state["press"]
        if not state["dragging"] and (x - px) ** 2 + (y - py) ** 2 > 36:
            state["dragging"] = True
            pet.grab(px, py)
        if state["dragging"]:
            pet.drag_to(x, y)

    def on_release(e):
        if state["press"] is None:
            return
        if state["dragging"]:
            pet.release()
        else:
            pet.poke()
        state["press"] = None
        state["dragging"] = False

    menu = tk.Menu(root, tearoff=0)

    cats = sprites.list_cats()
    if len(cats) > 1:
        chosen = tk.StringVar(value=cat_id)

        def switch_cat():
            nonlocal frames, cw, ch
            cid = chosen.get()
            frames = sprites.load(cid, scale, hard_alpha=hard)
            photos.clear()
            state["img"] = None
            cw, ch = window_size(frames)
            canvas.config(width=cw, height=ch)
            canvas.coords(item, cw // 2, ch)
            pet.swap(frames)
            sprites.save_settings(cat=cid)

        cat_menu = tk.Menu(menu, tearoff=0)
        for cid, name in cats:
            cat_menu.add_radiobutton(label=name, value=cid, variable=chosen, command=switch_cat)
        menu.add_cascade(label="Cat", menu=cat_menu)
        menu.add_separator()
    for label, name in (("Walk", "walk"), ("Run", "run"), ("Sit", "sit"), ("Play", "play"),
                        ("Jump", "jump"), ("Stretch", "stretch"), ("Sleep", "sleep")):
        menu.add_command(label=label, command=lambda n=name: pet.command(n))
    menu.add_separator()
    menu.add_command(label="Quit", command=root.destroy)

    def on_menu(e):
        try:
            menu.tk_popup(e.x_root, e.y_root)
        finally:
            menu.grab_release()

    canvas.bind("<ButtonPress-1>", on_press)
    canvas.bind("<B1-Motion>", on_motion)
    canvas.bind("<ButtonRelease-1>", on_release)
    canvas.bind("<Button-3>", on_menu)
    if MAC:                              # Tk 8.6 on macOS reports right-click as button 2
        canvas.bind("<Button-2>", on_menu)

    tick()
    root.mainloop()
