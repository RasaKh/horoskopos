# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
"""Manage extended HEPH2 ephemeris tile packs (pack, fetch, status)."""
from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import sys
import tarfile
import tempfile
import urllib.parse
import urllib.request
from pathlib import Path, PurePosixPath

_DEFAULT_SOURCE = Path("components/horoskopos-core/dist")
_DEFAULT_OUT_DIR = Path("/tmp/release-assets")
_DEFAULT_VERSION = "0.1.0"
_CHUNK_SIZE = 1024 * 1024


def _default_cache_dist() -> Path:
    base = Path(os.environ.get("XDG_CACHE_HOME") or (Path.home() / ".cache"))
    return base / "horoskopos" / "dist"


def _is_tile_asset(name: str) -> bool:
    return name.endswith(".heph") or name.endswith(".plan.json")


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while chunk := fh.read(_CHUNK_SIZE):
            h.update(chunk)
    return h.hexdigest()


def _validate_tar_member(member: tarfile.TarInfo) -> None:
    name = member.name
    if not name:
        raise ValueError("Archive contains an empty member name")
    if name.startswith("/") or name.startswith("\\"):
        raise ValueError(f"Unsafe absolute path in archive: {name!r}")

    normalized = name.replace("\\", "/")
    parts = [p for p in normalized.split("/") if p]
    if ".." in parts or ".." in PurePosixPath(name).parts:
        raise ValueError(f"Unsafe path traversal in archive: {name!r}")
    if parts and ":" in parts[0]:
        raise ValueError(f"Unsafe drive prefix in archive: {name!r}")

    if member.issym() or member.islnk():
        raise ValueError(f"Unsafe link member in archive: {name!r}")
    if member.ischr() or member.isblk() or member.isfifo() or member.isdev():
        raise ValueError(f"Unsafe special file in archive: {name!r}")
    if not (member.isreg() or member.isdir()):
        raise ValueError(f"Unsupported member type in archive: {name!r} (type={member.type!r})")


def cmd_pack(args: argparse.Namespace) -> int:
    source = Path(args.source).expanduser()
    if not source.is_dir():
        raise FileNotFoundError(f"Source directory does not exist: {source}")

    assets = [
        p
        for p in sorted(source.iterdir(), key=lambda p: p.name)
        if p.is_file() and _is_tile_asset(p.name)
    ]
    if not assets:
        raise FileNotFoundError(f"No .heph or .plan.json files found in {source}")

    out_dir = Path(args.out_dir).expanduser()
    out_dir.mkdir(parents=True, exist_ok=True)

    archive_name = f"horoskopos-heph2-extended-v{args.version}.tar.gz"
    archive_path = out_dir / archive_name
    tmp_archive = out_dir / f".{archive_name}.tmp"
    try:
        with tarfile.open(tmp_archive, "w:gz") as tf:
            for asset in assets:
                tf.add(asset, arcname=asset.name, recursive=False)
        os.replace(tmp_archive, archive_path)
    except BaseException:
        tmp_archive.unlink(missing_ok=True)
        raise

    digest = _sha256_file(archive_path)
    sums_path = out_dir / "SHA256SUMS.txt"
    sums_path.write_text(f"{digest}  {archive_name}\n", encoding="utf-8")

    print(f"Archive: {archive_path}")
    print(f"Files: {len(assets)}")
    print(f"SHA-256: {digest}")
    print(f"Checksums: {sums_path}")
    return 0


