"""Import permitted source photography into the local media library.

Copies only the paths listed in public/SOURCE_MEDIA_MANIFEST.json (refreshed on demand from the
archive's GitHub tree) into `public/images/source/<original path>`, so the resolver can prefer real
venue photography over the designed brand plates.

The archive itself is never hard-coded: it is private source material, so the operator supplies it
once as `--repo owner/repo` or as `TPO_SOURCE_ARCHIVE`. The manifest records only what is needed to
verify an import afterwards (paths, sizes, hashes, dates).

Usage:
    python scripts/import_source_media.py --list                  # show what is available
    python scripts/import_source_media.py --github                # download everything listed
    python scripts/import_source_media.py --github --only restaurants/Nobu --force
    python scripts/import_source_media.py --source C:/path/to/archive   # local checkout
    python scripts/import_source_media.py --refresh-manifest --repo owner/repo

Reuse rights for source photography are NOT established by this script. Confirm rights with each
venue or photographer before commercial publication.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys
import urllib.error
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / "public"
MANIFEST = PUBLIC / "SOURCE_MEDIA_MANIFEST.json"
DEST = PUBLIC / "images" / "source"
REPORT = DEST / "IMPORT_REPORT.json"
BRANCH = os.environ.get("TPO_SOURCE_ARCHIVE_BRANCH", "master").strip() or "master"
ARCHIVE_ENV = "TPO_SOURCE_ARCHIVE"
UA = {"User-Agent": "ThePrivilegeOfficeAssetImporter/2.0"}
MIN_BYTES = 4096
MAX_BYTES = 14_000_000
ALLOWED = {".jpg", ".jpeg", ".png", ".webp"}


def archive_repo(explicit: str = "") -> str:
    """Resolve the source archive as `owner/repo`.

    No third-party repository is hard-coded: the archive is private source material, so the operator
    supplies it once — as `--repo owner/repo`, as `TPO_SOURCE_ARCHIVE`, or in the manifest written by
    an earlier run — and this script records file hashes so the import stays verifiable.
    """
    candidates = [explicit, os.environ.get(ARCHIVE_ENV, "")]
    if MANIFEST.exists():
        try:
            candidates.append(str(json.loads(MANIFEST.read_text(encoding="utf-8")).get("source_archive", "")))
        except json.JSONDecodeError:
            pass
    for candidate in candidates:
        value = str(candidate or "").strip().strip("/")
        if value:
            return value
    raise SystemExit(
        "No source archive configured.\n"
        f"Set {ARCHIVE_ENV}=owner/repo (the archive you hold rights to) or pass --repo owner/repo.\n"
        "See docs/CATALOG_PROVENANCE.md for what is recorded for verification."
    )


def read_manifest() -> dict:
    if not MANIFEST.exists():
        return {"paths": []}
    try:
        return json.loads(MANIFEST.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise SystemExit(f"Manifest is not valid JSON: {exc}") from exc


def refresh_manifest(repo: str, write: bool = True) -> list[str]:
    """Read the GitHub tree and keep only image paths under public/images."""
    tree_api = f"https://api.github.com/repos/{repo}/git/trees/{BRANCH}?recursive=1"
    request = urllib.request.Request(tree_api, headers=UA)
    with urllib.request.urlopen(request, timeout=45) as response:
        tree = json.load(response).get("tree", [])
    paths = [
        node["path"][len("public/images/"):]
        for node in tree
        if node.get("type") == "blob"
        and node["path"].startswith("public/images/")
        and Path(node["path"]).suffix.lower() in ALLOWED
    ]
    paths.sort()
    if write:
        data = read_manifest()
        data.update({"source_archive": repo, "branch": BRANCH, "paths": paths,
                     "refreshed_at": datetime.now(UTC).isoformat(timespec="seconds")})
        MANIFEST.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return paths


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(131072), b""):
            h.update(chunk)
    return h.hexdigest()


def copy_local(source_root: Path, relative: str, target: Path) -> bool:
    origin = source_root / "public" / "images" / relative
    if not origin.exists():
        origin = source_root / relative
    if not origin.exists():
        print(f"[skip:missing] {relative}")
        return False
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(origin, target)
    return True


def download(relative: str, target: Path, raw_base: str) -> bool:
    request = urllib.request.Request(f"{raw_base}/{relative}", headers=UA)
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            payload = response.read(MAX_BYTES)
    except urllib.error.HTTPError as exc:
        print(f"[skip:http {exc.code}] {relative}")
        return False
    except Exception as exc:  # network, TLS, timeout
        print(f"[skip:{type(exc).__name__}] {relative}")
        return False
    if len(payload) < MIN_BYTES:
        print(f"[skip:too small {len(payload)}B] {relative}")
        return False
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(payload)
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--github", action="store_true", help="Download listed paths from the configured source archive.")
    parser.add_argument("--repo", default="", help="Archive as owner/repo (else TPO_SOURCE_ARCHIVE, else the manifest).")
    parser.add_argument("--source", default="", help="Copy from a local archive checkout instead.")
    parser.add_argument("--only", default="", help="Comma separated path prefixes, e.g. restaurants/Nobu,hotels.")
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--force", action="store_true", help="Re-import files that already exist.")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--list", action="store_true")
    parser.add_argument("--refresh-manifest", action="store_true")
    parser.add_argument("--dest", default=str(DEST))
    args = parser.parse_args()

    repo = archive_repo(args.repo)
    raw_base = f"https://raw.githubusercontent.com/{repo}/{BRANCH}/public/images"

    if args.refresh_manifest:
        paths = refresh_manifest(repo, write=True)
        print(f"manifest refreshed: {len(paths)} image paths -> {MANIFEST}")
        if not (args.github or args.source or args.list):
            return 0

    data = read_manifest()
    paths: list[str] = list(data.get("paths", []))
    if not paths:
        print("Manifest has no paths. Run with --refresh-manifest first.", file=sys.stderr)
        return 2

    filters = [f.strip() for f in args.only.split(",") if f.strip()]
    if filters:
        paths = [p for p in paths if any(p.startswith(f) or f"/{f}/" in f"/{p}" for f in filters)]
    if args.limit:
        paths = paths[: args.limit]

    if args.list:
        print(f"{len(paths)} paths available")
        for p in paths[:60]:
            print("  ", p)
        if len(paths) > 60:
            print(f"   ... {len(paths) - 60} more")
        return 0

    if not args.github and not args.source:
        print("Choose an import source: --github, --source <dir> or --refresh-manifest.", file=sys.stderr)
        return 2

    dest_root = Path(args.dest)
    source_root = Path(args.source) if args.source else None
    if source_root and not source_root.exists():
        print(f"Source checkout not found: {source_root}", file=sys.stderr)
        return 2
    if args.dry_run:
        print(f"[dry-run] would import {len(paths)} files into {dest_root}")
        for p in paths[:20]:
            print("  ", p)
        return 0

    imported, skipped, total_bytes, records = 0, 0, 0, []
    for index, relative in enumerate(paths, 1):
        target = dest_root / relative
        if target.exists() and not args.force:
            skipped += 1
            continue
        ok = copy_local(source_root, relative, target) if source_root else download(relative, target, raw_base)
        if ok:
            imported += 1
            size = target.stat().st_size
            total_bytes += size
            records.append({"path": relative, "bytes": size, "sha256": sha256(target)[:16]})
        else:
            skipped += 1
        if index % 25 == 0:
            print(f"  progress {index}/{len(paths)} imported={imported} skipped={skipped}")

    if records:
        previous = {}
        if REPORT.exists():
            try:
                previous = json.loads(REPORT.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                previous = {}
        merged = {row["path"]: row for row in previous.get("files", [])}
        for row in records:
            merged[row["path"]] = row
        REPORT.parent.mkdir(parents=True, exist_ok=True)
        REPORT.write_text(json.dumps({
            "source_archive": repo, "branch": BRANCH,
            "imported_at": datetime.now(UTC).isoformat(timespec="seconds"),
            "rights": "Unverified: confirm reuse permission with each venue or photographer before publication.",
            "files": sorted(merged.values(), key=lambda r: r["path"]),
        }, indent=2) + "\n", encoding="utf-8")

    print(f"\nimported={imported} skipped={skipped} bytes={total_bytes} ({total_bytes / 1_048_576:.1f} MB)")
    print(f"destination: {dest_root}")
    if records:
        print(f"report: {REPORT}")
    print("Set TPO_ASSET_MODE=local (default) to serve imported source photography at /media/source/...")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

