#!/usr/bin/env python3
"""
Seeder Node Server (Any Port: 8001, 8002, 8004, ...) - Cross-Platform (Windows, Linux, macOS)
Hosts one or more file parts and sends them directly to downloaders over HTTP.
Supports optional simulation flags for educational testing:
  --delay <seconds>   Simulates a slow/congested peer
  --corrupt           Simulates data corruption / tampering during transfer
"""

import argparse
import hashlib
import json
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.request import Request, urlopen

PEER_METRICS = {
    "transfers_completed": 0,
    "bytes_served": 0,
    "not_found_requests": 0,
    "requests_log": [],
}
METRICS_LOCK = threading.Lock()


def calculate_sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class ReusableThreadingHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True

    def handle_error(self, request, client_address):
        exc = sys.exc_info()[1]
        if isinstance(exc, (BrokenPipeError, ConnectionResetError, ConnectionAbortedError)):
            return
        super().handle_error(request, client_address)


class PeerRequestHandler(BaseHTTPRequestHandler):
    data_dir = Path(".")
    peer_id = "Peer_Generic"
    delay_seconds = 0.0
    corrupt_mode = False

    def _send_cors_headers(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, HEAD, OPTIONS")

    def log_message(self, format, *args):
        pass

    def do_OPTIONS(self):
        self.send_response(204)
        self._send_cors_headers()
        self.end_headers()

    def do_GET(self):
        rel_path = self.path.lstrip("/").split("?")[0]
        if not rel_path or rel_path in ("index.html", "status"):
            self.render_peer_status()
            return
        if rel_path == "health":
            payload = f"OK - {self.peer_id} Online\n".encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(payload)))
            self._send_cors_headers()
            self.end_headers()
            self.wfile.write(payload)
            return

        # Optional artificial delay for slow-network / timeout testing
        if self.delay_seconds > 0:
            print(
                f"[{time.strftime('%H:%M:%S')}] [{self.peer_id}] Simulating slow link ({self.delay_seconds:.1f}s delay) for '{rel_path}'...",
                flush=True,
            )
            time.sleep(self.delay_seconds)

        base_resolved = self.data_dir.resolve()
        target_file = (base_resolved / rel_path).resolve()
        if base_resolved not in target_file.parents or not target_file.is_file():
            with METRICS_LOCK:
                PEER_METRICS["not_found_requests"] += 1
            msg = f"404 Not Found: File part '{rel_path}' is not on {self.peer_id}\n".encode("utf-8")
            self.send_response(404)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(msg)))
            self._send_cors_headers()
            self.end_headers()
            self.wfile.write(msg)
            print(
                f"[{time.strftime('%H:%M:%S')}] [{self.peer_id}] 404 NOT FOUND '{rel_path}' <- {self.client_address[0]}",
                flush=True,
            )
            return

        data = target_file.read_bytes()
        if self.corrupt_mode and data:
            # Flip first byte to simulate corruption / tampering in transit
            corrupted = bytearray(data)
            corrupted[0] ^= 0xFF
            data = bytes(corrupted)
            print(
                f"[{time.strftime('%H:%M:%S')}] [{self.peer_id}] CORRUPT MODE: Tampered 1 byte of '{target_file.name}' before sending!",
                flush=True,
            )

        file_size = len(data)
        file_sha256 = calculate_sha256_bytes(data)

        self.send_response(200)
        self.send_header("Content-Type", "application/octet-stream")
        self.send_header("Content-Disposition", f'attachment; filename="{target_file.name}"')
        self.send_header("Content-Length", str(file_size))
        self.send_header("X-Chunk-SHA256", file_sha256)
        self.send_header("X-Served-By", self.peer_id)
        self._send_cors_headers()
        self.end_headers()
        self.wfile.write(data)

        with METRICS_LOCK:
            PEER_METRICS["transfers_completed"] += 1
            PEER_METRICS["bytes_served"] += file_size
            PEER_METRICS["requests_log"].append(
                {
                    "time": time.strftime("%Y-%m-%d %H:%M:%S"),
                    "client": self.client_address[0],
                    "chunk": target_file.name,
                    "bytes": file_size,
                }
            )

        print(
            f"[{time.strftime('%H:%M:%S')}] [{self.peer_id}] SENT '{target_file.name}' ({file_size} B) -> {self.client_address[0]}",
            flush=True,
        )

    def render_peer_status(self):
        files = sorted(f.name for f in self.data_dir.iterdir() if f.is_file())
        with METRICS_LOCK:
            status = {
                "peer_id": self.peer_id,
                "port": self.server.server_port,
                "hosted_chunks": files,
                "transfers_completed": PEER_METRICS["transfers_completed"],
                "bytes_served": PEER_METRICS["bytes_served"],
                "not_found_requests": PEER_METRICS["not_found_requests"],
                "delay_seconds": self.delay_seconds,
                "corrupt_mode": self.corrupt_mode,
            }
        data_bytes = json.dumps(status, indent=2).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data_bytes)))
        self._send_cors_headers()
        self.end_headers()
        self.wfile.write(data_bytes)


