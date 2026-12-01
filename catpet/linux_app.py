"""Linux (Wayland) frontend: GTK4 + gtk4-layer-shell.

A transparent, full-screen overlay surface that only accepts input on the cat,
so clicks everywhere else pass through to your windows. Works on wlroots-style
compositors (niri, Sway, Hyprland, river...) and KDE Plasma.
"""
import ctypes.util
import os
import sys
import time


def _ensure_layer_shell_preloaded():
    """gtk4-layer-shell must be loaded before libwayland-client, so re-exec with LD_PRELOAD."""
    if os.environ.get("CATPET_PRELOADED"):
        return
    lib = ctypes.util.find_library("gtk4-layer-shell")
    if not lib:
        sys.exit(
            "catpet: gtk4-layer-shell is not installed.\n"
            "  Ubuntu/Debian: sudo apt install gir1.2-gtk4layershell-1.0\n"
            "  Arch:          sudo pacman -S gtk4-layer-shell\n"
            "  Fedora:        sudo dnf install gtk4-layer-shell"
        )
    env = dict(os.environ)
    env["LD_PRELOAD"] = (lib + " " + env.get("LD_PRELOAD", "")).strip()
    env["CATPET_PRELOADED"] = "1"
    os.execve(sys.executable, [sys.executable] + sys.orig_argv[1:], env)


