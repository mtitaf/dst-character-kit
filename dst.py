"""Single entry point. Never starts the game or installs a mod."""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))  # Windows embeddable Python
import argparse
import hashlib
import importlib
import os
import subprocess
import tempfile
import traceback

from tools.project import (
    CHARS,
    ROOT,
    TOOLS,
    build_parts,
    check,
    command,
    convert,
    new,
    paths,
    placeholders,
    project,
    read,
    stage_lua,
    ui,
    write,
)


def doctor():
    check(sys.version_info >= (3, 11), "需要 Python 3.11 或更新版本")
    check(__debug__, "请移除 Python -O 或 PYTHONOPTIMIZE，校验依赖断言")
    for name in ["numpy", "PIL", "scipy"]:
        print(name, importlib.import_module(name).__version__)
    command(
        "node",
        "-e",
        "for (const p of ['@napi-rs/canvas','fengari']) require(p); console.log('node',process.version)",
    )
    from tools.native import BANKS

    game, converter = paths()
    check(converter.is_file(), f"找不到 TextureConverter {converter}")
    for bank in (*BANKS, "swap_axe", "swap_pickaxe"):
        p = game / "data/anim" / (bank + ".zip")
        check(p.is_file(), f"找不到游戏动画 {p}")
    print("工具链就绪", game)
    return game, converter


