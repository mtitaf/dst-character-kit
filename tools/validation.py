"""Offline release checks shared by all characters."""

from io import BytesIO
from xml.etree import ElementTree
from zipfile import ZipFile
import re
import numpy as np
from scipy.spatial import cKDTree
from .native import load_anim, texture, require
from .project import UI


def check_mod(cfg, root):
    cid = cfg["id"]
    main = (root / "modmain.lua").read_text(encoding="utf8")
    meta = (root / "modinfo.lua").read_text(encoding="utf8")
    require(
        re.search(r'version\s*=\s*"' + re.escape(cfg["version"]) + r'"', meta),
        "modinfo version mismatch",
    )
    require(
        re.search(r'AddModCharacter\(\s*"' + cid + '"', main),
        "Incorrect AddModCharacter",
    )
    for name in [cid, cid + "_none"]:
        require(
            (root / "scripts/prefabs" / (name + ".lua")).is_file(),
            f"Missing prefab {name}",
        )
    for _, (pattern, w, h) in UI.items():
        path = pattern.format(cid)
        xml = ElementTree.parse(root / (path + ".xml"))
        tex = root / (path + ".tex")
        require(
            xml.find("Texture").get("filename") == tex.name
            and xml.find("Elements/Element").get("name") == tex.name,
            f"Atlas key mismatch {path}",
        )
        require(
            texture(tex.read_bytes()).size == (w, h), f"Unexpected dimensions {path}"
        )
        if path != "modicon":
            require('"' + path + '"' in main, f"Unregistered image {path}")
    for rel in re.findall(r'Asset\(\s*"[^"]+"\s*,\s*"([^"]+)"', main):
        require((root / rel).is_file(), f"Missing asset {rel}")
    for lua in root.rglob("*.lua"):
        require(
            not re.search(r"@[A-Z_]+@", lua.read_text(encoding="utf8")),
            f"Unexpanded template {lua}",
        )


def flat(data):
    """Compare the content, including uncompressed assets inside anim/*.zip."""
    files = {}
    with ZipFile(BytesIO(data)) as z:
        for entry in z.infolist():
            name = entry.filename
            require(
                not entry.is_dir()
                and not name.startswith("/")
                and "\\" not in name
                and ".." not in name.split("/")
                and name not in files,
                f"Unsafe/duplicate file {name}",
            )
            files[name] = z.read(entry)
    result = {}
    for name, raw in files.items():
        if "/anim/" in name and name.endswith(".zip"):
            result.update({name + "/" + k: v for k, v in flat(raw).items()})
        else:
            result[name] = raw
    return result


def compare(blob, other):
    a, b = flat(blob), flat(other)
    diff = [k for k in sorted(a.keys() | b.keys()) if a.get(k) != b.get(k)]
    require(not diff, f"包内容不一致 {diff}")
    print(f"一致，递归解包共 {len(a)} 项，忽略 ZIP 容器时间和压缩方式")
    return len(a)


def mask(v, img):
    alpha = np.asarray(img.getchannel("A"))
    out = []
    for tri in v.reshape(-1, 3, 6):
        uv = tri[:, 3:5] * img.size
        x, y = uv.min(0).astype(int)
        r, b = uv.max(0).astype(int)
        yy, xx = np.where(alpha[y:b, x:r] > 100)
        if not len(xx):
            continue
        bary = np.c_[xx + x + 0.5, yy + y + 0.5, np.ones(len(xx))] @ np.linalg.inv(
            np.c_[uv, np.ones(3)]
        )
        out.append(bary[bary.min(1) >= -1e-6] @ tri[:, :2])
    require(out, "Empty hand or tool sprite")
    return np.vstack(out)


def check_grip(game, frames, tex):
    hands = {i: cKDTree(mask(v, tex)) for i, v in frames["hand"].items()}
    tools = {}
    for tool in ("axe", "pickaxe"):
        _, pages, model, durations = load_anim(game.anim / f"swap_{tool}.zip")
        slot = next(iter(model))
        tools[tool] = {
            idx: mask(v, pages[0])
            for k, v in model[slot].items()
            for idx in range(k, k + durations[slot, k])
        }
    clips = {
        "idle": {f: [game.idle[f][0]] for f in game.run},
        "run": game.run,
        "chop_loop": game.sequence("player_actions_axe", "chop_loop"),
        "pickaxe_loop": game.sequence("player_actions_pickaxe", "pickaxe_loop"),
        "atk": game.sequence("player_attacks", "atk"),
    }
    counts = {}
    for action, directions in clips.items():
        tool = tools["pickaxe" if action == "pickaxe_loop" else "axe"]
        hits = 0
        for direction, seq in directions.items():
            for k, fr in enumerate(seq):
                contact = False
                for slot, i, _, m in fr:
                    if slot != "swap_object":
                        continue
                    _, j, t = min(
                        (
                            (np.linalg.norm(t[:2, 2] - m[:2, 2]), j, t)
                            for p, j, layer, t in fr
                            if p == "hand" and layer != "ARM_normal"
                        ),
                        key=lambda item: item[:2],
                    )
                    rel = np.linalg.inv(t) @ m
                    points = tool[i] @ rel[:2, :2].T + rel[:2, 2]
                    points = points[(np.abs(points) < 40).all(1)]
                    if len(points) and np.any(hands[j].query(points)[0] < 1.25):
                        contact = True
                        break
                require(contact, f"手掌未接触工具 {action} 方向 {direction} 帧 {k}")
                hits += 1
        counts[action] = hits
    return counts


def wrist_gaps(game, frames, tex):
    # Check both moving hands against either cuff. Coordinates are in world units.
    points = {
        s: {i: mask(v, tex) for i, v in frames[s].items()}
        for s in ("arm_lower", "hand")
    }
    gaps = []
    for face, clip in game.run.items():
        for idx, fr in enumerate(clip):

            def clouds(slot):
                for sym, i, layer, m in fr:
                    if sym == slot and layer != "ARM_carry":
                        yield points[slot][i] @ m[:2, :2].T + m[:2, 2]

            cuffs = cKDTree(np.vstack(list(clouds("arm_lower"))))
            distance = max(cuffs.query(hand)[0].min() for hand in clouds("hand"))
            if distance > 3:
                gaps.append([face, idx, round(float(distance), 1)])
    return gaps
