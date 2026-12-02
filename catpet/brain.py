"""Platform-independent behaviour for the desktop cat.

Coordinates are in the pet's "area" (the usable screen region): x = centre of
the sprite, y = bottom of the sprite (feet). The floor is the bottom of the area.
"""
import math
import random

# state -> (sprite animation, frame sequence, fps, loop_from)
# loop_from: index in the sequence to loop back to, or None to play once.
ANIMS = {
    "idle":    ("idle", [0, 0, 0, 0, 1, 0, 0, 0, 2, 0, 0, 0, 3, 4, 5], 4, 0),
    "sit":     ("sit", [0, 0, 1, 1, 2, 2, 3, 3, 4, 4, 3, 3, 2, 2, 1, 1], 3, 0),
    "sulk":    ("sit", [5], 1, 0),                       # back turned
    "walk":    ("walk", [0, 1, 2, 3, 4, 5], 8, 0),
    "run":     ("run", [0, 1, 2, 3, 4, 5, 6], 12, 0),
    "sleep":   ("sleep", [0, 1, 2, 3, 3, 4, 4, 3, 4, 4], 1.5, 3),
    "jump":    ("jump", [0, 1, 2, 3, 4], 7, None),
    "play":    ("play", [0, 1, 2, 3, 4], 6, 0),
    "stretch": ("stretch", [0, 0, 1, 1, 2, 3, 4, 4], 4, None),
    "held":    ("jump", [3], 1, 0),                      # dangling while dragged
    "fall":    ("jump", [3], 1, 0),
    "land":    ("jump", [4], 1, 0),
}

# looping motions that should play every frame the cat's sheet has (counts differ per cat)
FULL_CYCLE = {"walk", "run", "play"}

# which sprites face right natively (others are front-facing; mirroring is harmless)
GRAVITY = 2600.0


