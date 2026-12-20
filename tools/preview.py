"""Offline renders from compiled TEX and game bone tracks. No game process."""

from functools import lru_cache
import numpy as np
from PIL import Image, ImageDraw
from .native import load_anim


def paint(canvas, tex, v):
    w, h = canvas.size
    for tri in v.reshape(-1, 3, 6):
        xy = tri[:, :2] + [w / 2, h - 30]
        uv = tri[:, 3:5] * tex.size
        x, y = xy.min(0).astype(int)
        r, b = np.ceil(xy.max(0)).astype(int)
        if (
            b < 0
            or r < 0
            or x >= w
            or y >= h
            or abs(np.linalg.det(np.c_[xy, [1] * 3])) < 0.001
        ):
            continue
        # Restrict bilinear sampling to this sprite plus one texel on each edge.
        # Converting a full RGBA page per triangle is expensive on a long clip.
        left, top = np.maximum(0, np.floor(uv.min(0)).astype(int) - 1)
        right, bottom = np.minimum(tex.size, np.ceil(uv.max(0)).astype(int) + 1)
        tf = np.linalg.solve(np.c_[xy - [x, y], [1] * 3], uv - [left, top]).T.flatten()
        im = tex.crop((left, top, right, bottom)).transform(
            (r - x, b - y), Image.Transform.AFFINE, tf, Image.Resampling.BILINEAR
        )
        mask = Image.new("L", im.size)
        ImageDraw.Draw(mask).polygon([tuple(p) for p in xy - [x, y]], 255)
        im.putalpha(Image.composite(im.getchannel("A"), Image.new("L", im.size), mask))
        canvas.alpha_composite(im, (x, y))


class Studio:
    def __init__(self, game, frames, tex):
        self.game, self.frames, self.tex = game, frames, tex
        self.ride = game.sequence("player_mount_travel", "run_loop")

    @lru_cache(maxsize=10)
    def gear(self, name):
        _, pages, model, _ = load_anim(self.game.anim / (name + ".zip"))
        return pages, model

    def render(
        self, fr, overrides=None, hidden=(), hat=None, body=None, tool=None, mount=False
    ):
        canvas = Image.new("RGBA", (1100, 960) if mount else (500, 540), "#314451")
        center = (
            next(m[0, 2] for a, i, layer, m in fr if a == "beefalo_body")
            if mount
            else 0
        )
        items = {
            "swap_hat": hat,
            "SWAP_BODY": body,
            "swap_object": tool,
            "swap_saddle": "saddle_basic" if mount else None,
        }
        for a, i, layer, m in fr[::-1]:
            if (
                layer == ("ARM_normal" if tool else "ARM_carry")
                or a in hidden
                or a == ("headbase" if hat else "headbase_hat")
            ):
                continue
            if items.get(a):
                pages, slots = self.gear(items[a])
                model = slots.get(a, next(iter(slots.values())))
            elif mount and a.startswith("beefalo_"):
                pages, slots = self.gear("beefalo_build")
                if a not in slots:
                    continue
                model = slots[a]
            elif a in self.frames:
                pages = [self.tex]
                model = self.frames[(overrides or {}).get(a, a)]
            else:
                continue
            if min(model) > i:
                continue
            v = model[max(k for k in model if k <= i)].copy()
            v[:, :2] = v[:, :2] @ m[:2, :2].T + m[:2, 2] - [center, 90 if mount else 0]
            for page in set(v[:, 5].astype(int)):
                paint(canvas, pages[page], v[v[:, 5] == page])
        return canvas

    def row(self, poses):
        panel = Image.new("RGB", (960, 340), "#314451")
        for j, pose in enumerate(poses):
            im = self.render(**pose)
            im.thumbnail((320, 340), Image.Resampling.LANCZOS)
            panel.paste(im, (j * 320 + (320 - im.width) // 2, 340 - im.height))
        return panel

    def sheet(self, out, action=None, extended=False):
        def row(kind, **kw):
            directions = (192, 5, 48) if kind == "ride" else (8, 5, 2)
            bank = {"ride": self.ride, "run": self.game.run, "idle": self.game.idle}[
                kind
            ]
            k = {"ride": 2, "run": 5, "idle": 0}[kind]
            opts = action(kind, k) if action else {}
            return self.row(
                [
                    dict(fr=bank[f][k], mount=kind == "ride", **kw, **opts)
                    for f in directions
                ]
            )

        rows = [row("idle"), row("run")]
        if extended:
            rows.extend(
                [
                    row("idle", hat="hat_straw", body="swap_backpack", tool="swap_axe"),
                    row(
                        "run",
                        hat="hat_football",
                        body="armor_wood",
                        tool="swap_pickaxe",
                    ),
                    row("ride"),
                ]
            )
        sheet = Image.new("RGB", (960, 340 * len(rows)))
        for i, img in enumerate(rows):
            sheet.paste(img, (0, 340 * i))
        sheet.save(out / "poses.png")