def local_copy(src, dst):
    """Publish only after all checks pass. Never expose partial zip contents."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=dst.parent, delete=False) as t:
        t.write(src.read_bytes())
    os.replace(t.name, dst)


def build(args):
    from tools.native import Atlas, Game, load_anim, make_anim, pack_files
    from tools.validation import check_grip, check_mod, compare, wrist_gaps
    from tools.preview import Studio
    from PIL import Image

    cid = args.id
    src, cfg = project(cid)
    missing = placeholders(src, cfg)
    if args.release:
        check(not missing, "发布检查未通过，仍有占位图 " + ", ".join(missing))
        check(cfg.get("source", "").strip(), "请记录素材来源 source")
    game_dir, exe = doctor()
    game = Game(game_dir)
    module = f"characters.{cid}"
    custom = cfg["rig"] == "custom"
    base = ROOT / "build" / cid
    base.mkdir(parents=True, exist_ok=True)
    mod, version = cfg["mod"], cfg["version"]
    label = f"{mod}-{version}" + ("" if args.release else "-test")
    dest = ROOT / "dist" / cid
    target = dest / (label + ".zip")
    with tempfile.TemporaryDirectory(dir=base) as temp:
        tmp = Path(temp)
        root = tmp / mod
        scratch = tmp / "assets-staging"
        scratch.mkdir()
        stage_lua(src, cfg, root)
        command("node", TOOLS / "lua.cjs", root)
        for script in sorted((src / "tests").glob("*.cjs")):
            command("node", script, root)
        ui(src, cfg, root, exe)
        check_mod(cfg, root)
        if custom:
            command("node", src / "rig/atlas.cjs", scratch)
        else:
            command("node", TOOLS / "parts.cjs", "build", src, scratch)
        png, tex = scratch / "atlas.png", scratch / "atlas.tex"
        atlas = Atlas(read(scratch / "atlas.json"))
        with Image.open(png) as im:
            check(im.size == (2048, 2048), "图集规格应为 2048 × 2048")
            alpha = im.getchannel("A")
            for name, (x, y, w, h, *_) in atlas.tiles.items():
                atlas.uv(name)
                check(
                    alpha.crop((x, y, x + w, y + h)).getbbox(),
                    f"空图块 {name}",
                )
        convert(exe, png, tex)
        if custom:
            frames = importlib.import_module(module + ".rig.model").create(atlas, game)
        else:
            frames = build_parts(src, atlas)
        anim = root / "anim" / (cid + ".zip")
        anim.parent.mkdir(exist_ok=True)
        anim.write_bytes(make_anim(cid, frames, tex.read_bytes()))
        identity, pages, compiled, durations = load_anim(anim)
        check(
            identity == cid and len(pages) == 1 and pages[0].size == (2048, 2048),
            "角色 build 信息不匹配",
        )
        check(
            {
                "torso",
                "headbase",
                "headbase_hat",
                "foot",
                "leg",
                "arm_upper",
                "arm_lower",
                "hand",
            }
            <= compiled.keys(),
            "缺少必需的角色部件",
        )
        banks = game.check(compiled, durations)
        grips = check_grip(game, compiled, pages[0])
        gaps = wrist_gaps(game, compiled, pages[0])
        if gaps:
            print(
                "提示，空手跑动中手和袖口距离超过 3 个局部单位的帧数",
                len(gaps),
                "详见报告 wrist_gaps",
            )
        if (src / "tests/check.py").is_file():
            importlib.import_module(module + ".tests.check").check(compiled, game)
        print(
            "原生动作帧",
            sum(banks.values()),
            "握持采样",
            sum(grips.values()),
            "符号",
            len(compiled),
        )
        files = {
            p.relative_to(tmp).as_posix(): p.read_bytes()
            for p in root.rglob("*")
            if p.is_file()
        }
        check(
            len({k.casefold() for k in files}) == len(files), "存在仅大小写不同的文件"
        )
        blob = pack_files(files)
        if args.compare:
            compare(blob, Path(args.compare).read_bytes())
        if args.release and target.exists():
            check(
                target.read_bytes() == blob,
                "同版本发行包已有其他内容。请提升 character.json 的版本号。",
            )
        studio = Studio(game, compiled, pages[0])
        preview = (
            importlib.import_module(module + ".rig.preview")
            if (src / "rig/preview.py").exists()
            else None
        )
        studio.sheet(scratch, preview.pose if preview else None, args.extended)
        if args.clips:
            if preview:
                preview.clips(studio, scratch)
            else:
                rows = [
                    studio.row([{"fr": game.run[f][i]} for f in (8, 5, 2)])
                    for i in range(len(game.run[8]))
                ]
                rows[0].save(
                    scratch / "run.gif",
                    save_all=True,
                    append_images=rows[1:],
                    duration=70,
                    loop=0,
                )
        report = dict(
            id=cid,
            version=version,
            mod=mod,
            package=target.name,
            release=args.release,
            sha256=hashlib.sha256(blob).hexdigest(),
            placeholder_files=missing,
            files={k: hashlib.sha256(v).hexdigest() for k, v in files.items()},
            tiles=len(atlas.tiles),
            symbols=len(compiled),
            poses=sum(map(len, compiled.values())),
            native_frames=banks,
            grip_samples=grips,
            wrist_gaps=gaps,
            live_tested=False,
        )
        write(scratch / "report.json", report)
        (tmp / "output.zip").write_bytes(blob)
        for p in scratch.iterdir():
            local_copy(p, base / report["sha256"][:12] / p.name)
        local_copy(scratch / "report.json", dest / (label + ".json"))
        local_copy(tmp / "output.zip", target)
        print("安装包", target)
        print("预览与报告", base / report["sha256"][:12])
        if missing:
            print("测试包仍含占位图", len(missing), "个")


def main():
    parser = argparse.ArgumentParser(
        description="饥荒联机版人物制作工具 · 离线构建，不写入游戏"
    )
    actions = parser.add_subparsers(dest="task", required=True)
    actions.add_parser("doctor", help="检查依赖、游戏动画和转换器路径")
    actions.add_parser("list", help="列出所有人物")
    n = actions.add_parser("new", help="创建独立的三方向分件角色")
    n.add_argument("id")
    n.add_argument("--name", required=True)
    n.add_argument("--mod", help="用于安装的目录名，默认 dst_ 加角色 ID")
    b = actions.add_parser("build", help="编译、回读、测试、生成三视图和包")
    b.add_argument("id")
    b.add_argument("--extended", action="store_true", help="附加帽子、装备和骑乘对照")
    b.add_argument("--clips", action="store_true", help="导出动作 GIF")
    b.add_argument("--release", action="store_true", help="拒绝占位图及同版本内容冲突")
    b.add_argument("--compare", metavar="ZIP", help="递归解包并与指定基线逐字节对比")
    args = parser.parse_args()
    if args.task == "list":
        for p in sorted(CHARS.glob("*/character.json")):
            src, cfg = project(p.parent.name)
            print(
                cfg["id"],
                cfg["name"],
                cfg["mod"],
                cfg["version"],
                cfg["rig"],
                len(placeholders(src, cfg)),
                "占位图",
            )
    elif args.task == "new":
        new(args.id, args.name, args.mod)
    elif args.task == "doctor":
        doctor()
    else:
        build(args)


if __name__ == "__main__":
    try:
        main()
    except (
        OSError,
        ValueError,
        KeyError,
        ImportError,
        AssertionError,
        subprocess.CalledProcessError,
    ) as e:
        if isinstance(e, AssertionError) or os.getenv("DST_DEBUG"):
            traceback.print_exc()
        print("失败", str(e) or type(e).__name__, file=sys.stderr)
        sys.exit(1)
