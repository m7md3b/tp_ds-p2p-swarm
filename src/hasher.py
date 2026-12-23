#!/usr/bin/env python3
"""
File Splitter & Fingerprint (SHA-256) Generator - Cross-Platform (Windows, Linux, macOS)
Splits the sample file into 2 parts (chunks) and writes a manifest with SHA-256 fingerprints.
"""

import hashlib
import json
import sys
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parent
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from ui import C, c_text, dim, init_console, ok

BASE_DIR = SRC_DIR.parent
DATA_DIR = BASE_DIR / "data"
ORIGINAL_FILE = DATA_DIR / "original_file.txt"
PEER_A_DIR = DATA_DIR / "peer_A"
PEER_B_DIR = DATA_DIR / "peer_B"
PEER_C_DIR = DATA_DIR / "peer_C"
MANIFEST_PATH = DATA_DIR / "manifest.json"


def calculate_sha256(filepath: Path) -> str:
    h = hashlib.sha256()
    with open(filepath, "rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()


def setup_benchmark_payload(quiet: bool = False) -> dict:
    for d in (DATA_DIR, PEER_A_DIR, PEER_B_DIR, PEER_C_DIR):
        d.mkdir(parents=True, exist_ok=True)

    # Unix LF (\n) ensures exact same byte sizes and SHA-256 hashes on Windows and Linux.
    part1_content = "[Part 1] Distributed Systems P2P File Distribution Swarm - Multi-Node Cluster Initialized.\n"
    part2_content = "[Part 2] Verified Parallel Peer-to-Peer Chunk Assembly and SHA-256 Cryptographic Integrity.\n"

    with open(ORIGINAL_FILE, "w", encoding="utf-8", newline="\n") as f:
        f.write(part1_content + part2_content)

    chunk1_path = PEER_A_DIR / "chunk_01.dat"
    with open(chunk1_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(part1_content)

    chunk2_path = PEER_B_DIR / "chunk_02.dat"
    with open(chunk2_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(part2_content)

    orig_sha = calculate_sha256(ORIGINAL_FILE)
    c1_sha = calculate_sha256(chunk1_path)
    c2_sha = calculate_sha256(chunk2_path)

    manifest = {
        "filename": "sample_document.txt",
        "total_size": ORIGINAL_FILE.stat().st_size,
        "sha256": orig_sha,
        "chunk_count": 2,
        "chunks": [
            {
                "id": "chunk_01.dat",
                "index": 1,
                "size": chunk1_path.stat().st_size,
                "sha256": c1_sha,
                "seeder": "Peer_A",
                "port": 8001,
            },
            {
                "id": "chunk_02.dat",
                "index": 2,
                "size": chunk2_path.stat().st_size,
                "sha256": c2_sha,
                "seeder": "Peer_B",
                "port": 8002,
            },
        ],
    }

    with open(MANIFEST_PATH, "w", encoding="utf-8", newline="\n") as f:
        json.dump(manifest, f, indent=2)

    if not quiet:
        print(ok(f"Original file ready: {c_text('sample_document.txt', C.BOLD)} ({manifest['total_size']} bytes)"))
        print(dim(f"     Fingerprint (SHA-256): {orig_sha}"))
        print(ok(f"Part 1 saved for Peer_A: {c_text('chunk_01.dat', C.CYAN)} ({manifest['chunks'][0]['size']} bytes)"))
        print(dim(f"     Fingerprint (SHA-256): {c1_sha}"))
        print(ok(f"Part 2 saved for Peer_B: {c_text('chunk_02.dat', C.CYAN)} ({manifest['chunks'][1]['size']} bytes)"))
        print(dim(f"     Fingerprint (SHA-256): {c2_sha}"))
        print(ok(f"Manifest written:        {MANIFEST_PATH}"))
    return manifest


if __name__ == "__main__":
    init_console()
    setup_benchmark_payload()
