#!/usr/bin/env python3
"""
Tracker Server & Web Control Center (Port 8000) - Cross-Platform (Windows, Linux, macOS)
1. Core Hybrid P2P Directory: tracks online nodes (45s heartbeat TTL), serves chunk SHA-256
   metadata, and exposes JSON endpoints (/peers, /metadata, /stats, /announce, /unregister).
2. Integrated Web Control Center (/): lets you start/stop/add/crash nodes, run Peer_C
   downloads, run all 6 distributed systems tests, and inspect live node logs in one page.
"""

import argparse
import json
import sys
import threading
import time
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

SRC_DIR = Path(__file__).resolve().parent
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from cluster import SwarmManager
from web_ui import render_web_ui_html

PORT = 8000
PEER_TTL_SECONDS = 45

BASE_DIR = SRC_DIR.parent
DATA_DIR = BASE_DIR / "data"
LOGS_DIR = BASE_DIR / "logs"
MANIFEST_PATH = DATA_DIR / "manifest.json"

PEERS = {}
ACTIVITY_LOG = []
LOCK = threading.Lock()
START_TIME = time.time()
REQUEST_COUNT = 0
MANAGER = None  # Attached SwarmManager instance when running in managed Web UI mode


def log_event(event_type: str, message: str) -> None:
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] [{event_type}] {message}"
    print(line, flush=True)
    with LOCK:
        ACTIVITY_LOG.append(line)
        if len(ACTIVITY_LOG) > 100:
            ACTIVITY_LOG.pop(0)
    try:
        LOGS_DIR.mkdir(parents=True, exist_ok=True)
        with open(LOGS_DIR / "tracker.log", "a", encoding="utf-8") as lf:
            lf.write(line + "\n")
    except Exception:
        pass


def get_manifest():
    if MANIFEST_PATH.exists():
        try:
            with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return None
    return None


def get_active_peers_snapshot():
    now = time.time()
    active = []
    expired = []
    with LOCK:
        for peer in PEERS.values():
            age = int(now - peer["last_seen"])
            entry = dict(peer)
            entry["seconds_since_heartbeat"] = age
            if age <= PEER_TTL_SECONDS:
                entry["alive"] = True
                active.append(entry)
            else:
                entry["alive"] = False
                expired.append(entry)
    return active, expired


def build_tracker_stats_dict(server_port: int) -> dict:
    active_peers, expired_peers = get_active_peers_snapshot()
    manifest = get_manifest()
    seeders_count = sum(1 for p in active_peers if p.get("servable"))
    leechers_count = sum(1 for p in active_peers if p["status"] == "LEECHING")
    with LOCK:
        recent = list(ACTIVITY_LOG[-30:])
        req_count = REQUEST_COUNT

    return {
        "tracker": "P2P-Swarm-Tracker",
        "status": "ONLINE",
        "tracker_port": server_port,
        "peer_ttl_seconds": PEER_TTL_SECONDS,
        "uptime_seconds": int(time.time() - START_TIME),
        "total_requests_served": req_count,
        "active_peers_count": len(active_peers),
        "total_registered_peers": len(active_peers),
        "expired_peers_count": len(expired_peers),
        "seeders": seeders_count,
        "leechers": leechers_count,
        "peers": active_peers,
        "expired_peers": expired_peers,
        "manifest": manifest,
        "recent_events": recent,
    }


class ReusableThreadingHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True

    def handle_error(self, request, client_address):
        exc = sys.exc_info()[1]
        if isinstance(exc, (BrokenPipeError, ConnectionResetError, ConnectionAbortedError)):
            return
        super().handle_error(request, client_address)


