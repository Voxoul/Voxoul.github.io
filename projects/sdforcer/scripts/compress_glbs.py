#!/usr/bin/env python3
"""Compress GLB files for web display using WebP + Draco (topology preserved)."""
import argparse
import glob
import json
import os
import shutil
import struct
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor, as_completed


def find_gltf_transform() -> list[str]:
    direct = shutil.which("gltf-transform")
    if direct:
        return [direct]
    for base in (os.path.expanduser("~/.npm/_npx"), "/tmp"):
        if os.path.isdir(base):
            hits = glob.glob(
                os.path.join(base, "**/node_modules/.bin/gltf-transform"),
                recursive=True,
            )
            if hits:
                return [hits[0]]
    return ["npx", "--yes", "@gltf-transform/cli"]


def verify_glb(path: str) -> dict:
    size = os.path.getsize(path)
    with open(path, "rb") as f:
        hdr = f.read(12)
        if len(hdr) != 12:
            raise ValueError(f"Truncated GLB header: {path}")
        magic, ver, length = struct.unpack("<III", hdr)
        if magic != 0x46546C67 or ver != 2 or length != size:
            raise ValueError(f"Invalid GLB v2 header: {path}")
        chunk_hdr = f.read(8)
        if len(chunk_hdr) != 8:
            raise ValueError(f"Truncated JSON chunk header: {path}")
        chunk_len, chunk_type = struct.unpack("<II", chunk_hdr)
        if chunk_type != 0x4E4F534A:
            raise ValueError(f"Missing JSON chunk: {path}")
        return json.loads(f.read(chunk_len).decode("utf-8"))


def is_already_draco(path: str) -> bool:
    meta = verify_glb(path)
    return "KHR_draco_mesh_compression" in meta.get("extensionsUsed", [])


def run_cli(cli: list[str], *args: str) -> None:
    res = subprocess.run(cli + list(args), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"Command failed: {' '.join(args)}\n{res.stderr}")


def compress_one(
    cli: list[str],
    path: str,
    quality: int,
    pos_bits: int,
    norm_bits: int,
    uv_bits: int,
    force: bool,
) -> tuple[str, int, int, str]:
    orig_size = os.path.getsize(path)
    if not force and is_already_draco(path):
        return (path, orig_size, orig_size, "SKIP (already Draco)")

    with tempfile.TemporaryDirectory(prefix="glb_opt_") as td:
        step1 = os.path.join(td, "step1.glb")
        step2 = os.path.join(td, "step2.glb")
        run_cli(cli, "webp", path, step1, "--quality", str(quality))
        run_cli(
            cli,
            "draco",
            step1,
            step2,
            "--quantize-position", str(pos_bits),
            "--quantize-normal", str(norm_bits),
            "--quantize-texcoord", str(uv_bits),
        )
        verify_glb(step2)
        new_size = os.path.getsize(step2)
        if new_size < orig_size:
            shutil.move(step2, path)
            return (path, orig_size, new_size, "OK")
        return (path, orig_size, orig_size, "SKIP (not smaller)")


def collect_glbs(inputs: list[str]) -> list[str]:
    files: list[str] = []
    for item in inputs:
        if os.path.isfile(item) and item.lower().endswith(".glb"):
            files.append(item)
        elif os.path.isdir(item):
            files.extend(glob.glob(os.path.join(item, "**", "*.glb"), recursive=True))
    return sorted(set(files))


def main() -> None:
    parser = argparse.ArgumentParser(description="Batch compress GLB files with WebP + Draco.")
    parser.add_argument("paths", nargs="+", help="GLB files or directories to scan recursively")
    parser.add_argument("--quality", type=int, default=90, help="WebP quality (default: 90)")
    parser.add_argument("--pos-bits", type=int, default=14, help="Draco position quantization bits (default: 14)")
    parser.add_argument("--norm-bits", type=int, default=10, help="Draco normal quantization bits (default: 10)")
    parser.add_argument("--uv-bits", type=int, default=12, help="Draco texcoord quantization bits (default: 12)")
    parser.add_argument("--workers", type=int, default=4, help="Parallel workers (default: 4)")
    parser.add_argument("--force", action="store_true", help="Re-compress even if already Draco")
    args = parser.parse_args()

    cli = find_gltf_transform()
    targets = collect_glbs(args.paths)
    if not targets:
        print("No .glb files found.")
        return

    before_total = after_total = 0
    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        futs = [
            ex.submit(
                compress_one,
                cli,
                p,
                args.quality,
                args.pos_bits,
                args.norm_bits,
                args.uv_bits,
                args.force,
            )
            for p in targets
        ]
        for fut in as_completed(futs):
            path, before, after, status = fut.result()
            before_total += before
            after_total += after
            print(f"[{status}] {path}: {before / 1e6:.2f} MB -> {after / 1e6:.2f} MB")

    print(
        f"\nTotal: {before_total / 1e6:.1f} MB -> {after_total / 1e6:.1f} MB "
        f"(saved {(before_total - after_total) / 1e6:.1f} MB)"
    )


if __name__ == "__main__":
    main()