def cmd_fetch(args: argparse.Namespace) -> int:
    parsed = urllib.parse.urlparse(args.url)
    if parsed.scheme not in {"http", "https", "file"}:
        raise ValueError(f"Unsupported URL scheme: {parsed.scheme!r}")

    expected_sha: str | None = None
    if args.sha256 is not None:
        expected_sha = args.sha256.strip().lower()
        if len(expected_sha) != 64 or any(c not in "0123456789abcdef" for c in expected_sha):
            raise ValueError(f"Invalid --sha256 hex digest: {args.sha256!r}")

    dest = Path(args.dest).expanduser()
    with tempfile.TemporaryDirectory(prefix="horoskopos-fetch-") as tmpdir:
        tmp_tar = Path(tmpdir) / "bundle.tar.gz"
        h = hashlib.sha256()
        with urllib.request.urlopen(args.url, timeout=60) as resp, tmp_tar.open("wb") as out:
            while chunk := resp.read(_CHUNK_SIZE):
                out.write(chunk)
                h.update(chunk)

        actual_sha = h.hexdigest()
        if expected_sha is not None and actual_sha != expected_sha:
            raise ValueError(
                f"SHA-256 mismatch for {args.url}: expected {expected_sha}, got {actual_sha}"
            )

        with tarfile.open(tmp_tar, "r:*") as tf:
            members = tf.getmembers()
            for member in members:
                _validate_tar_member(member)

            to_extract: list[tuple[tarfile.TarInfo, str]] = []
            seen_names: set[str] = set()
            for member in members:
                if not member.isreg():
                    continue
                leaf = PurePosixPath(member.name.replace("\\", "/")).name
                if not _is_tile_asset(leaf):
                    continue
                if leaf in seen_names:
                    raise ValueError(f"Duplicate asset filename in archive: {leaf!r}")
                seen_names.add(leaf)
                to_extract.append((member, leaf))

            if not to_extract:
                raise ValueError("Archive contained no .heph or .plan.json files")

            dest.mkdir(parents=True, exist_ok=True)
            dest_resolved = dest.resolve()

            for member, leaf in to_extract:
                target = (dest_resolved / leaf).resolve()
                if not target.is_relative_to(dest_resolved) or target.parent != dest_resolved:
                    raise ValueError(f"Refusing to extract outside destination: {leaf!r}")
                src_stream = tf.extractfile(member)
                if src_stream is None:
                    raise ValueError(f"Unable to read archive member: {member.name!r}")
                tmp_out = dest_resolved / f".{leaf}.tmp"
                try:
                    with src_stream, tmp_out.open("wb") as dst_fh:
                        shutil.copyfileobj(src_stream, dst_fh, length=_CHUNK_SIZE)
                    os.replace(tmp_out, target)
                except BaseException:
                    tmp_out.unlink(missing_ok=True)
                    raise

    print(f"Destination: {dest}")
    print(f"Extracted: {len(to_extract)} files")
    print(f"SHA-256: {actual_sha}")
    return 0


def cmd_status(_args: argparse.Namespace) -> int:
    try:
        from horoskopos._core import _resolve_dist_path
        from horoskopos_core import Ephemeris
    except ModuleNotFoundError:
        src_dir = str(Path(__file__).resolve().parents[1] / "src")
        if src_dir not in sys.path:
            sys.path.insert(0, src_dir)
        from horoskopos._core import _resolve_dist_path
        from horoskopos_core import Ephemeris

    dist_path = _resolve_dist_path()
    if dist_path.is_dir():
        heph_count = sum(1 for p in dist_path.iterdir() if p.is_file() and p.name.endswith(".heph"))
        plan_count = sum(
            1 for p in dist_path.iterdir() if p.is_file() and p.name.endswith(".plan.json")
        )
    else:
        heph_count = 1 if dist_path.is_file() else 0
        plan_count = 0

    print(f"Active path: {dist_path}")
    print(f"Files: {heph_count} .heph, {plan_count} .plan.json")

    with Ephemeris(dist_path) as eph:
        bodies = eph.bodies
        print(f"Bodies ({len(bodies)}):")
        for body in bodies:
            spans = eph.coverage(body)
            span_str = ", ".join(f"{lo:.1f}..{hi:.1f}" for lo, hi in spans)
            print(f"  {body}: {span_str}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Pack, fetch, and inspect HEPH2 ephemeris tile distributions."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_pack = sub.add_parser("pack", help="Bundle .heph and .plan.json files into a release tarball.")
    p_pack.add_argument(
        "--source",
        default=str(_DEFAULT_SOURCE),
        help=f"Source dist directory (default: {_DEFAULT_SOURCE})",
    )
    p_pack.add_argument(
        "--out-dir",
        default=str(_DEFAULT_OUT_DIR),
        help=f"Output directory for tarball and SHA256SUMS.txt (default: {_DEFAULT_OUT_DIR})",
    )
    p_pack.add_argument(
        "--version",
        default=_DEFAULT_VERSION,
        help=f"Release version tag without leading 'v' (default: {_DEFAULT_VERSION})",
    )
    p_pack.set_defaults(func=cmd_pack)

    p_fetch = sub.add_parser("fetch", help="Download, verify, and extract a tile release tarball.")
    p_fetch.add_argument("--url", required=True, help="Tarball URL to download.")
    p_fetch.add_argument("--sha256", default=None, help="Expected SHA-256 hex digest.")
    p_fetch.add_argument(
        "--dest",
        default=str(_default_cache_dist()),
        help="Destination directory (default: ~/.cache/horoskopos/dist)",
    )
    p_fetch.set_defaults(func=cmd_fetch)

    p_status = sub.add_parser(
        "status", help="Show active ephemeris path, file count, and per-body coverage."
    )
    p_status.set_defaults(func=cmd_status)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except Exception as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
