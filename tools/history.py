"""Check the local pre-Git snapshot or restore it into a fresh directory."""

from pathlib import Path
import argparse
import hashlib
import json
import shutil

base = Path(__file__).resolve().parents[1] / "archive/pre-git"


def entries():
    records = json.loads((base / "original.json").read_text(encoding="utf8"))
    for key, record in records.items():
        if (
            not key.startswith(("work/", "outputs/"))
            or ".." in key
            or "\\" in key
            or ":" in key
        ):
            raise ValueError("Invalid path " + key)
        yield key, record


def verify(root):
    total = 0
    count = 0
    for key, record in entries():
        p = root / key
        if not p.resolve().is_relative_to(root.resolve()):
            raise ValueError("Path escaped archive " + key)
        with p.open("rb") as f:
            if (
                p.stat().st_size != record["bytes"]
                or hashlib.file_digest(f, "sha256").hexdigest() != record["sha256"]
            ):
                raise ValueError("Mismatch " + key)
        count += 1
        total += record["bytes"]
    print("Verified", count, "files,", total, "bytes in", root)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--restore",
        type=Path,
        help="copy the old tree into a new, non-existing directory",
    )
    args = parser.parse_args()
    verify(base)
    if args.restore:
        target = args.restore.resolve()
        if target.is_relative_to(base.resolve()):
            raise ValueError("Choose a destination outside archive/pre-git")
        target.mkdir(parents=True, exist_ok=False)
        for key, _ in entries():
            dst = target / key
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(base / key, dst)
        verify(target)


if __name__ == "__main__":
    main()