class Pet:
    def __init__(self, frames, width, floor, scale=0.7):
        self.frames = frames
        self.scale = scale
        self.width = width
        self.floor = floor
        self.x = random.uniform(width * 0.2, width * 0.8)
        self.y = -10.0              # start above the screen and drop in
        self.vx = 0.0
        self.vy = 0.0
        self.facing = 1
        self.target = self.x
        self.drag_off = (0.0, 0.0)
        self.drag_hist = []
        self.time = 0.0
        self.set_state("fall")

    # ------------------------------------------------------------------ state
    def set_state(self, name, duration=None):
        self.state = name
        self.anim, seq, self.fps, self.loop_from = ANIMS[name]
        n = len(self.frames[self.anim])
        if name in FULL_CYCLE:
            seq = list(range(n))           # use every frame this cat has
        self.seq = [min(i, n - 1) for i in seq]
        self.si = 0
        self.ft = 0.0
        self.anim_done = False
        self.state_t = 0.0
        self.duration = duration
        if name == "jump":
            self.jump_base = self.y
        if name in ("walk", "run"):
            self.facing = 1 if self.target >= self.x else -1

    def swap(self, frames):
        """Switch to another cat: the new one drops in where the old one was."""
        self.frames = frames
        self.vx = self.vy = 0.0
        self.y = -10.0
        self.set_state("fall")
        self._clamp()

    def frame(self):
        return self.frames[self.anim][self.seq[self.si]]

    def resize(self, width, floor):
        self.width, self.floor = width, floor
        if self.state not in ("held", "fall", "jump") and abs(self.y - floor) > 0.5:
            self.y = floor
        self._clamp()

    def _half_w(self):
        f = self.frame()
        return f.image.width / 2

    def _clamp(self):
        hw = self._half_w()
        self.x = min(max(self.x, hw * 0.5), self.width - hw * 0.5)

    # --------------------------------------------------------------- choosing
    def pick_next(self):
        r = random.random()
        options = [
            ("walk", 30), ("idle", 14), ("sit", 16), ("play", 9),
            ("run", 7), ("jump", 7), ("sleep", 7 + min(10, self.time / 120)),
            ("stretch", 4),
        ]
        total = sum(w for _, w in options)
        r *= total
        for name, w in options:
            r -= w
            if r <= 0:
                break
        self.start(name)

    def start(self, name):
        hw = self._half_w()
        if name in ("walk", "run"):
            lo, hi = hw, self.width - hw
            dist = random.uniform(120, 500) * self.scale * (2.2 if name == "run" else 1)
            t = self.x + random.choice((-1, 1)) * dist
            if t < lo or t > hi:
                t = self.x - (t - self.x)
            self.target = min(max(t, lo), hi)
            self.set_state(name)
        elif name == "idle":
            self.set_state("idle", random.uniform(3, 7))
        elif name == "sit":
            self.set_state("sit", random.uniform(6, 15))
        elif name == "sleep":
            self.set_state("sleep", random.uniform(25, 70))
        elif name == "play":
            self.set_state("play", random.uniform(3, 7))
        elif name == "jump":
            self.facing = random.choice((-1, 1)) if random.random() < 0.3 else self.facing
            self.set_state("jump")
        elif name == "sulk":
            self.set_state("sulk", random.uniform(2.5, 4))
        else:
            self.set_state(name)

    # ----------------------------------------------------------------- update
    def update(self, dt):
        dt = min(dt, 0.1)
        self.time += dt
        self.state_t += dt
        # advance animation
        self.ft += dt * self.fps
        while self.ft >= 1:
            self.ft -= 1
            if self.si + 1 < len(self.seq):
                self.si += 1
            elif self.loop_from is not None:
                self.si = self.loop_from
            else:
                self.anim_done = True

        s = self.state
        if s in ("walk", "run"):
            speed = (85 if s == "walk" else 260) * self.scale
            step = speed * dt
            if abs(self.target - self.x) <= step:
                self.x = self.target
                self.start("idle" if s == "walk" or random.random() < .5 else "sit")
            else:
                self.x += step * self.facing
        elif s == "jump":
            total = len(self.seq) / self.fps
            u = self.state_t / total
            air0, air1 = 0.22, 0.85        # airborne between launch and landing frames
            if air0 < u < air1:
                k = (u - air0) / (air1 - air0)
                self.y = self.jump_base - math.sin(math.pi * k) * 150 * self.scale
                self.x += self.facing * 330 * self.scale * dt
            else:
                self.y = self.jump_base
            hw = self._half_w()
            if self.x < hw or self.x > self.width - hw:
                self.facing *= -1
            self._clamp()
            if self.anim_done:
                self.y = self.floor
                self.start("idle")
        elif s == "fall":
            self.vy += GRAVITY * dt
            self.y += self.vy * dt
            self.x += self.vx * dt
            self.vx *= (1 - 0.6 * dt)
            hw = self._half_w()
            if self.x < hw or self.x > self.width - hw:
                self.vx = -self.vx * 0.5
                self._clamp()
            if self.vx:
                self.facing = 1 if self.vx > 0 else -1
            if self.y >= self.floor:
                self.y = self.floor
                self.vx = self.vy = 0
                self.set_state("land", 0.3)
        elif s == "held":
            pass
        elif s in ("stretch",):
            if self.anim_done:
                self.start("idle")
        elif self.duration is not None and self.state_t >= self.duration:
            if s == "sleep":
                self.start("stretch")
            elif s == "land":
                self.start("idle")
            else:
                self.pick_next()

    # --------------------------------------------------------------- drawing
    def draw_info(self):
        """(PIL image, left, top, flipped) for the frontend to paint."""
        f = self.frame()
        flipped = self.facing < 0
        img = f.flipped if flipped else f.image
        left = round(self.x - img.width / 2)
        top = round(self.y - img.height)
        return img, left, top, flipped, f

    def hit_rect(self, pad=4):
        img, left, top, flipped, f = self.draw_info()
        x0, y0, x1, y1 = f.bbox_flipped if flipped else f.bbox
        return (left + x0 - pad, top + y0 - pad, x1 - x0 + 2 * pad, y1 - y0 + 2 * pad)

    def hit(self, px, py):
        x, y, w, h = self.hit_rect(0)
        return x <= px < x + w and y <= py < y + h

    # ----------------------------------------------------------- interaction
    def grab(self, px, py):
        self.drag_off = (self.x - px, self.y - py)
        self.drag_hist = [(self.time, px, py)]
        self.set_state("held")

    def drag_to(self, px, py):
        self.x = px + self.drag_off[0]
        self.y = py + self.drag_off[1]
        self.drag_hist.append((self.time, px, py))
        self.drag_hist = self.drag_hist[-6:]

    def release(self):
        (t0, x0, y0), (t1, x1, y1) = self.drag_hist[0], self.drag_hist[-1]
        dt = max(t1 - t0, 1 / 60)
        self.vx = max(-1500, min(1500, (x1 - x0) / dt))
        self.vy = max(-1500, min(600, (y1 - y0) / dt))
        self.y = min(self.y, self.floor)
        self.set_state("fall")

    def poke(self):
        """Clicked without dragging."""
        if self.state == "sleep":
            self.start("sulk" if random.random() < 0.35 else "stretch")
        elif self.state in ("held", "fall", "jump"):
            return
        else:
            self.start(random.choice(["jump", "play", "play", "sit"]))

    def command(self, name):
        if self.state == "held":
            return
        if self.state == "fall":
            return
        self.start(name)
