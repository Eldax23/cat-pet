import argparse
import os
import sys


def main():
    ap = argparse.ArgumentParser(prog="catpet", description="A little white cat that lives on your desktop.")
    ap.add_argument("--scale", type=float, default=0.7, help="sprite size multiplier (default 0.7)")
    ap.add_argument("--backend", choices=["auto", "wayland", "tk"], default="auto",
                    help="force a frontend (default: wayland on Linux Wayland, tk elsewhere)")
    args = ap.parse_args()

    backend = args.backend
    if backend == "auto":
        on_wayland = sys.platform.startswith("linux") and os.environ.get("WAYLAND_DISPLAY")
        backend = "wayland" if on_wayland else "tk"

    if backend == "wayland":
        from .linux_app import run
    else:
        from .windows_app import run
    run(args.scale)


if __name__ == "__main__":
    main()
