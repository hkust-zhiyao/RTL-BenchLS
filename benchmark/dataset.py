"""Restore the data release paired with this Git checkout (Python 3.9+)."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import sys
import tarfile
import tempfile


ROOT = Path(__file__).resolve().parents[1]
CHUNK = 1024 * 1024
DATA_PATH = re.compile(
    r"benchmark/(?:assets/.+|inputs/.+|evaluation/(?:assets/.+|"
    r"(?:module_formal|issue_preservation|functional_issue)/packages/.+|"
    r"formal/(?:packages|manifests)/.+|(?!summary\.json$)[^/]+\.json)|"
    r"(?:module-level|project-level)/[^/]+/[^/]+/task-[^/]+/payloads/.+)"
)


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(CHUNK), b""):
            digest.update(block)
    return digest.hexdigest()


def read_lock():
    lock = json.loads((ROOT / "benchmark/dataset-lock.json").read_text())
    if lock["version"] != 1 or lock["release_sha256"] != sha256(ROOT / "benchmark/release.json"):
        raise ValueError("Dataset lock does not match benchmark/release.json")
    paths = set()
    for shard in lock["shards"]:
        name = shard["path"]
        match = re.fullmatch(r"shards/[a-z0-9-]+/[0-9]+-([0-9a-f]{64})\.tar\.gz", name)
        if not match or match[1] != shard["sha256"] or name in paths:
            raise ValueError(f"Invalid or duplicate shard: {name}")
        if any(type(shard[k]) is not int or shard[k] <= 0 for k in ("files", "bytes", "compressed_bytes")):
            raise ValueError(f"Invalid shard totals: {name}")
        paths.add(name)
    if not paths:
        raise ValueError("Empty dataset lock")
    return lock


def ensure_directory(directory, known):
    if directory in known:
        return
    ensure_directory(directory.parent, known)
    if directory.is_symlink():
        raise ValueError(f"Refusing symbolic link: {directory}")
    directory.mkdir(exist_ok=True)
    known.add(directory)


def restore_member(member, stream, destination, directories):
    name = member.name
    path = PurePosixPath(name)
    if (not member.isfile() or path.as_posix() != name or ".." in path.parts
            or ".git" in path.parts or "\\" in name or not DATA_PATH.fullmatch(name)):
        raise ValueError(f"Unexpected archive member: {name}")
    target = destination / path
    ensure_directory(target.parent, directories)
    mode = 0o755 if member.mode & 0o111 else 0o644
    if target.is_symlink():
        raise ValueError(f"Refusing symbolic link: {target}")
    if target.exists():
        existing = target.stat()
        if stat.S_ISREG(existing.st_mode) and existing.st_size == member.size and (
                bool(existing.st_mode & 0o111) == bool(mode & 0o111)):
            with target.open("rb") as old:
                if all(old.read(len(block)) == block for block in iter(lambda: stream.read(CHUNK), b"")):
                    return
        raise ValueError(f"Existing file differs from the release: {target}")
    with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as tmp:
        temp_path = Path(tmp.name)
        try:
            shutil.copyfileobj(stream, tmp, CHUNK)
            tmp.flush()
            os.fchmod(tmp.fileno(), mode)
            os.link(temp_path, target)
        finally:
            temp_path.unlink(missing_ok=True)


def restore(shard, archive, destination):
    if archive.stat().st_size != shard["compressed_bytes"] or sha256(archive) != shard["sha256"]:
        raise ValueError(f"Shard integrity check failed: {archive}")
    count = size = 0
    directories = {destination}
    with tarfile.open(archive, "r:gz") as contents:
        for member in contents:
            if not member.isfile():
                raise ValueError(f"Expected a regular file: {member.name}")
            with contents.extractfile(member) as stream:
                restore_member(member, stream, destination, directories)
            count += 1
            size += member.size
    if (count, size) != (shard["files"], shard["bytes"]):
        raise ValueError(f"Archive contents disagree with lock: {archive}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("check", help="Validate the dataset lock against the checkout")
    command = commands.add_parser("restore", help="Restore and verify every archived file")
    command.add_argument("--from-dir", type=Path, help="Local dataset folder containing shards/")
    command.add_argument("--revision", default="main", help="Hugging Face dataset revision")
    args = parser.parse_args()
    lock = read_lock()
    shards = lock["shards"]
    if args.command == "restore":
        if args.from_dir is None:
            try:
                from huggingface_hub import hf_hub_download
            except ImportError:
                parser.exit(1, "Install huggingface_hub or use --from-dir.\n")
        for i, shard in enumerate(shards, 1):
            name = shard["path"]
            print(f"[{i}/{len(shards)}] {name}", flush=True)
            if args.from_dir is None:
                archive = Path(hf_hub_download(repo_id=lock["repo_id"], repo_type="dataset",
                                               filename=name, revision=args.revision))
            else:
                archive = args.from_dir / name
            restore(shard, archive, ROOT)
    print(f"{len(shards)} shards / {sum(s['files'] for s in shards):,} dataset files / "
          f"{sum(s['bytes'] for s in shards):,} uncompressed bytes")


if __name__ == "__main__":
    try:
        main()
    except (KeyError, ValueError, OSError, tarfile.TarError) as exc:
        sys.exit(str(exc))