class TrackerHandler(BaseHTTPRequestHandler):
    def _send_cors_headers(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")

    def _send_json(self, status_code: int, payload: dict):
        data_bytes = json.dumps(payload, indent=2).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data_bytes)))
        self._send_cors_headers()
        self.end_headers()
        self.wfile.write(data_bytes)

    def _read_json_body(self) -> dict:
        content_length = int(self.headers.get("Content-Length", 0))
        if content_length <= 0:
            return {}
        raw = self.rfile.read(content_length).decode("utf-8", errors="replace")
        return json.loads(raw) if raw.strip() else {}

    def log_message(self, format, *args):
        pass

    def do_OPTIONS(self):
        self.send_response(204)
        self._send_cors_headers()
        self.end_headers()

    def do_GET(self):
        global REQUEST_COUNT
        parsed = urlparse(self.path)
        path = parsed.path
        query = parse_qs(parsed.query)

        # Do not inflate P2P request counters with internal UI polling
        if path not in ("/api/overview", "/api/control/logs"):
            with LOCK:
                REQUEST_COUNT += 1

        if path in ("/", "/dashboard", "/tracker.html", "/stats.html"):
            html_bytes = render_web_ui_html(
                tracker_port=self.server.server_port,
                peer_ttl=PEER_TTL_SECONDS,
                managed=MANAGER is not None,
            ).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(html_bytes)))
            self._send_cors_headers()
            self.end_headers()
            self.wfile.write(html_bytes)
        elif path in ("/stats", "/api/stats"):
            self._send_json(200, build_tracker_stats_dict(self.server.server_port))
        elif path in ("/peers", "/api/peers"):
            self.serve_peers(query)
        elif path == "/metadata":
            self.serve_metadata()
        elif path == "/announce":
            self.handle_announce_get(query)
        elif path == "/health":
            payload = f"OK - Tracker Online on Port {self.server.server_port}\n".encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(payload)))
            self._send_cors_headers()
            self.end_headers()
            self.wfile.write(payload)
        elif path == "/api/overview":
            self.serve_overview()
        elif path == "/api/control/logs":
            node = query.get("node", ["Tracker"])[0]
            log_text = MANAGER.read_log(node) if MANAGER else "Standalone mode: logs unavailable."
            self._send_json(200, {"node": node, "log": log_text})
        elif path == "/api/evidence/report":
            self.serve_evidence_report()
        else:
            msg = f"404 Not Found: Unknown tracker endpoint '{path}'\n".encode("utf-8")
            self.send_response(404)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(msg)))
            self._send_cors_headers()
            self.end_headers()
            self.wfile.write(msg)

    def do_POST(self):
        global REQUEST_COUNT
        parsed = urlparse(self.path)
        path = parsed.path

        if not path.startswith("/api/control/"):
            with LOCK:
                REQUEST_COUNT += 1

        try:
            data = self._read_json_body()
        except Exception as e:
            self._send_json(400, {"ok": False, "message": f"Invalid JSON body: {e}"})
            return

        # Core P2P Tracker Protocol POST routes
        if path == "/announce":
            active_count = self.register_peer(data)
            self._send_json(
                200,
                {
                    "status": "ok",
                    "message": f"Peer {data.get('peer_id')} registered",
                    "active_peers": active_count,
                    "ttl_seconds": PEER_TTL_SECONDS,
                },
            )
            return
        if path == "/unregister":
            peer_id = str(data.get("peer_id", ""))
            removed = self.unregister_peer(peer_id)
            self._send_json(200, {"status": "ok", "peer_id": peer_id, "removed": removed})
            return

        # Web Control Center POST routes
        if path.startswith("/api/control/"):
            if MANAGER is None:
                self._send_json(503, {"ok": False, "message": "Tracker is running in standalone mode (Web Control disabled)."})
                return
            self.handle_control_post(path, data)
            return

        self._send_json(404, {"ok": False, "message": f"Unknown POST endpoint '{path}'"})

    def handle_control_post(self, path: str, data: dict):
        if path == "/api/control/start-default":
            ok_r, out = MANAGER.execute_action("Start Default Swarm", MANAGER.start_default_seeders)
            self._send_json(200 if ok_r else 400, {"ok": ok_r, "message": "Default swarm is ONLINE." if ok_r else out, "output": out})
        elif path == "/api/control/stop-seeders":
            ok_r, out = MANAGER.execute_action("Stop All Seeders", lambda: MANAGER.stop_all_seeders(notify_tracker=True))
            self._send_json(200, {"ok": ok_r, "message": out, "output": out})
        elif path == "/api/control/add-seeder":
            node_id = str(data.get("node_id") or MANAGER.next_seeder_name())
            try:
                port = int(data.get("port") or MANAGER.next_free_port())
            except (TypeError, ValueError):
                self._send_json(400, {"ok": False, "message": "Port must be a valid number."})
                return
            chunks = data.get("chunks") or ["chunk_01.dat", "chunk_02.dat"]
            delay = float(data.get("delay") or 0.0)
            corrupt = bool(data.get("corrupt", False))
            ok_r, out = MANAGER.execute_action(
                f"Add Seeder {node_id}",
                lambda: MANAGER.add_seeder(node_id, port, chunks, delay=delay, corrupt=corrupt),
            )
            self._send_json(200 if ok_r else 400, {"ok": ok_r, "message": out, "output": out})
        elif path == "/api/control/stop-node":
            node_id = str(data.get("node_id", ""))
            mode = str(data.get("mode", "leave")).lower()
            notify = mode == "leave"
            label = f"{'Leave' if notify else 'Crash'} {node_id}"
            ok_r, out = MANAGER.execute_action(label, lambda: MANAGER.stop_seeder(node_id, notify_tracker=notify))
            self._send_json(200 if ok_r else 400, {"ok": ok_r, "message": out, "output": out})
        elif path == "/api/control/restart-node":
            node_id = str(data.get("node_id", ""))
            ok_r, out = MANAGER.execute_action(f"Restart {node_id}", lambda: MANAGER.restart_seeder(node_id))
            self._send_json(200 if ok_r else 400, {"ok": ok_r, "message": out, "output": out})
        elif path == "/api/control/remove-node":
            node_id = str(data.get("node_id", ""))
            ok_r, out = MANAGER.execute_action(f"Remove {node_id}", lambda: MANAGER.remove_seeder(node_id))
            self._send_json(200 if ok_r else 400, {"ok": ok_r, "message": out, "output": out})
        elif path == "/api/control/clear-stopped":
            ok_r, out = MANAGER.execute_action("Clear Stopped Nodes", MANAGER.clear_stopped_seeders)
            self._send_json(200, {"ok": ok_r, "message": out, "output": out})
        elif path == "/api/control/clear-simple-logs":
            ok_r, out = MANAGER.clear_simple_logs()
            self._send_json(200, {"ok": ok_r, "message": out})
        elif path == "/api/control/leech":
            timeout = float(data.get("timeout") or 4.0)
            prefer_peer = str(data.get("prefer_peer") or "")
            ok_r, out = MANAGER.execute_action(
                "Download File (Peer_C)",
                lambda: MANAGER.run_leecher(timeout=timeout, prefer_peer=prefer_peer),
            )
            msg = "Peer_C downloaded and verified sample_document.txt (100% SHA-256 match)." if ok_r else "Download failed or aborted safely. See console output."
            self._send_json(200, {"ok": ok_r, "message": msg, "output": out})
        elif path == "/api/control/run-test":
            test_id = str(data.get("test_id", "all"))
            ok_r, out = MANAGER.run_test(test_id)
            msg = f"Test '{test_id}' PASSED (Swarm is still ONLINE)." if ok_r else f"Test '{test_id}' FAILED. See console output."
            self._send_json(200, {"ok": ok_r, "message": msg, "output": out})
        else:
            self._send_json(404, {"ok": False, "message": f"Unknown control endpoint '{path}'"})

    def serve_overview(self):
        tracker_stats = build_tracker_stats_dict(self.server.server_port)
        if MANAGER is not None:
            payload = {
                "managed": True,
                "tracker": tracker_stats,
                "managed_nodes": MANAGER.get_managed_nodes_snapshot(),
                "max_seeders": MANAGER.MAX_SEEDERS,
                "leecher_port": MANAGER.leecher_port,
                "last_transfer": MANAGER.last_transfer,
                "tests": MANAGER.test_results,
                "rebuilt": MANAGER.get_rebuilt_preview(),
                "last_output": MANAGER.last_output,
                "simple_logs": MANAGER.get_simple_logs(),
                "last_action_title": MANAGER.last_action_title,
                "busy_action": MANAGER.busy_action,
                "suggested": {
                    "node_id": MANAGER.next_seeder_name(),
                    "port": MANAGER.next_free_port(),
                },
            }
        else:
            payload = {
                "managed": False,
                "tracker": tracker_stats,
                "managed_nodes": [],
                "max_seeders": 7,
                "leecher_port": self.server.server_port + 3,
                "last_transfer": None,
                "tests": {},
                "rebuilt": {"exists": False},
                "last_output": "Standalone tracker mode.",
                "simple_logs": [],
                "last_action_title": "Standalone",
                "busy_action": None,
                "suggested": None,
            }
        self._send_json(200, payload)

    def serve_evidence_report(self):
        if MANAGER is not None:
            report_path = MANAGER.save_evidence_report()
            content = report_path.read_bytes()
        else:
            content = b"Standalone mode: no test report generated.\n"
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Disposition", 'inline; filename="test_verification_report.txt"')
        self.send_header("Content-Length", str(len(content)))
        self._send_cors_headers()
        self.end_headers()
        self.wfile.write(content)

    def handle_announce_get(self, query):
        peer_id = query.get("peer_id", [None])[0]
        port = query.get("port", [None])[0]
        chunks = query.get("chunk", [])
        role = query.get("role", ["seeder" if chunks else "leecher"])[0]
        if not peer_id or not port:
            self.send_error(400, "Missing peer_id or port query parameter")
            return
        active_count = self.register_peer(
            {
                "peer_id": peer_id,
                "port": int(port),
                "chunks": chunks,
                "role": role,
                "servable": role == "seeder",
                "ip": self.client_address[0],
            }
        )
        self._send_json(200, {"status": "ok", "message": f"Peer {peer_id} announced", "active_peers": active_count})

    def register_peer(self, data: dict) -> int:
        peer_id = str(data.get("peer_id", "unknown"))
        ip = str(data.get("ip", self.client_address[0]))
        if ip in ("::1", "localhost"):
            ip = "127.0.0.1"
        port = int(data.get("port", 0))
        chunks = list(data.get("chunks", []))
        role = str(data.get("role", "seeder" if chunks else "leecher")).lower()
        servable = bool(data.get("servable", role == "seeder" and bool(chunks)))
        status = "SEEDING" if (chunks or role == "seeder") else "LEECHING"
        note = str(data.get("note", ""))

        with LOCK:
            PEERS[peer_id] = {
                "peer_id": peer_id,
                "ip": ip,
                "port": port,
                "chunks": chunks,
                "role": role,
                "servable": servable,
                "status": status,
                "note": note,
                "last_seen": time.time(),
                "last_seen_str": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            }
        active, _ = get_active_peers_snapshot()
        extra = f" ({note})" if note else ""
        log_event("JOIN/HEARTBEAT", f"{peer_id} @ {ip}:{port} | Status={status} | Parts={chunks}{extra}")
        return len(active)

    def unregister_peer(self, peer_id: str) -> bool:
        with LOCK:
            removed = PEERS.pop(peer_id, None) is not None
        if removed:
            log_event("LEAVE", f"{peer_id} left the swarm cleanly and was removed from directory.")
        return removed

    def serve_peers(self, query):
        chunk_id = query.get("chunk_id", query.get("chunk", [None]))[0]
        active_peers, _ = get_active_peers_snapshot()
        matching = [p for p in active_peers if chunk_id in p.get("chunks", [])] if chunk_id else active_peers
        self._send_json(200, {"chunk_id": chunk_id, "count": len(matching), "peers": matching})

    def serve_metadata(self):
        manifest = get_manifest()
        if not manifest:
            self.send_error(404, "Manifest not yet generated. Run src/hasher.py first.")
            return
        self._send_json(200, manifest)


