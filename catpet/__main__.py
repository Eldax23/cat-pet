import argparse
import os
import sys


def main():
    ap = argparse.ArgumentParser(prog="catpet", description="A little pixel-art cat that lives on your desktop.")
    ap.add_argument("--cat", help="which cat to show (folder name in cats/); default: the last one you picked")
    ap.add_argument("--list", action="store_true", help="list available cats and exit")
    ap.add_argument("--scale", type=float, default=0.7, help="sprite size multiplier (default 0.7)")
    ap.add_argument("--backend", choices=["auto", "wayland", "tk"], default="auto",
                    help="force a frontend (default: wayland on Linux Wayland, tk elsewhere)")
    args = ap.parse_args()

    from . import sprites
    if args.list:
        for cid, name in sprites.list_cats():
            print(f"{cid:12s} {name}")
        return
    cat = sprites.pick_cat(args.cat)
    sprites.save_settings(cat=cat)

    backend = args.backend
    if backend == "auto":
        on_wayland = sys.platform.startswith("linux") and os.environ.get("WAYLAND_DISPLAY")
        backend = "wayland" if on_wayland else "tk"

    if backend == "wayland":
        from .linux_app import run
    else:
        from .windows_app import run
    run(cat, args.scale)


if __name__ == "__main__":
    main()
