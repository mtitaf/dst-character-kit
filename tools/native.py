"""Small DST adapter for character builds (BILD 6, one DXT5 atlas) and game poses."""

from io import BytesIO
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
import struct

import numpy as np
from PIL import Image


def require(ok, message):
    if not ok:
        raise ValueError(message)


def pack_files(files):
    """Order and timestamps are independent of the local checkout."""
    buf = BytesIO()
    with ZipFile(buf, "w") as dst:
        for name, data in sorted(files.items()):
            info = ZipInfo(name, date_time=(2000, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            dst.writestr(info, data, compress_type=ZIP_DEFLATED, compresslevel=8)
    return buf.getvalue()


class Reader:
    def __init__(self, data, offset=0):
        self.data = data
        self.at = offset

    def read(self, fmt):
        values = struct.unpack_from("<" + fmt, self.data, self.at)
        self.at += struct.calcsize("<" + fmt)
        return values[0] if len(values) == 1 else values

    def string(self):
        return self.read(str(self.read("I")) + "s").decode("utf8")

    def names(self):
        return {self.read("I"): self.string() for _ in range(self.read("I"))}


def texture(raw):
    require(raw[:4] == b"KTEX", "Missing KTEX header")
    w, h = struct.unpack_from("<HH", raw, 8)
    header = int.from_bytes(raw[4:8], "little")
    start = 8 + 10 * ((header >> 13) & 31)
    require(((header >> 4) & 31) == 2 and 0 < w * h <= 4096**2, "Expected DXT5 atlas")
    return Image.frombytes("RGBA", (w, h), raw[start:], "bcn", (3, "DXT5"))


def parse_build(data):
    require(data[:4] == b"BILD", "Missing BILD header")
    r = Reader(data, 4)
    version, count, total = r.read("III")
    require(version == 6, f"Unsupported BILD version {version}")
    name = r.string()
    pages = [r.string() for _ in range(r.read("I"))]
    refs = {}
    for _ in range(count):
        key, num = r.read("II")
        refs[key] = [r.read("II4fII") for _ in range(num)]
    n = r.read("I")
    vertices = np.frombuffer(data, "<f4", n * 6, r.at).reshape(-1, 6)
    r.at += n * 24
    names = r.names()
    require(
        len(refs) == count and sum(map(len, refs.values())) == total,
        "Invalid symbol table",
    )
    require(np.isfinite(vertices).all(), "Non-finite vertices")
    frames, durations = {}, {}
    for key, entries in refs.items():
        symbol = names[key]
        frames[symbol] = {}
        for idx, duration, x, y, w, h, start, size in entries:
            require(
                duration > 0 and size % 3 == 0 and start + size <= n,
                f"Bad mesh {symbol}[{idx}]",
            )
            frames[symbol][idx] = vertices[start : start + size]
            durations[symbol, idx] = duration
    return name, pages, frames, durations


def load_anim(source):
    with ZipFile(source) as z:
        name, pages, frames, durations = parse_build(z.read("build.bin"))
        return name, [texture(z.read(p)) for p in pages], frames, durations


def symbol_hash(s):
    h = 0
    for c in s.lower():
        h = (ord(c) + 65599 * h) & 0xFFFFFFFF
    return h


def make_anim(name, frames, tex):
    texture(tex)

    def label(s):
        raw = s.encode("utf8")
        return struct.pack("<I", len(raw)) + raw

    order = sorted(frames, key=symbol_hash)
    require(len({symbol_hash(s) for s in order}) == len(order), "Duplicate symbol hash")
    buf = bytearray(
        b"BILD" + struct.pack("<III", 6, len(frames), sum(map(len, frames.values())))
    )
    buf += label(name) + struct.pack("<I", 1) + label("atlas-0.tex")
    chunks, cursor = [], 0
    for symbol in order:
        table = frames[symbol]
        ids = sorted(table)
        buf += struct.pack("<II", symbol_hash(symbol), len(ids))
        for j, idx in enumerate(ids):
            v = np.asarray(table[idx], dtype="<f4")
            require(
                len(v)
                and len(v) % 3 == 0
                and v.shape[1] == 6
                and np.isfinite(v).all()
                and v[:, 3:5].min() >= 0
                and v[:, 3:5].max() <= 1
                and not v[:, 5].any(),
                f"Invalid vertices or UVs in {symbol}[{idx}]",
            )
            lo, hi = v[:, :2].min(0), v[:, :2].max(0)
            duration = ids[j + 1] - idx if j + 1 < len(ids) else 16
            buf += struct.pack(
                "<II4fII", idx, duration, *((lo + hi) / 2), *(hi - lo), cursor, len(v)
            )
            chunks.append(v.tobytes())
            cursor += len(v)
    buf += struct.pack("<I", cursor) + b"".join(chunks)
    buf += struct.pack("<I", len(order))
    # Name table preserves authoring order. The geometry index above is sorted by hash.
    for s in frames:
        buf += struct.pack("<I", symbol_hash(s)) + label(s)
    return pack_files({"build.bin": bytes(buf), "atlas-0.tex": tex})


class Atlas:
    def __init__(self, tiles, size=2048):
        self.tiles, self.size = tiles, size

    def uv(self, name):
        x, y, w, h = self.tiles[name][:4]
        require(
            x >= 0 and y >= 0 and w > 0 and h > 0 and max(x + w, y + h) <= self.size,
            name,
        )
        y = self.size - y
        return (
            np.array(
                [(x, y), (x + w, y), (x, y - h), (x + w, y), (x + w, y - h), (x, y - h)]
            )
            / self.size
        )

    def piece(self, name, origin, scale=0.303, drift=(0, 0), pivot=(0, 0), a=0):
        x, y, r, b = self.tiles[name][4:]
        v = np.zeros((6, 6), dtype="f")
        pos = np.array([(x, y), (r, y), (x, b), (r, y), (r, b), (x, b)], float)
        pos = (pos - pivot) @ np.array(
            [[np.cos(a), np.sin(a)], [-np.sin(a), np.cos(a)]]
        ) + pivot
        v[:, :2] = (pos - origin) * scale + drift
        v[:, 3:5] = self.uv(name)
        return v


BANKS = (
    "player_basic",
    "player_actions_axe",
    "player_actions_pickaxe",
    "player_idles",
    "player_attacks",
    "player_actions",
    "player_sit",
    "player_encumbered",
    "player_mount",
    "player_mount_actions",
    "player_mount_travel",
)


class Game:
    def __init__(self, game):
        self.anim = Path(game) / "data/anim"
        self.idle = self.sequence("player_idles", "idle_loop")
        self.run = self.sequence("player_basic", "run_loop")

    def scan(self, bank, action=None):
        with ZipFile(self.anim / (bank + ".zip")) as z:
            r = Reader(z.read("anim.bin"), 20)
        clips = []
        for _ in range(r.read("I")):
            key = r.string()
            direction, _, _, count = r.read("BIfI")
            clip = []
            for _ in range(count):
                r.at += 16
                events = r.read("I")
                r.at += events * 4
                n = r.read("I")
                if action is None or action == key:
                    clip.append([r.read("III7f") for _ in range(n)])
                else:
                    r.at += n * 40
            if clip:
                clips.append((direction, clip))
        return r.names(), clips

    def sequence(self, bank, action):
        names, clips = self.scan(bank.removesuffix(".zip"), action)
        require(clips, f"{bank}: missing {action}")
        return {
            direction: [
                [
                    (
                        names[a],
                        i,
                        names[c],
                        np.array([[xx, xy, x], [yx, yy, y], [0, 0, 1]]),
                    )
                    for a, i, c, xx, yx, xy, yy, x, y, z in frame
                ]
                for frame in clip
            ]
            for direction, clip in clips
        }

    def check(self, frames, durations):
        totals = {}
        for bank in BANKS:
            names, clips = self.scan(bank)
            for _, clip in clips:
                for frame in clip:
                    for key, idx, *_ in frame:
                        slot = names[key]
                        if slot in frames:
                            require(
                                any(
                                    i <= idx < i + durations[slot, i]
                                    for i in frames[slot]
                                ),
                                f"{bank}: missing {slot}[{idx}]",
                            )
            totals[bank] = sum(len(clip) for _, clip in clips)
        return totals
