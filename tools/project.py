"""Character manifests, file layout and template instantiation."""

from pathlib import Path
from hashlib import sha256
import json
import os
import re
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
CHARS = ROOT / "characters"
TOOLS = ROOT / "tools"
RESERVED = set(
    "and break do else elseif end false for function if in local nil not or repeat return then true until while con prn aux nul clock global modmain modinfo scripts player world forest cave wilson willow wolfgang wendy wx78 wickerbottom woodie wes waxwell wathgrithr webber winona wortox wormwood warly wurt walter wanda wonkey".split()
)
UI = {
    "icon": ("modicon", 256, 256),
    "portrait": ("bigportraits/{}", 512, 1024),
    "map": ("images/map_icons/{}", 64, 64),
    "save": ("images/saveslot_portraits/{}", 128, 128),
    "select": ("images/selectscreen_portraits/{}", 256, 256),
    "silhouette": ("images/selectscreen_portraits/{}_silho", 256, 256),
    "avatar": ("images/avatars/avatar_{}", 64, 64),
    "ghost": ("images/avatars/avatar_ghost_{}", 64, 64),
    "inspect": ("images/avatars/self_inspect_{}", 64, 64),
    "inventory": ("images/inventoryimages/{}", 64, 64),
}


def check(test, msg):
    if not test:
        raise ValueError(msg)


def read(p):
    return json.loads(p.read_text(encoding="utf-8-sig"))


def write(p, obj):
    p.write_text(
        json.dumps(obj, indent=2, ensure_ascii=False) + "\n",
        encoding="utf8",
        newline="\n",
    )


def digest(p):
    return sha256(p.read_bytes()).hexdigest()


def command(*args):
    subprocess.run([str(i) for i in args], cwd=ROOT, check=True)


def validate_id(s):
    check(
        isinstance(s, str)
        and re.fullmatch(r"[a-z][a-z0-9_]{1,39}", s)
        and s not in RESERVED
        and not re.fullmatch(r"(com|lpt)[0-9]", s),
        f"无效 ID 或保留名 {s!r}",
    )
    return s


def validate(cfg):
    ident = validate_id(cfg["id"])
    validate_id(cfg["mod"])
    check(
        re.fullmatch(r"\d+\.\d+\.\d+(?:-[a-z0-9]+(?:[.-][a-z0-9]+)*)?", cfg["version"]),
        "版本格式示例 0.1.0 或 3.0.0-d7",
    )
    check(cfg["rig"] in ("parts", "custom"), "未知绑定类型")
    check(
        cfg["name"].strip() and not re.search(r"[\x00-\x1f]", cfg["name"]),
        "显示名不可为空或包含控制字符",
    )
    if cfg["rig"] == "parts":
        check(
            cfg["gender"] in ("MALE", "FEMALE", "ROBOT", "NEUTRAL", "PLURAL"),
            "请指定 gender",
        )
        for stat in ["health", "hunger", "sanity"]:
            check(type(cfg[stat]) is int and 1 <= cfg[stat] <= 10000, stat)
    for path in CHARS.glob("*/character.json"):
        if path.parent.name == ident:
            continue
        other = read(path)
        check(
            not ({ident, ident + "_none"} & {other["id"], other["id"] + "_none"}),
            f"人物或皮肤 ID 与 {path} 冲突",
        )
        check(cfg["mod"] != other["mod"], f"模组目录与 {path} 冲突")
    return cfg


def project(name):
    src = CHARS / validate_id(name)
    cfg = read(src / "character.json")
    check(name == cfg["id"], "目录名必须等于人物 ID")
    return src, validate(cfg)


def new(name, title, mod):
    cfg = validate(
        dict(
            id=name,
            name=title,
            mod=mod or "dst_" + name,
            version="0.1.0",
            rig="parts",
            gender="NEUTRAL",
            health=150,
            hunger=150,
            sanity=200,
            source="",
        )
    )
    CHARS.mkdir(parents=True, exist_ok=True)
    dst = CHARS / name
    check(not dst.exists(), f"{dst} 已存在，取消覆盖")
    with tempfile.TemporaryDirectory(dir=CHARS) as tmp:
        src = Path(tmp) / name
        shutil.copytree(ROOT / "templates/parts", src)
        for folder in ["art/parts", "art/ui", "tests"]:
            (src / folder).mkdir(parents=True, exist_ok=True)
        prefabs = src / "mod/scripts/prefabs"
        # Templates have reserved filenames. Rename via temporary names to handle id=skin.
        player, skin = prefabs / "player.lua", prefabs / "skin.lua"
        skin.rename(prefabs / "skin.tmp")
        if name != "player":
            player.rename(prefabs / (name + ".lua"))
        (prefabs / "skin.tmp").rename(prefabs / (name + "_none.lua"))
        write(src / "character.json", cfg)
        write(src / "ui.json", {k: [w, h] for k, (_, w, h) in UI.items()})
        command("node", TOOLS / "parts.cjs", "init", src)
        write(
            src / "placeholders.json",
            {
                p.relative_to(src).as_posix(): digest(p)
                for p in sorted((src / "art").rglob("*.png"))
            },
        )
        src.rename(dst)
    print(f"已创建 {dst}，配置、分件 PNG 与 UI 可直接编辑。")