def create_server(host: str = "127.0.0.1", port: int = PORT, ttl: int = PEER_TTL_SECONDS, managed: bool = True):
    global PEER_TTL_SECONDS, MANAGER
    PEER_TTL_SECONDS = ttl
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    # Reset tracker log for clean session
    (LOGS_DIR / "tracker.log").write_text("", encoding="utf-8")

    MANAGER = SwarmManager(base_port=port) if managed else None
    if MANAGER is not None:
        MANAGER.add_simple_log(f"tracker online (:{port})")
    httpd = ReusableThreadingHTTPServer((host, port), TrackerHandler)
    log_event("START", f"Tracker & Web Control Center listening on http://{host}:{port}/ (TTL={ttl}s)")
    return httpd, MANAGER


def run(host: str = "127.0.0.1", port: int = PORT, ttl: int = PEER_TTL_SECONDS, managed: bool = True, auto_start_seeders: bool = False) -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    httpd, mgr = create_server(host=host, port=port, ttl=ttl, managed=managed)
    if mgr and auto_start_seeders:
        threading.Thread(target=mgr.start_default_seeders, daemon=True).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        log_event("STOP", "Shutting down Tracker and all managed nodes cleanly...")
    finally:
        if mgr:
            mgr.stop_all_seeders(notify_tracker=False)
        httpd.server_close()


run_tracker = run


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="P2P Swarm Tracker & Web Control Center")
    parser.add_argument("positional_port", nargs="?", type=int, help="Optional port (default: 8000)")
    parser.add_argument("--host", default="127.0.0.1", help="Bind host (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=PORT, help="Bind port (default: 8000)")
    parser.add_argument("--ttl", type=int, default=PEER_TTL_SECONDS, help="Heartbeat TTL in seconds")
    parser.add_argument("--standalone", action="store_true", help="Run pure tracker without Web Control node manager")
    parser.add_argument("--auto-start", action="store_true", help="Automatically spawn Peer_A and Peer_B on startup")
    args = parser.parse_args()
    final_port = args.positional_port if args.positional_port is not None else args.port
    run(host=args.host, port=final_port, ttl=args.ttl, managed=not args.standalone, auto_start_seeders=args.auto_start)