def announce_to_tracker(tracker_url: str, peer_id: str, port: int, chunks: list, role: str = "seeder", note: str = ""):
    endpoint = f"{tracker_url.rstrip('/')}/announce"
    payload = {
        "peer_id": peer_id,
        "port": port,
        "chunks": chunks,
        "role": role,
        "servable": role == "seeder" and bool(chunks),
        "note": note,
    }
    data_bytes = json.dumps(payload).encode("utf-8")
    req = Request(endpoint, data=data_bytes, headers={"Content-Type": "application/json"})
    try:
        with urlopen(req, timeout=3) as resp:
            return True, json.loads(resp.read().decode("utf-8"))
    except Exception as e:
        return False, str(e)


def unregister_from_tracker(tracker_url: str, peer_id: str) -> None:
    endpoint = f"{tracker_url.rstrip('/')}/unregister"
    data_bytes = json.dumps({"peer_id": peer_id}).encode("utf-8")
    req = Request(endpoint, data=data_bytes, headers={"Content-Type": "application/json"})
    try:
        with urlopen(req, timeout=2):
            pass
    except Exception:
        pass


def heartbeat_loop(tracker_url: str, peer_id: str, port: int, chunks: list, role: str, note: str, interval: int = 15):
    while True:
        time.sleep(interval)
        ok, res = announce_to_tracker(tracker_url, peer_id, port, chunks, role, note)
        if not ok:
            print(f"[{time.strftime('%H:%M:%S')}] [{peer_id}] Heartbeat failed: {res}", flush=True)


def run_peer(
    peer_id: str,
    port: int,
    data_dir: str,
    tracker_url: str,
    role: str = "seeder",
    delay: float = 0.0,
    corrupt: bool = False,
):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    storage = Path(data_dir).resolve()
    storage.mkdir(parents=True, exist_ok=True)
    hosted_chunks = sorted(f.name for f in storage.iterdir() if f.is_file())

    notes = []
    if delay > 0:
        notes.append(f"slow: {delay:.1f}s delay")
    if corrupt:
        notes.append("corrupt mode")
    note_str = ", ".join(notes)

    print("================================================================", flush=True)
    print(f"[*] Seeder Node:   {peer_id}", flush=True)
    print(f"[*] Address:       http://127.0.0.1:{port}/", flush=True)
    print(f"[*] Storage Dir:   {storage}", flush=True)
    print(f"[*] Hosted Parts:  {hosted_chunks}", flush=True)
    if note_str:
        print(f"[*] Special Mode:  {note_str}", flush=True)
    print(f"[*] Tracker URL:   {tracker_url}", flush=True)

    ok, resp = announce_to_tracker(tracker_url, peer_id, port, hosted_chunks, role, note_str)
    if ok:
        print(f"[+] Registered with Tracker! Total online nodes: {resp.get('active_peers', 1)}", flush=True)
    else:
        print(f"[!] Could not reach Tracker ({resp}). Will retry via heartbeat...", flush=True)

    hb = threading.Thread(
        target=heartbeat_loop,
        args=(tracker_url, peer_id, port, hosted_chunks, role, note_str),
        daemon=True,
    )
    hb.start()

    class BoundPeerHandler(PeerRequestHandler):
        pass

    BoundPeerHandler.data_dir = storage
    BoundPeerHandler.peer_id = peer_id
    BoundPeerHandler.delay_seconds = delay
    BoundPeerHandler.corrupt_mode = corrupt

    httpd = ReusableThreadingHTTPServer(("127.0.0.1", port), BoundPeerHandler)
    print(f"[*] {peer_id} is ready to send file parts directly to downloaders.", flush=True)
    print("================================================================", flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print(f"\n[*] Stopping {peer_id} cleanly...", flush=True)
        unregister_from_tracker(tracker_url, peer_id)
    finally:
        httpd.server_close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="P2P Swarm Seeder Node")
    parser.add_argument("--id", required=True, help="Node name (e.g. Peer_A)")
    parser.add_argument("--port", type=int, required=True, help="TCP port (e.g. 8001)")
    parser.add_argument("--data-dir", required=True, help="Folder containing hosted file parts")
    parser.add_argument("--tracker", default="http://127.0.0.1:8000", help="Tracker base URL")
    parser.add_argument("--role", default="seeder", choices=["seeder", "leecher"], help="Node role")
    parser.add_argument("--delay", type=float, default=0.0, help="Artificial response delay in seconds")
    parser.add_argument("--corrupt", action="store_true", help="Tamper 1 byte of served data (integrity test)")
    args = parser.parse_args()
    run_peer(args.id, args.port, args.data_dir, args.tracker, args.role, args.delay, args.corrupt)
