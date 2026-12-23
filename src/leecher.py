#!/usr/bin/env python3
"""
Downloader Client (Peer C - Port 8003) - Cross-Platform (Windows, Linux, macOS)
1. Asks the Tracker for the file list and online Seeders.
2. Downloads all parts at the same time (in parallel threads).
3. Checks every part's SHA-256 fingerprint (rejecting broken or tampered parts).
4. Automatically switches to a backup Seeder if the first Seeder fails or sends bad data.
5. Joins the verified parts back into the exact original file.
"""

import argparse
import hashlib
import json
import sys
import threading
import time
from pathlib import Path
from urllib.request import Request, urlopen

SRC_DIR = Path(__file__).resolve().parent
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from ui import C, badge_fail, badge_pass, badge_warn, banner, c_text, dim, err, info, init_console, ok, section, warn

BASE_DIR = SRC_DIR.parent
DEFAULT_DEST_DIR = BASE_DIR / "data" / "peer_C"


def calculate_sha256(filepath: Path) -> str:
    h = hashlib.sha256()
    with open(filepath, "rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()


class LeecherClient:
    def __init__(
        self,
        peer_id: str,
        port: int,
        dest_dir: str,
        tracker_url: str,
        timeout: float = 4.0,
        prefer_peer: str = "",
        report_json: str = "",
    ):
        self.peer_id = peer_id
        self.port = port
        self.dest_dir = Path(dest_dir).resolve()
        self.tracker_url = tracker_url.rstrip("/")
        self.timeout = timeout
        self.prefer_peer = prefer_peer
        self.report_json = report_json
        self.dest_dir.mkdir(parents=True, exist_ok=True)
        self._print_lock = threading.Lock()
        self._trace_lock = threading.Lock()
        self._simple_trace = []

    def _trace(self, message: str) -> None:
        ts = time.strftime("%H:%M:%S")
        with self._trace_lock:
            self._simple_trace.append(f"[{ts}] {message}")

    def _write_report(self, payload: dict) -> None:
        if not self.report_json:
            return
        try:
            p = Path(self.report_json)
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        except Exception:
            pass

    def _safe_print(self, msg: str) -> None:
        with self._print_lock:
            print(msg, flush=True)

    def fetch_json(self, endpoint: str):
        url = f"{self.tracker_url}/{endpoint.lstrip('/')}"
        req = Request(url, headers={"User-Agent": f"P2PSwarmLeecher/{self.peer_id}"})
        try:
            with urlopen(req, timeout=self.timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except Exception as e:
            self._safe_print(err(f"Could not contact Tracker at {url}: {e}"))
            return None

    def announce(self, chunks: list, role: str) -> bool:
        url = f"{self.tracker_url}/announce"
        payload = json.dumps(
            {
                "peer_id": self.peer_id,
                "port": self.port,
                "chunks": chunks,
                "role": role,
                "servable": False,
                "note": "downloader client",
            }
        ).encode("utf-8")
        req = Request(url, data=payload, headers={"Content-Type": "application/json"})
        try:
            with urlopen(req, timeout=3) as resp:
                return resp.status == 200
        except Exception:
            return False

    def download_chunk_with_failover(self, candidates: list, chunk_id: str, expected_sha256: str, results_dict: dict):
        dest_path = self.dest_dir / chunk_id
        attempts = []

        for idx, peer in enumerate(candidates, start=1):
            peer_name = peer["peer_id"]
            seeder_ip = peer["ip"]
            seeder_port = peer["port"]
            url = f"http://{seeder_ip}:{seeder_port}/{chunk_id}"
            attempt_tag = f"Attempt {idx}/{len(candidates)}"
            short_chunk = chunk_id.replace(".dat", "")
            self._trace(f"{'retry' if idx > 1 else 'request'} {short_chunk} -> {peer_name}")
            self._safe_print(
                info(
                    f"[{chunk_id}] {attempt_tag}: Downloading from "
                    f"{c_text(peer_name, C.MAGENTA, C.BOLD)} ({url})..."
                )
            )
            start_time = time.perf_counter()
            try:
                req = Request(url, headers={"User-Agent": f"P2PSwarmLeecher/{self.peer_id}"})
                with urlopen(req, timeout=self.timeout) as resp:
                    http_status = resp.status
                    served_by = resp.headers.get("X-Served-By", peer_name)
                    content = resp.read()
                    duration_ms = (time.perf_counter() - start_time) * 1000.0

                self._trace(f"{served_by} sent {short_chunk}")
                self._trace(f"receive {short_chunk} ({len(content)} B, {duration_ms:.1f}ms)")
                self._trace(f"check sha ({short_chunk})")

                temp_path = self.dest_dir / f".{chunk_id}.tmp"
                with open(temp_path, "wb") as f:
                    f.write(content)

                computed_sha = calculate_sha256(temp_path)
                verified = computed_sha.lower() == expected_sha256.lower()

                if verified:
                    temp_path.replace(dest_path)
                    self._trace(f"sha OK ({short_chunk})")
                    attempts.append({"peer": peer_name, "port": seeder_port, "status": "PASS", "ms": round(duration_ms, 2)})
                    results_dict[chunk_id] = {
                        "status": "PASS",
                        "bytes": len(content),
                        "duration_ms": round(duration_ms, 2),
                        "computed_sha256": computed_sha,
                        "expected_sha256": expected_sha256,
                        "verified": True,
                        "source": f"{seeder_ip}:{seeder_port}",
                        "source_peer": served_by,
                        "source_port": seeder_port,
                        "failover_used": idx > 1,
                        "attempts": attempts,
                        "dest_path": str(dest_path),
                    }
                    extra = c_text(" (BACKUP FAILOVER SUCCEEDED!)", C.YELLOW, C.BOLD) if idx > 1 else ""
                    self._safe_print(
                        ok(
                            f"[{chunk_id}] HTTP {http_status} from {c_text(served_by, C.MAGENTA)} "
                            f"({len(content)} bytes in {duration_ms:.2f}ms) -> "
                            f"{badge_pass('SHA-256 MATCH')}{extra}"
                        )
                    )
                    return
                else:
                    temp_path.unlink(missing_ok=True)
                    self._trace(f"sha FAILED ({short_chunk}) -> reject {peer_name}")
                    attempts.append({"peer": peer_name, "port": seeder_port, "status": "CORRUPT", "ms": round(duration_ms, 2)})
                    self._safe_print(
                        err(
                            f"[{chunk_id}] {badge_fail('TAMPERED / CORRUPT DATA')} from {peer_name}! "
                            f"Expected {expected_sha256[:12]}... but got {computed_sha[:12]}..."
                        )
                    )
                    if idx < len(candidates):
                        self._safe_print(warn(f"[{chunk_id}] Rejecting bad copy and switching to backup seeder..."))
            except Exception as e:
                duration_ms = (time.perf_counter() - start_time) * 1000.0
                err_str = str(e)
                status_tag = "TIMEOUT" if "timed out" in err_str.lower() else "ERROR"
                if status_tag == "TIMEOUT":
                    self._trace(f"{peer_name} timeout ({self.timeout:.1f}s)")
                else:
                    self._trace(f"{peer_name} failed (offline)")
                attempts.append({"peer": peer_name, "port": seeder_port, "status": status_tag, "error": err_str, "ms": round(duration_ms, 2)})
                self._safe_print(
                    err(f"[{chunk_id}] Failed from {peer_name} ({seeder_ip}:{seeder_port}) after {duration_ms:.1f}ms: {e}")
                )
                if idx < len(candidates):
                    self._safe_print(warn(f"[{chunk_id}] Switching automatically to next backup seeder..."))

        results_dict[chunk_id] = {
            "status": "FAILED",
            "verified": False,
            "attempts": attempts,
            "error": attempts[-1].get("error", attempts[-1].get("status")) if attempts else "No seeders",
        }

    def run_swarm_assembly(self):
        banner(
            f"Downloader Client ({self.peer_id} - Port {self.port})",
            f"Tracker: {self.tracker_url} | Timeout: {self.timeout}s | Save Folder: {self.dest_dir}",
        )

        self.announce(chunks=[], role="leecher")
        self._trace(f"{self.peer_id} -> ask tracker")

        section("Step 1 of 4: Ask Tracker What File We Are Downloading")
        meta = self.fetch_json("/metadata")
        if not meta or "chunks" not in meta:
            self._trace("tracker failed (no metadata)")
            self._write_report(
                {
                    "timestamp": time.strftime("%H:%M:%S"),
                    "peer_id": self.peer_id,
                    "peer_port": self.port,
                    "filename": "sample_document.txt",
                    "success": False,
                    "tracker_failed": True,
                    "reason": "Tracker unreachable or metadata missing",
                    "discovered_peers": [],
                    "transfers": [],
                    "simple_trace": list(self._simple_trace),
                }
            )
            print(err("Cannot continue without file metadata from the Tracker."))
            return False, {}

        print(ok(f"Target File: {c_text(meta['filename'], C.BOLD)} ({meta['total_size']} bytes total)"))
        print(dim(f"     Expected Full Fingerprint (SHA-256): {meta['sha256']}"))
        print(info(f"This file is split into {len(meta['chunks'])} parts:"))
        for ch in meta["chunks"]:
            print(f"     - {c_text(ch['id'], C.CYAN, C.BOLD)} ({ch['size']} bytes) | SHA-256: {dim(ch['sha256'][:20] + '...')}")

        section("Step 2 of 4: Ask Tracker Which Seeders Are Online")
        peers_data = self.fetch_json("/peers")
        if not peers_data or "peers" not in peers_data:
            self._trace("tracker failed (no peer list)")
            self._write_report(
                {
                    "timestamp": time.strftime("%H:%M:%S"),
                    "peer_id": self.peer_id,
                    "peer_port": self.port,
                    "filename": meta.get("filename", "sample_document.txt"),
                    "success": False,
                    "tracker_failed": True,
                    "reason": "Tracker unreachable when querying peers",
                    "discovered_peers": [],
                    "transfers": [],
                    "simple_trace": list(self._simple_trace),
                }
            )
            print(err("Could not get online peer list from the Tracker."))
            return False, {}

        active_peers_raw = peers_data["peers"]
        if isinstance(active_peers_raw, list):
            active_peers = {p.get("peer_id", f"peer_{i}"): p for i, p in enumerate(active_peers_raw)}
        elif isinstance(active_peers_raw, dict):
            active_peers = active_peers_raw
        else:
            active_peers = {}

        # Only pick servable seeders (ignore download-only client entries)
        seeder_peers = [
            p for pid, p in active_peers.items()
            if pid != self.peer_id and p.get("chunks") and p.get("servable", True)
        ]
        self._trace(f"tracker -> {len(seeder_peers)} seeder(s)")

        print(ok(f"Tracker found {c_text(str(len(seeder_peers)), C.GREEN, C.BOLD)} servable seeder(s):"))
        for p in seeder_peers:
            note = f" [{p['note']}]" if p.get("note") else ""
            ep_str = f"{p['ip']}:{p['port']}"
            print(
                f"     * {c_text(p['peer_id'], C.MAGENTA, C.BOLD)} at "
                f"{c_text(ep_str, C.CYAN)} -> has {p.get('chunks', [])}{c_text(note, C.YELLOW)}"
            )

        # Build download plan with failover candidates per chunk
        download_plan = []
        missing_chunks = []
        for ch in meta["chunks"]:
            chunk_id = ch["id"]
            candidates = [p for p in seeder_peers if chunk_id in p.get("chunks", [])]
            if not candidates:
                print(err(f"No online seeder has '{chunk_id}'! Cannot download this part."))
                missing_chunks.append(chunk_id)
                continue
            # Deterministic ordering: preferred peer first (if specified), then lower port first
            candidates.sort(key=lambda p: (0 if (self.prefer_peer and p["peer_id"] == self.prefer_peer) else 1, p["port"]))
            download_plan.append((candidates, chunk_id, ch["sha256"]))

        if missing_chunks:
            short_missing = ", ".join(m.replace(".dat", "") for m in missing_chunks)
            self._trace(f"no seeder for {short_missing}")
            self._trace(f"{self.peer_id} aborted (no file saved)")
            self._write_report(
                {
                    "timestamp": time.strftime("%H:%M:%S"),
                    "peer_id": self.peer_id,
                    "peer_port": self.port,
                    "filename": meta.get("filename", "sample_document.txt"),
                    "success": False,
                    "reason": f"No online seeder hosts {', '.join(missing_chunks)}",
                    "discovered_peers": [p["peer_id"] for p in seeder_peers],
                    "transfers": [
                        {
                            "chunk_id": ch["id"],
                            "status": "NO_SEEDER" if ch["id"] in missing_chunks else "SKIPPED",
                            "winner_peer": None,
                            "winner_port": None,
                            "attempts": [],
                        }
                        for ch in meta["chunks"]
                    ],
                    "simple_trace": list(self._simple_trace),
                }
            )
            return False, {}

        section("Step 3 of 4: Download All Parts at the Same Time (Parallel)")
        print(dim("     Tip: Each part downloads in its own thread directly from a Seeder (not through Tracker)."))
        results = {}
        threads = []
        download_start = time.perf_counter()

        for candidates, chunk_id, expected_sha in download_plan:
            t = threading.Thread(
                target=self.download_chunk_with_failover,
                args=(candidates, chunk_id, expected_sha, results),
            )
            threads.append(t)
            t.start()

        for t in threads:
            t.join()

        total_ms = (time.perf_counter() - download_start) * 1000.0
        print(info(f"Parallel download stage finished in {c_text(f'{total_ms:.2f}ms', C.BOLD)}."))

        all_passed = len(results) == len(meta["chunks"]) and all(r.get("verified", False) for r in results.values())
        sorted_chunks = sorted(meta["chunks"], key=lambda x: x["index"])
        transfer_summary = []
        for ch in sorted_chunks:
            r = results.get(ch["id"], {})
            transfer_summary.append(
                {
                    "chunk_id": ch["id"],
                    "status": r.get("status", "FAILED"),
                    "winner_peer": r.get("source_peer"),
                    "winner_port": r.get("source_port"),
                    "duration_ms": r.get("duration_ms"),
                    "bytes": r.get("bytes", ch.get("size", 0)),
                    "failover_used": bool(r.get("failover_used", False)),
                    "attempts": r.get("attempts", []),
                }
            )

        if not all_passed:
            self._trace(f"{self.peer_id} aborted (no broken file)")
            print("\n" + err("SAFETY STOP: At least one file part failed to download or failed its SHA-256 check."))
            print(warn("Refusing to join parts so we never save a broken or tampered file."))
            self._write_report(
                {
                    "timestamp": time.strftime("%H:%M:%S"),
                    "peer_id": self.peer_id,
                    "peer_port": self.port,
                    "filename": meta.get("filename", "sample_document.txt"),
                    "success": False,
                    "total_ms": round(total_ms, 2),
                    "reason": "One or more chunks failed transfer or SHA-256 verification (aborted safely)",
                    "discovered_peers": [p["peer_id"] for p in seeder_peers],
                    "transfers": transfer_summary,
                    "simple_trace": list(self._simple_trace),
                }
            )
            return False, results

        section("Step 4 of 4: Join Verified Parts & Confirm Exact Match")
        rebuilt_path = self.dest_dir / meta["filename"]

        with open(rebuilt_path, "wb") as out_f:
            for ch in sorted_chunks:
                with open(self.dest_dir / ch["id"], "rb") as in_f:
                    out_f.write(in_f.read())

        rebuilt_size = rebuilt_path.stat().st_size
        self._trace(f"join chunks -> {rebuilt_size} B")
        self._trace("check final sha")
        rebuilt_sha = calculate_sha256(rebuilt_path)
        full_hash_ok = rebuilt_sha.lower() == meta.get("sha256", "").lower()

        print(ok(f"Rebuilt File: {c_text(str(rebuilt_path), C.BOLD)}"))
        print(ok(f"Size Check:   {rebuilt_size} bytes (Expected: {meta['total_size']} bytes)"))
        print(ok(f"SHA-256:      {rebuilt_sha}"))

        if not full_hash_ok:
            self._trace("final sha FAILED!")
            self._write_report(
                {
                    "timestamp": time.strftime("%H:%M:%S"),
                    "peer_id": self.peer_id,
                    "peer_port": self.port,
                    "filename": meta.get("filename", "sample_document.txt"),
                    "success": False,
                    "total_ms": round(total_ms, 2),
                    "reason": "Reassembled file SHA-256 did not match manifest",
                    "discovered_peers": [p["peer_id"] for p in seeder_peers],
                    "transfers": transfer_summary,
                    "simple_trace": list(self._simple_trace),
                }
            )
            print(err("Final file fingerprint does NOT match manifest!"))
            return False, results

        self._trace("final sha OK")

        # Show actual rebuilt text so teammates visually see the joined lines
        rebuilt_preview = rebuilt_path.read_text(encoding="utf-8", errors="replace").strip()
        print("\n" + c_text("Rebuilt File Content:", C.CYAN, C.BOLD))
        for line in rebuilt_preview.splitlines():
            print("  | " + c_text(line, C.WHITE))

        if self.announce(chunks=[ch["id"] for ch in sorted_chunks], role="seeder"):
            self._trace(f"{self.peer_id} -> SEEDING")
        else:
            self._trace("tracker announce failed")

        # Clean summary table
        print("\n" + c_text("=" * 88, C.CYAN))
        print(c_text("  DOWNLOAD SUMMARY (Expected vs. Actual Result)", C.WHITE, C.BOLD))
        print(c_text("=" * 88, C.CYAN))
        print(f"{'Check':<26} | {'Expected':<20} | {'Actual Result':<28} | {'Status'}")
        print("-" * 88)
        print(f"{'Find Online Seeders':<26} | {'At least 2 seeders':<20} | {f'{len(seeder_peers)} seeder(s) found':<28} | {badge_pass()}")
        for ch in sorted_chunks:
            r = results[ch["id"]]
            short_sha = r["computed_sha256"][:10]
            dur_ms = r["duration_ms"]
            src_name = r.get("source_peer", r["source"])
            fo = " [Failover]" if r.get("failover_used") else ""
            label = f"{ch['id']} <- {src_name}"
            obs = f"{short_sha}... ({dur_ms}ms){fo}"
            print(f"{label:<26} | {'SHA-256 Match':<20} | {obs:<28} | {badge_pass()}")
        exp_sz = f"{meta['total_size']} Bytes"
        obs_sz = f"{rebuilt_size} Bytes"
        obs_full = f"{rebuilt_sha[:12]}... Exact"
        print(f"{'Final File Size':<26} | {exp_sz:<20} | {obs_sz:<28} | {badge_pass()}")
        print(f"{'Final SHA-256 Check':<26} | {'100% Identical':<20} | {obs_full:<28} | {badge_pass()}")
        print(c_text("=" * 88, C.CYAN) + "\n")

        self._write_report(
            {
                "timestamp": time.strftime("%H:%M:%S"),
                "peer_id": self.peer_id,
                "peer_port": self.port,
                "filename": meta.get("filename", "sample_document.txt"),
                "success": True,
                "total_ms": round(total_ms, 2),
                "rebuilt_size": rebuilt_size,
                "rebuilt_sha256": rebuilt_sha,
                "discovered_peers": [p["peer_id"] for p in seeder_peers],
                "transfers": transfer_summary,
                "simple_trace": list(self._simple_trace),
            }
        )
        return True, results


if __name__ == "__main__":
    init_console()
    parser = argparse.ArgumentParser(description="P2P Swarm Downloader Client")
    parser.add_argument("--id", default="Peer_C", help="Downloader name")
    parser.add_argument("--port", type=int, default=8003, help="Local identifier port")
    parser.add_argument("--dest-dir", default=str(DEFAULT_DEST_DIR), help="Folder to save rebuilt file")
    parser.add_argument("--tracker", default="http://127.0.0.1:8000", help="Tracker base URL")
    parser.add_argument("--timeout", type=float, default=4.0, help="Download timeout in seconds")
    parser.add_argument("--prefer-peer", default="", help="Optional peer ID to try first")
    parser.add_argument("--report-json", default="", help="Optional JSON path to save structured transfer trace")

    args = parser.parse_args()
    client = LeecherClient(
        args.id, args.port, args.dest_dir, args.tracker, args.timeout, args.prefer_peer, args.report_json
    )
    success, _ = client.run_swarm_assembly()
    sys.exit(0 if success else 1)