def variables(cfg, s):
    data = {k.upper(): str(v) for k, v in cfg.items()}
    data.update(
        UPPER=cfg["id"].upper(),
        NAME=json.dumps(cfg["name"], ensure_ascii=False),
        VERSION=json.dumps(cfg["version"]),
    )
    return re.sub(r"@([A-Z_]+)@", lambda m: data[m[1]], s)


def stage_lua(src, cfg, dst):
    # Explicit allowlist. Experiments and untracked screenshots never enter the mod.
    for p in sorted((src / "mod").rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(src / "mod")
        check(
            not p.is_symlink() and p.suffix in (".lua", ".tex", ".xml", ".fev", ".fsb"),
            f"未声明的资源 {rel}",
        )
        q = dst / rel
        q.parent.mkdir(exist_ok=True, parents=True)
        if p.suffix == ".lua":
            body = variables(cfg, p.read_text(encoding="utf8"))
            q.write_bytes(body.replace("\n", "\r\n").encode("utf8"))
        else:
            shutil.copyfile(p, q)
    chunks = cfg.get("lua", ["main.lua"])
    check(
        chunks and all(re.fullmatch(r"[a-z0-9_]+\.lua", f) for f in chunks),
        "lua 文件名无效",
    )
    body = "".join(
        (src / "lua" / p).read_text(encoding="utf8").rstrip("\n") + "\n" for p in chunks
    )
    (dst / "modmain.lua").write_bytes(
        variables(cfg, body).replace("\n", "\r\n").encode("utf8")
    )


def paths():
    settings = read(ROOT / "local.json") if (ROOT / "local.json").exists() else {}

    def get(env, key):
        val = os.getenv(env) or settings.get(key)
        if not val:
            raise ValueError(f"请在 local.json 设置 {key}，或设置环境变量 {env}")
        return (ROOT / val).resolve()

    return get("DST_GAME", "game"), get("DST_CONVERTER", "converter")


def convert(exe, png, tex):
    tex.parent.mkdir(exist_ok=True, parents=True)
    command(
        exe,
        "-i",
        png,
        "-o",
        tex,
        "-p",
        "opengl",
        "-f",
        "dxt5",
        "--premultiply",
        "--mipmap",
    )
    check(tex.is_file(), f"转换器未生成 {tex}")


def ui(src, cfg, dst, exe):
    from PIL import Image

    for key, (pattern, w, h) in UI.items():
        name = pattern.format(cfg["id"])
        png = src / "art/ui" / (key + ".png")
        if not png.exists() and cfg["rig"] == "custom":
            continue
        with Image.open(png) as img:
            check(
                img.size == (w, h)
                and img.mode == "RGBA"
                and img.getchannel("A").getbbox(),
                f"{png} 应为非空 RGBA {w}×{h}",
            )
        tex = dst / (name + ".tex")
        convert(exe, png, tex)
        tex.with_suffix(".xml").write_text(
            f'<Atlas><Texture filename="{tex.name}"/><Elements><Element name="{tex.name}" u1="0" u2="1" v1="0" v2="1"/></Elements></Atlas>',
            encoding="utf8",
        )


def placeholders(src, cfg):
    if cfg["rig"] == "custom":
        return []
    samples = read(src / "placeholders.json")
    values = set(samples.values())
    return [
        p.relative_to(src).as_posix()
        for p in sorted((src / "art").rglob("*.png"))
        if digest(p) in values
    ]


def build_parts(src, atlas):
    import numpy as np

    frames = {}
    for symbol, indices in read(src / "layout.json").items():
        frames[symbol] = {}
        for index, parts in indices.items():
            chunks = []
            for part in parts:
                sprite = validate_id(part["sprite"])
                v = np.zeros((6, 6), dtype="<f4")
                v[:, :2] = np.asarray(part["xy"])[[0, 1, 2, 1, 3, 2]]
                v[:, 3:5] = atlas.uv(sprite)
                chunks.append(v)
            frames[symbol][int(index)] = np.vstack(chunks)
    return frames
