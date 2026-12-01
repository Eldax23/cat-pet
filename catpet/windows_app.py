"""Windows frontend: a borderless, always-on-top Tk window with colour-key transparency.

Pixels painted in the key colour are invisible *and* click-through, so only the
cat itself catches the mouse. Also works on X11 Linux/macOS-ish setups, but it's
built and tested for Windows.
"""
import sys
import time
import tkinter as tk

from PIL import Image, ImageTk

from . import sprites
from .brain import Pet

KEY = (255, 0, 254)
KEY_HEX = "#ff00fe"


def work_area(root):
    """Usable desktop rectangle (excludes the taskbar) as (x, y, w, h)."""
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes
        rect = wintypes.RECT()
        ctypes.windll.user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(rect), 0)  # SPI_GETWORKAREA
        return rect.left, rect.top, rect.right - rect.left, rect.bottom - rect.top
    return 0, 0, root.winfo_screenwidth(), root.winfo_screenheight()


def run(cat_id, scale):
    frames = sprites.load(cat_id, scale, hard_alpha=True)

    root = tk.Tk()
    root.title("Cat Pet")
    root.overrideredirect(True)          # no border, no taskbar button
    root.attributes("-topmost", True)
    root.config(bg=KEY_HEX)
    if sys.platform == "win32":
        root.attributes("-transparentcolor", KEY_HEX)

    # one fixed-size window big enough for every frame; the cat is drawn bottom-centre
    def window_size(fr):
        return (max(f.image.width for a in fr.values() for f in a),
                max(f.image.height for a in fr.values() for f in a))

    cw, ch = window_size(frames)
    canvas = tk.Canvas(root, width=cw, height=ch, bg=KEY_HEX, highlightthickness=0, bd=0)
    canvas.pack()

    photos = {}

    def photo(img):
        p = photos.get(id(img))
        if p is None:
            bg = Image.new("RGB", img.size, KEY)
            bg.paste(img, mask=img.split()[3])
            p = photos[id(img)] = ImageTk.PhotoImage(bg)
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
            frames = sprites.load(cid, scale, hard_alpha=True)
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

    tick()
    root.mainloop()