def run(cat_id, scale):
    _ensure_layer_shell_preloaded()

    import cairo
    import gi
    gi.require_version("Gtk", "4.0")
    gi.require_version("Gdk", "4.0")
    try:
        gi.require_version("Gtk4LayerShell", "1.0")
    except ValueError:
        sys.exit("catpet: missing gtk4-layer-shell GObject bindings.\n"
                 "  Ubuntu/Debian: sudo apt install gir1.2-gtk4layershell-1.0")
    try:
        import gi._gi_cairo  # noqa: F401  (pygobject <-> pycairo bridge)
    except ImportError:
        sys.exit("catpet: missing the PyGObject cairo bridge.\n"
                 "  Ubuntu/Debian: sudo apt install python3-gi-cairo\n"
                 "  Arch:          sudo pacman -S python-gobject python-cairo")
    from gi.repository import Gdk, Gio, GLib, Gtk
    from gi.repository import Gtk4LayerShell as LayerShell

    from . import sprites
    from .brain import Pet

    if not LayerShell.is_supported():
        sys.exit("catpet: this compositor does not support the layer-shell protocol "
                 "(GNOME doesn't). Use niri, Sway, Hyprland, river, KDE Plasma...")

    # cairo surfaces for the current cat's frames, keyed by image id (cleared on cat swap)
    surfaces = {}

    def to_surface(img):
        data = bytearray(img.convert("RGBa").tobytes("raw", "BGRa"))
        stride = cairo.ImageSurface.format_stride_for_width(cairo.FORMAT_ARGB32, img.width)
        assert stride == img.width * 4
        return cairo.ImageSurface.create_for_data(data, cairo.FORMAT_ARGB32, img.width, img.height, stride)

    def surface_for(img):
        s = surfaces.get(id(img))
        if s is None:
            s = surfaces[id(img)] = to_surface(img)
        return s

    state = {"cat": cat_id, "frames": sprites.load(cat_id, scale)}

    class CatApp(Gtk.Application):
        def __init__(self):
            super().__init__(application_id="io.github.catpet.Desktop")
            self.pet = None
            self.last = time.monotonic()
            self.drag_start = None
            self.dragging = False
            self.last_region = None

        def do_activate(self):
            win = Gtk.ApplicationWindow(application=self)
            win.set_decorated(False)
            LayerShell.init_for_window(win)
            LayerShell.set_namespace(win, "catpet")
            LayerShell.set_layer(win, LayerShell.Layer.TOP)
            for edge in (LayerShell.Edge.LEFT, LayerShell.Edge.RIGHT,
                         LayerShell.Edge.TOP, LayerShell.Edge.BOTTOM):
                LayerShell.set_anchor(win, edge, True)
            LayerShell.set_exclusive_zone(win, 0)        # stay clear of panels/bars
            LayerShell.set_keyboard_mode(win, LayerShell.KeyboardMode.ON_DEMAND)

            css = Gtk.CssProvider()
            css.load_from_string("window, window.background { background: transparent; }")
            Gtk.StyleContext.add_provider_for_display(
                Gdk.Display.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

            self.area = Gtk.DrawingArea()
            self.area.set_draw_func(self.on_draw)
            win.set_child(self.area)
            self.win = win

            drag = Gtk.GestureDrag(button=1)
            drag.connect("drag-begin", self.on_drag_begin)
            drag.connect("drag-update", self.on_drag_update)
            drag.connect("drag-end", self.on_drag_end)
            self.area.add_controller(drag)

            menu_click = Gtk.GestureClick(button=3)
            menu_click.connect("pressed", self.on_menu)
            self.area.add_controller(menu_click)

            self.build_menu()
            win.present()
            GLib.timeout_add(16, self.tick)

        # ---------------------------------------------------------- menu
        def build_menu(self):
            menu = Gio.Menu()
            cats = sprites.list_cats()
            if len(cats) > 1:
                cat_act = Gio.SimpleAction.new_stateful(
                    "cat", GLib.VariantType.new("s"), GLib.Variant.new_string(state["cat"]))
                cat_act.connect("change-state", self.on_cat_change)
                self.add_action(cat_act)
                cat_menu = Gio.Menu()
                for cid, name in cats:
                    cat_menu.append(name, f"app.cat::{cid}")
                menu.append_submenu("Cat", cat_menu)
            acts = Gio.Menu()
            for label, name in (("Walk", "walk"), ("Run", "run"), ("Sit", "sit"), ("Play", "play"),
                                ("Jump", "jump"), ("Stretch", "stretch"), ("Sleep", "sleep")):
                act = Gio.SimpleAction.new(name, None)
                act.connect("activate", lambda _a, _p, n=name: self.pet and self.pet.command(n))
                self.add_action(act)
                acts.append(label, "app." + name)
            menu.append_section(None, acts)
            quit_sec = Gio.Menu()
            q = Gio.SimpleAction.new("quit", None)
            q.connect("activate", lambda *_: self.quit())
            self.add_action(q)
            quit_sec.append("Quit", "app.quit")
            menu.append_section(None, quit_sec)
            self.popover = Gtk.PopoverMenu.new_from_model(menu)
            self.popover.set_parent(self.area)
            self.popover.set_has_arrow(False)

        def on_cat_change(self, action, value):
            cid = value.get_string()
            if cid == state["cat"]:
                return
            action.set_state(value)
            state["frames"] = sprites.load(cid, scale)
            state["cat"] = cid
            if self.pet:
                self.pet.swap(state["frames"])
            surfaces.clear()
            sprites.save_settings(cat=cid)

        def on_menu(self, gesture, n, x, y):
            if not self.pet or not self.pet.hit(x, y):
                return
            r = Gdk.Rectangle()
            r.x, r.y, r.width, r.height = int(x), int(y), 1, 1
            self.popover.set_pointing_to(r)
            self.popover.popup()

        # ---------------------------------------------------------- drag
        def on_drag_begin(self, g, x, y):
            if not self.pet or not self.pet.hit(x, y):
                g.set_state(Gtk.EventSequenceState.DENIED)
                return
            self.drag_start = (x, y)
            self.dragging = False

        def on_drag_update(self, g, dx, dy):
            if not self.drag_start:
                return
            x, y = self.drag_start[0] + dx, self.drag_start[1] + dy
            if not self.dragging and dx * dx + dy * dy > 36:
                self.dragging = True
                self.pet.grab(*self.drag_start)
            if self.dragging:
                self.pet.drag_to(x, y)

        def on_drag_end(self, g, dx, dy):
            if not self.drag_start:
                return
            if self.dragging:
                self.pet.release()
            else:
                self.pet.poke()
            self.drag_start = None
            self.dragging = False

        # ---------------------------------------------------------- loop
        def tick(self):
            w, h = self.area.get_width(), self.area.get_height()
            if w > 0 and h > 0:
                if self.pet is None:
                    self.pet = Pet(state["frames"], w, h, scale)
                self.pet.resize(w, h)
                now = time.monotonic()
                self.pet.update(now - self.last)
                self.last = now
                self.update_input_region()
                self.area.queue_draw()
            return True

        def update_input_region(self):
            surface = self.win.get_surface()
            if not surface:
                return
            if self.dragging or self.popover.get_visible():
                rect = (0, 0, self.area.get_width(), self.area.get_height())
            else:
                rect = tuple(int(v) for v in self.pet.hit_rect())
            if rect != self.last_region:
                self.last_region = rect
                surface.set_input_region(cairo.Region(cairo.RectangleInt(*rect)))

        def on_draw(self, area, cr, w, h):
            if not self.pet:
                return
            img, left, top, _flipped, _f = self.pet.draw_info()
            cr.set_source_surface(surface_for(img), left, top)
            cr.paint()

    app = CatApp()
    app.run([])
