#!/usr/bin/env python3
"""Prune superseded BuildStream artifact refs and unreferenced CAS objects.

Runs inside the bst2 image with access to the project and the persistent
BuildStream cache. Active artifact refs are computed from the current graph for
the requested target elements; every other artifact ref is superseded. CAS
blobs reachable from remaining artifacts and all cached source metadata are
kept so later builds still reuse cached sources.
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

from buildstream._protos.build.bazel.remote.execution.v2 import remote_execution_pb2
from buildstream._protos.buildstream.v2 import artifact_pb2, source_pb2

HEX64 = re.compile(r"^[0-9a-f]{64}$")


def project_name(project_root: Path) -> str:
    for line in (project_root / "project.conf").read_text(encoding="utf-8").splitlines():
        match = re.match(r"^name:\s*['\"]?([^'\"\s#]+)", line)
        if match:
            return match.group(1)
    raise SystemExit("cannot determine project name from project.conf")


def artifact_ref(name: str, key: str, base_project: str) -> str | None:
    if not HEX64.match(key):
        return None
    parts = name.split(":")
    if len(parts) == 1:
        project, element = base_project, parts[0]
    else:
        project, element = parts[-2].removesuffix(".bst"), parts[-1]
    element = element.removesuffix(".bst").replace("/", "-")
    element = "".join(c if (c.isalnum() or c in "-._") else "_" for c in element)
    return f"{project}/{element}/{key}"


def active_refs(args: argparse.Namespace) -> set[str]:
    # Resolve desktop and server graphs: the server option changes the cache
    # keys of fork elements that conditionally depend on it, and both sets of
    # artifacts must survive a prune because CI builds and pushes all four
    # images from the same persistent cache.
    refs: set[str] = set()
    base = project_name(args.project_root)
    for server in ("false", "true"):
        command = [
            "bst", "--no-colors", "--no-interactive",
            "--config", args.config,
            "-o", "gaming", args.gaming,
            "-o", "server", server,
            "-o", "secure_boot_signing", args.secure_boot_signing,
            "show", "--deps", "all", "--format", "%{name}=%{full-key}",
            *args.target,
        ]
        result = subprocess.run(command, cwd=args.project_root, text=True, capture_output=True)
        if result.returncode != 0:
            sys.stderr.write(result.stdout)
            sys.stderr.write(result.stderr)
            raise SystemExit(f"bst show failed with exit code {result.returncode}")
        for line in result.stdout.splitlines():
            name, separator, key = line.partition("=")
            if not separator:
                continue
            ref = artifact_ref(name.strip(), key.strip(), base)
            if ref:
                refs.add(ref)
    if not refs:
        raise SystemExit("no active artifact refs were resolved; refusing to prune")
    return refs


def expand_active_refs(cache: Path, active: set[str]) -> None:
    """Keep weak-key aliases of active elements alongside their strong refs."""
    refs_dir = cache / "artifacts" / "refs"
    for ref in list(active):
        path = refs_dir / ref
        if not path.is_file():
            continue
        proto = artifact_pb2.Artifact()
        proto.ParseFromString(path.read_bytes())
        if HEX64.match(proto.weak_key):
            parent = ref.rsplit("/", 1)[0]
            active.add(f"{parent}/{proto.weak_key}")


def prune_refs(cache: Path, active: set[str], dry_run: bool) -> tuple[int, int]:
    refs_dir = cache / "artifacts" / "refs"
    if not refs_dir.is_dir():
        return 0, 0
    removed = 0
    total = 0
    for path in sorted(refs_dir.rglob("*")):
        if path.is_dir():
            continue
        total += 1
        rel = path.relative_to(refs_dir).as_posix()
        if rel not in active:
            removed += 1
            if not dry_run:
                path.unlink()
    if not dry_run:
        for directory in sorted((p for p in refs_dir.rglob("*") if p.is_dir()), key=lambda p: len(p.parts), reverse=True):
            try:
                directory.rmdir()
            except OSError:
                pass
    return removed, total


def cas_blob(cache: Path, digest_hash: str) -> Path:
    return cache / "cas" / "objects" / digest_hash[:2] / digest_hash[2:]


def mark_tree(cache: Path, digest_hash: str, reachable: set[str], seen_dirs: set[str]) -> None:
    if not digest_hash or digest_hash in seen_dirs:
        return
    blob = cas_blob(cache, digest_hash)
    if not blob.is_file():
        raise FileNotFoundError(f"active directory blob missing: {digest_hash}")
    reachable.add(digest_hash)
    seen_dirs.add(digest_hash)
    directory = remote_execution_pb2.Directory()
    directory.ParseFromString(blob.read_bytes())
    for file_node in directory.files:
        if file_node.digest.hash:
            reachable.add(file_node.digest.hash)
    for child in directory.directories:
        mark_tree(cache, child.digest.hash, reachable, seen_dirs)


def mark_digest(cache: Path, digest, reachable: set[str], seen_dirs: set[str], *, directory: bool) -> None:
    if not getattr(digest, "hash", ""):
        return
    if directory:
        mark_tree(cache, digest.hash, reachable, seen_dirs)
    else:
        reachable.add(digest.hash)


def collect_reachable(cache: Path, active: set[str]) -> set[str]:
    reachable: set[str] = set()
    seen_dirs: set[str] = set()
    refs_dir = cache / "artifacts" / "refs"
    for ref in sorted(active):
        path = refs_dir / ref
        if not path.is_file():
            continue
        proto = artifact_pb2.Artifact()
        proto.ParseFromString(path.read_bytes())
        for field in ("files", "buildtree", "sources", "buildroot"):
            mark_digest(cache, getattr(proto, field), reachable, seen_dirs, directory=True)
        for field in ("public_data", "low_diversity_meta", "high_diversity_meta"):
            mark_digest(cache, getattr(proto, field), reachable, seen_dirs, directory=False)
        for log in proto.logs:
            mark_digest(cache, log.digest, reachable, seen_dirs, directory=False)
        for sandbox_digest in proto.buildsandbox.subsandbox_digests:
            mark_digest(cache, sandbox_digest, reachable, seen_dirs, directory=True)
    # Keep all cached source trees (including stale source metadata) referenced
    # by CAS; artifact pruning must never break source cache reuse.
    for pattern in ("elementsources/*", "source_protos/*/*"):
        for path in sorted(cache.glob(pattern)):
            if path.is_file():
                proto = source_pb2.Source()
                proto.ParseFromString(path.read_bytes())
                mark_digest(cache, proto.files, reachable, seen_dirs, directory=True)
    return reachable


def prune_cas(cache: Path, reachable: set[str], dry_run: bool) -> tuple[int, int]:
    objects = cache / "cas" / "objects"
    if not objects.is_dir():
        return 0, 0
    removed = 0
    total = 0
    for shard in sorted(objects.iterdir()):
        if not shard.is_dir():
            continue
        for blob in sorted(shard.iterdir()):
            if not blob.is_file():
                continue
            total += 1
            digest_hash = shard.name + blob.name
            if digest_hash not in reachable:
                removed += 1
                if not dry_run:
                    blob.unlink()
        if not dry_run:
            try:
                shard.rmdir()
            except OSError:
                pass
    return removed, total


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", type=Path, default=Path("/root/.cache/buildstream"))
    parser.add_argument("--project-root", type=Path, default=Path("/src"))
    parser.add_argument("--config", default="/src/ci/buildstream.conf")
    parser.add_argument("--gaming", default="true")
    parser.add_argument("--secure-boot-signing", default="true")
    parser.add_argument("--target", action="append", default=[])
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    if not args.target:
        args.target = ["oci/bluefin.bst", "oci/bluefin-nvidia.bst"]
    if not args.cache.is_dir():
        raise SystemExit(f"BuildStream cache does not exist: {args.cache}")

    active = active_refs(args)
    expand_active_refs(args.cache, active)
    reachable = collect_reachable(args.cache, active)

    removed, total = prune_refs(args.cache, active, args.dry_run)
    cas_removed, cas_total = prune_cas(args.cache, reachable, args.dry_run)
    verb = "would remove" if args.dry_run else "removed"
    print(
        f"BuildStream cache prune: {verb} {removed}/{total} stale artifact refs "
        f"and {cas_removed}/{cas_total} unreferenced CAS blobs"
    )


if __name__ == "__main__":
    main()
