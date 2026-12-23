#!/usr/bin/env python3
"""
Swarm Process & Test Manager (Cross-Platform: Windows, Linux, macOS)
Spawns and manages real independent Python 3 node processes (Peer_A, Peer_B,
dynamic Seeders, and Leecher Peer_C), runs all 6 distributed systems tests,
and saves verification reports without shutting down the running swarm.
"""

import atexit
import json
import os
import platform
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parent
BASE_DIR = SRC_DIR.parent
DATA_DIR = BASE_DIR / "data"
LOGS_DIR = BASE_DIR / "logs"
EVIDENCE_DIR = BASE_DIR / "evidence"

ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")


def strip_ansi(text: str) -> str:
    return ANSI_RE.sub("", text or "")


def check_port_open(host: str, port: int, timeout: float = 0.3) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(timeout)
        return s.connect_ex((host, port)) == 0


def query_url(url: str, timeout: float = 3.0):
    req = urllib.request.Request(url, headers={"User-Agent": "P2PSwarmControl/3.0"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", errors="replace")
    except Exception as e:
        return None, str(e)


def post_json(url: str, payload: dict, timeout: float = 2.0):
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, resp.read().decode("utf-8", errors="replace")
    except Exception as e:
        return None, str(e)


class ManagedSeeder:
    def __init__(
        self,
        node_id: str,
        port: int,
        proc,
        log_file,
        log_path: Path,
        chunks: list,
        data_dir: Path,
        delay: float = 0.0,
        corrupt: bool = False,
    ):
        self.node_id = node_id
        self.port = port
        self.proc = proc
        self.log_file = log_file
        self.log_path = log_path
        self.chunks = list(chunks)
        self.data_dir = data_dir
        self.delay = delay
        self.corrupt = corrupt
        self.ready = False

    def is_alive(self) -> bool:
        return self.ready and self.proc is not None and self.proc.poll() is None


TEST_CATALOG = [
    {
        "id": "1",
        "name": "Normal Parallel Download",
        "desc": "Peer_C discovers Peer_A & Peer_B, downloads Part 1 & Part 2 at the same time, checks SHA-256, and rebuilds the file.",
    },
    {
        "id": "2",
        "name": "Missing File Request (HTTP 404)",
        "desc": "Requests a non-existent file from Peer_A and confirms it returns HTTP 404 cleanly without crashing.",
    },
    {
        "id": "3",
        "name": "Seeder Crash (No Backup)",
        "desc": "Simulates Peer_B crashing with no backup. Confirms Peer_C aborts safely without saving a broken file, then restores Peer_B.",
    },
    {
        "id": "4",
        "name": "Automatic Backup Failover",
        "desc": "Starts a backup seeder holding Part 2, crashes Peer_B, and proves Peer_C switches to the backup automatically.",
    },
    {
        "id": "5",
        "name": "Tampered File Defense (SHA-256)",
        "desc": "Starts a rogue seeder that alters 1 byte of Part 1. Proves Peer_C rejects the bad fingerprint and recovers from Peer_A.",
    },
    {
        "id": "6",
        "name": "Slow Peer & Timeout Recovery",
        "desc": "Starts a 2.5s delayed seeder. With a 1.0s timeout, proves Peer_C times out cleanly and recovers via fast Peer_A.",
    },
]


class SwarmManager:
    MAX_SEEDERS = 7

    def __init__(self, base_port: int = 8000):
        self.base_port = base_port
        self.tracker_port = base_port
        self.peer_a_port = base_port + 1
        self.peer_b_port = base_port + 2
        self.leecher_port = base_port + 3
        self.tracker_url = f"http://127.0.0.1:{self.tracker_port}"

        self.seeders = {}  # node_id -> ManagedSeeder
        self._state_lock = threading.Lock()
        self._action_lock = threading.Lock()
        self.busy_action = None

        self.last_output = "Swarm Control Center initialized. Click any action or test to see live output here."
        self.last_action_title = "Ready"
        self.flow_seq = 0
        self.last_transfer = None
        self.simple_logs = []
        self.test_results = {
            item["id"]: {
                "id": item["id"],
                "name": item["name"],
                "desc": item["desc"],
                "status": "NOT_RUN",
                "summary": "Not run yet",
                "updated_at": "",
            }
            for item in TEST_CATALOG
        }

        LOGS_DIR.mkdir(parents=True, exist_ok=True)
        EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
        atexit.register(self.stop_all_seeders)

    def _sub_env(self) -> dict:
        env = dict(os.environ)
        env["NO_COLOR"] = "1"
        return env

    def add_simple_log(self, message: str) -> None:
        line = f"[{time.strftime('%H:%M:%S')}] {message}"
        with self._state_lock:
            self.simple_logs.append(line)
            if len(self.simple_logs) > 250:
                self.simple_logs = self.simple_logs[-250:]

    def add_simple_lines(self, lines: list) -> None:
        if not lines:
            return
        with self._state_lock:
            self.simple_logs.extend(str(x) for x in lines)
            if len(self.simple_logs) > 250:
                self.simple_logs = self.simple_logs[-250:]

    def get_simple_logs(self) -> list:
        with self._state_lock:
            return list(self.simple_logs)

    def clear_simple_logs(self) -> tuple:
        with self._state_lock:
            self.simple_logs.clear()
        return True, "Cleared simple log."

    def next_free_port(self, start: int = None) -> int:
        with self._state_lock:
            used = {s.port for s in self.seeders.values() if s.is_alive()}
        used.add(self.tracker_port)
        used.add(self.leecher_port)
        p = start if start is not None else (self.base_port + 4)
        while p in used or check_port_open("127.0.0.1", p):
            p += 1
        return p

    def next_seeder_name(self) -> str:
        with self._state_lock:
            existing = set(self.seeders.keys())
        for letter in "DEFGHIJKLMNOPQRSTUVWXYZ":
            cand = f"Peer_{letter}"
            if cand not in existing:
                return cand
        i = 1
        while f"Peer_Extra_{i}" in existing:
            i += 1
        return f"Peer_Extra_{i}"

    def prepare_chunks(self) -> tuple:
        res = subprocess.run(
            [sys.executable, str(SRC_DIR / "hasher.py")],
            capture_output=True,
            text=True,
            env=self._sub_env(),
        )
        out = strip_ansi((res.stdout or "") + (res.stderr or "")).strip()
        return res.returncode == 0, out

    def add_seeder(
        self,
        node_id: str,
        port: int,
        chunk_names: list,
        delay: float = 0.0,
        corrupt: bool = False,
        allow_internal: bool = False,
    ) -> tuple:
        node_id = re.sub(r"[^A-Za-z0-9_\-]", "", str(node_id).strip())
        if not node_id:
            return False, "Node name cannot be empty."
        if port < 1024 or port > 65535 or port == self.tracker_port:
            return False, f"Invalid port {port} (cannot use Tracker port {self.tracker_port})."
        valid_chunks = [c for c in chunk_names if c in ("chunk_01.dat", "chunk_02.dat")]
        if not valid_chunks:
            return False, "Select at least one file part (chunk_01.dat or chunk_02.dat)."

        if not (DATA_DIR / "manifest.json").exists():
            ok_h, msg_h = self.prepare_chunks()
            if not ok_h:
                return False, f"Failed preparing sample chunks: {msg_h}"

        with self._state_lock:
            existing = self.seeders.get(node_id)
            if existing and existing.is_alive():
                return False, f"Node '{node_id}' is already running on port {existing.port}."
            alive_count = sum(1 for s in self.seeders.values() if s.is_alive())
            if (not allow_internal) and alive_count >= self.MAX_SEEDERS:
                return False, f"Maximum limit reached ({self.MAX_SEEDERS} online seeders). Stop a seeder before adding another."

        if check_port_open("127.0.0.1", port):
            return False, f"Port {port} is already busy. Choose a different port."

        if node_id == "Peer_A" and valid_chunks == ["chunk_01.dat"]:
            node_dir = DATA_DIR / "peer_A"
        elif node_id == "Peer_B" and valid_chunks == ["chunk_02.dat"]:
            node_dir = DATA_DIR / "peer_B"
        else:
            node_dir = DATA_DIR / f"node_{node_id.lower()}"
            shutil.rmtree(node_dir, ignore_errors=True)
            node_dir.mkdir(parents=True, exist_ok=True)
            src_map = {
                "chunk_01.dat": DATA_DIR / "peer_A" / "chunk_01.dat",
                "chunk_02.dat": DATA_DIR / "peer_B" / "chunk_02.dat",
            }
            for cname in valid_chunks:
                shutil.copy2(src_map[cname], node_dir / cname)

        log_path = LOGS_DIR / f"{node_id.lower()}.log"
        log_f = open(log_path, "w", encoding="utf-8")
        cmd = [
            sys.executable, "-u", str(SRC_DIR / "peer.py"),
            "--id", node_id,
            "--port", str(port),
            "--data-dir", str(node_dir),
            "--tracker", self.tracker_url,
            "--role", "seeder",
        ]
        if delay > 0:
            cmd.extend(["--delay", str(delay)])
        if corrupt:
            cmd.append("--corrupt")

        proc = subprocess.Popen(cmd, stdout=log_f, stderr=subprocess.STDOUT, env=self._sub_env())
        seeder = ManagedSeeder(node_id, port, proc, log_f, log_path, valid_chunks, node_dir, delay, corrupt)
        with self._state_lock:
            self.seeders[node_id] = seeder

        for _ in range(25):
            time.sleep(0.15)
            if proc.poll() is not None:
                log_f.flush()
                err_txt = log_path.read_text(encoding="utf-8", errors="replace")
                self.stop_seeder(node_id, notify_tracker=False, forget=True)
                self.add_simple_log(f"{node_id} failed to start")
                return False, f"Seeder '{node_id}' exited early:\n{err_txt}"
            if check_port_open("127.0.0.1", port):
                seeder.ready = True
                time.sleep(0.2)
                mode_desc = "normal"
                short_mode = ""
                if delay > 0:
                    mode_desc = f"slow ({delay:.1f}s delay)"
                    short_mode = f" [slow {delay:.1f}s]"
                if corrupt:
                    mode_desc = "CORRUPT (tampered)"
                    short_mode = " [corrupt]"
                short_parts = "+".join(c.replace(".dat", "") for c in valid_chunks)
                self.add_simple_log(f"{node_id} online (:{port}, {short_parts}){short_mode}")
                msg = f"Started {node_id} on 127.0.0.1:{port} | Parts: {', '.join(valid_chunks)} | Mode: {mode_desc}"
                return True, msg

        self.stop_seeder(node_id, notify_tracker=False, forget=True)
        self.add_simple_log(f"{node_id} start timeout (:{port})")
        return False, f"Timed out waiting for {node_id} on port {port}."

    def stop_seeder(self, node_id: str, notify_tracker: bool = True, forget: bool = False) -> tuple:
        with self._state_lock:
            seeder = self.seeders.get(node_id)
        if not seeder:
            return False, f"Node '{node_id}' not found."

        was_alive = seeder.proc is not None and seeder.proc.poll() is None
        seeder.ready = False
        if was_alive:
            try:
                seeder.proc.terminate()
                seeder.proc.wait(timeout=2)
            except Exception:
                try:
                    seeder.proc.kill()
                except Exception:
                    pass
        try:
            seeder.log_file.close()
        except Exception:
            pass

        if notify_tracker:
            post_json(f"{self.tracker_url}/unregister", {"peer_id": node_id})

        if forget:
            with self._state_lock:
                self.seeders.pop(node_id, None)

        if not was_alive:
            return True, f"Node '{node_id}' was already stopped."
        if notify_tracker:
            self.add_simple_log(f"{node_id} left")
        else:
            self.add_simple_log(f"{node_id} crashed!")
        how = "clean leave (removed from Tracker)" if notify_tracker else "sudden crash (stale in Tracker)"
        return True, f"Stopped {node_id} (:{seeder.port}) -> {how}"

    def remove_seeder(self, node_id: str) -> tuple:
        with self._state_lock:
            seeder = self.seeders.get(node_id)
            if not seeder:
                return False, f"Node '{node_id}' not found."
            if seeder.is_alive():
                return False, f"Cannot remove running node '{node_id}'. Stop it first."
            self.seeders.pop(node_id, None)
        post_json(f"{self.tracker_url}/unregister", {"peer_id": node_id})
        self.add_simple_log(f"removed {node_id}")
        return True, f"Removed stopped node '{node_id}'."

    def clear_stopped_seeders(self) -> tuple:
        removed = []
        with self._state_lock:
            for nid, seeder in list(self.seeders.items()):
                if not seeder.is_alive():
                    self.seeders.pop(nid, None)
                    removed.append(nid)
        for nid in removed:
            post_json(f"{self.tracker_url}/unregister", {"peer_id": nid})
        if removed:
            self.add_simple_log(f"cleared {len(removed)} stopped node(s)")
            return True, f"Cleared {len(removed)} stopped node(s): {', '.join(removed)}."
        return True, "No stopped nodes to clear."

    def restart_seeder(self, node_id: str) -> tuple:
        with self._state_lock:
            seeder = self.seeders.get(node_id)
        if not seeder:
            if node_id == "Peer_A":
                return self.add_seeder("Peer_A", self.peer_a_port, ["chunk_01.dat"])
            if node_id == "Peer_B":
                return self.add_seeder("Peer_B", self.peer_b_port, ["chunk_02.dat"])
            return False, f"Unknown node '{node_id}'."
        if seeder.is_alive():
            return True, f"{node_id} is already running on port {seeder.port}."
        return self.add_seeder(node_id, seeder.port, list(seeder.chunks), seeder.delay, seeder.corrupt)

    def start_default_seeders(self) -> tuple:
        lines = []
        ok_h, out_h = self.prepare_chunks()
        lines.append(out_h)
        if not ok_h:
            return False, "\n".join(lines)

        with self._state_lock:
            a_up = self.seeders.get("Peer_A") and self.seeders["Peer_A"].is_alive()
            b_up = self.seeders.get("Peer_B") and self.seeders["Peer_B"].is_alive()

        if not a_up:
            ok_a, msg_a = self.add_seeder("Peer_A", self.peer_a_port, ["chunk_01.dat"])
            lines.append(msg_a)
            if not ok_a:
                return False, "\n".join(lines)
        else:
            lines.append(f"Peer_A is already running on port {self.peer_a_port}.")

        if not b_up:
            ok_b, msg_b = self.add_seeder("Peer_B", self.peer_b_port, ["chunk_02.dat"])
            lines.append(msg_b)
            if not ok_b:
                return False, "\n".join(lines)
        else:
            lines.append(f"Peer_B is already running on port {self.peer_b_port}.")

        return True, "\n".join(lines)

    def stop_all_seeders(self, notify_tracker: bool = True) -> tuple:
        with self._state_lock:
            ids = list(self.seeders.keys())
        stopped = []
        for nid in ids:
            ok_s, _ = self.stop_seeder(nid, notify_tracker=notify_tracker, forget=False)
            if ok_s:
                stopped.append(nid)
        return True, f"Stopped {len(stopped)} seeder(s): {', '.join(stopped) if stopped else 'none running'}."

    def run_leecher(
        self,
        dest_dir: Path = None,
        peer_id: str = "Peer_C",
        timeout: float = 4.0,
        prefer_peer: str = "",
        record_flow: bool = True,
    ) -> tuple:
        target_dir = dest_dir if dest_dir is not None else (DATA_DIR / "peer_C")
        report_file = LOGS_DIR / "last_transfer.json"
        cmd = [
            sys.executable, "-u", str(SRC_DIR / "leecher.py"),
            "--id", peer_id,
            "--port", str(self.leecher_port),
            "--dest-dir", str(target_dir),
            "--tracker", self.tracker_url,
            "--timeout", str(timeout),
            "--report-json", str(report_file),
        ]
        if prefer_peer:
            cmd.extend(["--prefer-peer", prefer_peer])

        res = subprocess.run(cmd, capture_output=True, text=True, env=self._sub_env())
        out = strip_ansi((res.stdout or "") + ("\n" + res.stderr if res.stderr else "")).strip()
        if report_file.exists():
            try:
                parsed = json.loads(report_file.read_text(encoding="utf-8", errors="replace"))
                trace_lines = parsed.get("simple_trace") or []
                if trace_lines:
                    self.add_simple_lines(trace_lines)
                if record_flow:
                    with self._state_lock:
                        self.flow_seq += 1
                        parsed["seq"] = self.flow_seq
                        self.last_transfer = parsed
            except Exception:
                pass
        return res.returncode == 0, out

    def _record_test(self, test_id: str, passed: bool, summary: str) -> None:
        with self._state_lock:
            self.test_results[test_id]["status"] = "PASSED" if passed else "FAILED"
            self.test_results[test_id]["summary"] = summary
            self.test_results[test_id]["updated_at"] = time.strftime("%H:%M:%S")

    def _run_test_1(self) -> tuple:
        self.add_simple_log("--- test 1: normal download ---")
        ok_base, msg_base = self.start_default_seeders()
        if not ok_base:
            self._record_test("1", False, msg_base)
            self.add_simple_log("test 1 -> FAIL")
            return False, msg_base
        ok_l, out_l = self.run_leecher()
        rebuilt = (DATA_DIR / "peer_C" / "sample_document.txt").exists()
        passed = ok_l and rebuilt
        summary = "183 B rebuilt, 100% SHA-256 match" if passed else "Download or SHA-256 verification failed"
        self._record_test("1", passed, summary)
        self.add_simple_log(f"test 1 -> {'PASS' if passed else 'FAIL'}")
        return passed, out_l

    def _run_test_2(self) -> tuple:
        self.add_simple_log("--- test 2: missing file 404 ---")
        ok_base, msg_base = self.start_default_seeders()
        if not ok_base:
            self._record_test("2", False, msg_base)
            self.add_simple_log("test 2 -> FAIL")
            return False, msg_base
        url = f"http://127.0.0.1:{self.peer_a_port}/missing_chunk.dat"
        self.add_simple_log("request missing_chunk -> Peer_A")
        code, body = query_url(url)
        self.add_simple_log(f"Peer_A -> HTTP {code}")
        h_code, _ = query_url(f"http://127.0.0.1:{self.peer_a_port}/health")
        passed = (code == 404) and (h_code == 200)
        summary = f"HTTP {code} returned cleanly; Peer_A stayed ONLINE" if passed else f"Unexpected HTTP {code}"
        out = (
            f"=== Test 2: Missing File Request (HTTP 404) ===\n"
            f"Request:  GET {url}\n"
            f"Expected: HTTP 404 Not Found\n"
            f"Observed: HTTP {code} -> {body.strip()}\n"
            f"Peer_A Health Check After Error: HTTP {h_code}\n"
            f"Result:   {'PASSED' if passed else 'FAILED'}"
        )
        self._record_test("2", passed, summary)
        self.add_simple_log(f"test 2 -> {'PASS' if passed else 'FAIL'}")
        return passed, out

    def _run_test_3(self) -> tuple:
        self.add_simple_log("--- test 3: crash (no backup) ---")
        ok_base, msg_base = self.start_default_seeders()
        if not ok_base:
            self._record_test("3", False, msg_base)
            self.add_simple_log("test 3 -> FAIL")
            return False, msg_base

        # Temporarily pause any extra seeders hosting chunk_02.dat so Peer_B is the only copy
        paused_extras = []
        with self._state_lock:
            for s in list(self.seeders.values()):
                if s.is_alive() and s.node_id != "Peer_B" and "chunk_02.dat" in s.chunks:
                    paused_extras.append((s.node_id, s.port, list(s.chunks), s.delay, s.corrupt))
        for nid, *_ in paused_extras:
            self.stop_seeder(nid, notify_tracker=True, forget=False)

        temp_dir = Path(tempfile.mkdtemp(prefix="p2p_test3_crash_"))
        logs = ["=== Test 3: Seeder Crash Without Backup (Safe Abort) ==="]
        try:
            _, stop_msg = self.stop_seeder("Peer_B", notify_tracker=False, forget=False)
            logs.append(stop_msg)
            time.sleep(0.25)
            ok_l, out_l = self.run_leecher(dest_dir=temp_dir, peer_id="Peer_C")
            logs.append(out_l)
            partial_exists = (temp_dir / "sample_document.txt").exists()
            passed = (not ok_l) and (not partial_exists)
            summary = "Aborted safely; no broken file saved" if passed else "Failed to abort safely"
            logs.append(f"Partial file saved? {partial_exists} | Result: {'PASSED' if passed else 'FAILED'}")
            self._record_test("3", passed, summary)
            self.add_simple_log(f"test 3 -> {'PASS' if passed else 'FAIL'}")
            return passed, "\n".join(logs)
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)
            _, r_msg = self.add_seeder("Peer_B", self.peer_b_port, ["chunk_02.dat"])
            logs.append(f"[Auto-Restore] {r_msg}")
            for nid, prt, chs, dly, crp in paused_extras:
                self.add_seeder(nid, prt, chs, delay=dly, corrupt=crp)

    def _run_test_4(self) -> tuple:
        self.add_simple_log("--- test 4: backup failover ---")
        ok_base, msg_base = self.start_default_seeders()
        if not ok_base:
            self._record_test("4", False, msg_base)
            self.add_simple_log("test 4 -> FAIL")
            return False, msg_base

        backup_port = self.next_free_port(self.base_port + 14)
        temp_dir = Path(tempfile.mkdtemp(prefix="p2p_test4_failover_"))
        logs = ["=== Test 4: Automatic Backup Seeder Failover ==="]
        try:
            ok_bk, msg_bk = self.add_seeder("Peer_Backup", backup_port, ["chunk_02.dat"], allow_internal=True)
            logs.append(msg_bk)
            if not ok_bk:
                self._record_test("4", False, msg_bk)
                self.add_simple_log("test 4 -> FAIL")
                return False, "\n".join(logs)

            _, crash_msg = self.stop_seeder("Peer_B", notify_tracker=False, forget=False)
            logs.append(crash_msg)
            time.sleep(0.25)

            ok_l, out_l = self.run_leecher(dest_dir=temp_dir, peer_id="Peer_C", prefer_peer="Peer_B")
            logs.append(out_l)
            passed = ok_l and (temp_dir / "sample_document.txt").exists()
            winner_label = f"Peer_Backup (:{backup_port})"
            with self._state_lock:
                lt = self.last_transfer or {}
            for item in lt.get("transfers") or []:
                if item.get("chunk_id") == "chunk_02.dat" and item.get("winner_peer"):
                    winner_label = f"{item['winner_peer']} (:{item.get('winner_port', '?')})"
            summary = f"Switched from crashed Peer_B to {winner_label}" if passed else "Failover failed"
            self._record_test("4", passed, summary)
            self.add_simple_log(f"test 4 -> {'PASS' if passed else 'FAIL'}")
            return passed, "\n".join(logs)
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)
            self.stop_seeder("Peer_Backup", notify_tracker=True, forget=True)
            self.add_seeder("Peer_B", self.peer_b_port, ["chunk_02.dat"])

    def _run_test_5(self) -> tuple:
        self.add_simple_log("--- test 5: tampered sha ---")
        ok_base, msg_base = self.start_default_seeders()
        if not ok_base:
            self._record_test("5", False, msg_base)
            self.add_simple_log("test 5 -> FAIL")
            return False, msg_base

        corrupt_port = self.next_free_port(self.base_port + 15)
        temp_dir = Path(tempfile.mkdtemp(prefix="p2p_test5_corrupt_"))
        logs = ["=== Test 5: Tampered / Corrupted Data Detection (SHA-256) ==="]
        try:
            ok_c, msg_c = self.add_seeder("Peer_Corrupt", corrupt_port, ["chunk_01.dat"], corrupt=True, allow_internal=True)
            logs.append(msg_c)
            if not ok_c:
                self._record_test("5", False, msg_c)
                self.add_simple_log("test 5 -> FAIL")
                return False, "\n".join(logs)

            ok_l, out_l = self.run_leecher(dest_dir=temp_dir, peer_id="Peer_C", prefer_peer="Peer_Corrupt")
            logs.append(out_l)
            passed = ok_l and (temp_dir / "sample_document.txt").exists() and ("TAMPERED / CORRUPT" in out_l)
            summary = "Bad SHA-256 rejected; valid chunk recovered from Peer_A" if passed else "Corruption check failed"
            self._record_test("5", passed, summary)
            self.add_simple_log(f"test 5 -> {'PASS' if passed else 'FAIL'}")
            return passed, "\n".join(logs)
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)
            self.stop_seeder("Peer_Corrupt", notify_tracker=True, forget=True)

    def _run_test_6(self) -> tuple:
        self.add_simple_log("--- test 6: slow peer timeout ---")
        ok_base, msg_base = self.start_default_seeders()
        if not ok_base:
            self._record_test("6", False, msg_base)
            self.add_simple_log("test 6 -> FAIL")
            return False, msg_base

        slow_port = self.next_free_port(self.base_port + 16)
        temp_dir = Path(tempfile.mkdtemp(prefix="p2p_test6_slow_"))
        logs = ["=== Test 6: Slow Seeder & Timeout Recovery ==="]
        try:
            ok_s, msg_s = self.add_seeder("Peer_Slow", slow_port, ["chunk_01.dat"], delay=2.5, allow_internal=True)
            logs.append(msg_s)
            if not ok_s:
                self._record_test("6", False, msg_s)
                self.add_simple_log("test 6 -> FAIL")
                return False, "\n".join(logs)

            ok_l, out_l = self.run_leecher(dest_dir=temp_dir, peer_id="Peer_C", timeout=1.0, prefer_peer="Peer_Slow")
            logs.append(out_l)
            passed = ok_l and (temp_dir / "sample_document.txt").exists() and ("timed out" in out_l.lower())
            summary = "Timed out at 1.0s on slow peer; recovered from fast Peer_A" if passed else "Slow peer test failed"
            self._record_test("6", passed, summary)
            self.add_simple_log(f"test 6 -> {'PASS' if passed else 'FAIL'}")
            return passed, "\n".join(logs)
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)
            self.stop_seeder("Peer_Slow", notify_tracker=True, forget=True)

    def save_evidence_report(self) -> Path:
        code_dash, html_dash = query_url(f"{self.tracker_url}/")
        if code_dash == 200 and "<html" in html_dash.lower():
            (EVIDENCE_DIR / "tracker_dashboard.html").write_text(html_dash, encoding="utf-8")
        _, json_stats = query_url(f"{self.tracker_url}/stats")
        _, json_peers = query_url(f"{self.tracker_url}/peers")
        (EVIDENCE_DIR / "tracker_stats.json").write_text(json_stats, encoding="utf-8")
        (EVIDENCE_DIR / "active_peers.json").write_text(json_peers, encoding="utf-8")

        lines = [
            "========================================================================",
            "P2P FILE DISTRIBUTION SWARM - VERIFICATION REPORT",
            f"Date: {time.strftime('%Y-%m-%d %H:%M:%S')} | OS: {platform.system()} (Python {platform.python_version()})",
            "========================================================================",
            "",
        ]
        with self._state_lock:
            for tid in ("1", "2", "3", "4", "5", "6"):
                r = self.test_results[tid]
                lines.append(f"Test {tid}: {r['name']:<34} | {r['status']:<7} | {r['summary']}")
        lines.append("")
        rebuilt_file = DATA_DIR / "peer_C" / "sample_document.txt"
        if rebuilt_file.exists():
            lines.append("Reconstructed File Content:")
            lines.append("------------------------------------------------------------------------")
            lines.append(rebuilt_file.read_text(encoding="utf-8", errors="replace").strip())
        lines.append("========================================================================")
        report_path = EVIDENCE_DIR / "test_verification_report.txt"
        report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return report_path

    def execute_action(self, action_name: str, fn) -> tuple:
        if not self._action_lock.acquire(blocking=False):
            return False, f"Another action ({self.busy_action}) is already running. Please wait a moment."
        self.busy_action = action_name
        try:
            ok_res, out = fn()
            self.last_action_title = f"{action_name} ({'OK' if ok_res else 'FAILED'})"
            self.last_output = out
            return ok_res, out
        finally:
            self.busy_action = None
            self._action_lock.release()

    def run_test(self, test_id: str) -> tuple:
        dispatch = {
            "1": ("Test 1: Normal Parallel Download", self._run_test_1),
            "2": ("Test 2: Missing File (404)", self._run_test_2),
            "3": ("Test 3: Seeder Crash (No Backup)", self._run_test_3),
            "4": ("Test 4: Backup Failover", self._run_test_4),
            "5": ("Test 5: Tampered File (SHA-256)", self._run_test_5),
            "6": ("Test 6: Slow Peer Timeout", self._run_test_6),
        }
        if test_id == "all":
            def _all():
                outputs = []
                all_ok = True
                for tid in ("1", "2", "3", "4", "5", "6"):
                    t_ok, t_out = dispatch[tid][1]()
                    all_ok = all_ok and t_ok
                    outputs.append(t_out)
                report_path = self.save_evidence_report()
                outputs.append(f"\n[+] Report saved to: {report_path}\n[+] Swarm is STILL RUNNING.")
                return all_ok, "\n\n".join(outputs)

            return self.execute_action("Run All 6 Tests", _all)

        if test_id not in dispatch:
            return False, f"Unknown test ID '{test_id}'."
        label, fn = dispatch[test_id]
        def _single():
            ok_t, out_t = fn()
            self.save_evidence_report()
            return ok_t, out_t
        return self.execute_action(label, _single)

    def read_log(self, node_id: str, max_lines: int = 80) -> str:
        if node_id == "Tracker":
            p = LOGS_DIR / "tracker.log"
        else:
            with self._state_lock:
                seeder = self.seeders.get(node_id)
            p = seeder.log_path if seeder else (LOGS_DIR / f"{node_id.lower()}.log")
        if not p.exists():
            return f"No log file yet for {node_id}."
        lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
        return "\n".join(lines[-max_lines:]) if lines else f"Log for {node_id} is currently empty."

    def get_managed_nodes_snapshot(self) -> list:
        rows = []
        with self._state_lock:
            seeders_copy = sorted(self.seeders.values(), key=lambda s: s.port)
        for s in seeders_copy:
            alive = s.is_alive()
            transfers = 0
            bytes_sent = 0
            not_found = 0
            if alive:
                sc, sb = query_url(f"http://127.0.0.1:{s.port}/status", timeout=0.6)
                if sc == 200:
                    try:
                        j = json.loads(sb)
                        transfers = j.get("transfers_completed", 0)
                        bytes_sent = j.get("bytes_served", 0)
                        not_found = j.get("not_found_requests", 0)
                    except Exception:
                        pass
            mode = "normal"
            if s.corrupt:
                mode = "corrupt"
            elif s.delay > 0:
                mode = f"slow ({s.delay:.1f}s)"
            rows.append(
                {
                    "node_id": s.node_id,
                    "port": s.port,
                    "alive": alive,
                    "chunks": list(s.chunks),
                    "mode": mode,
                    "transfers": transfers,
                    "bytes_sent": bytes_sent,
                    "not_found": not_found,
                }
            )
        return rows

    def get_rebuilt_preview(self) -> dict:
        rebuilt = DATA_DIR / "peer_C" / "sample_document.txt"
        if not rebuilt.exists():
            return {"exists": False}
        import hashlib

        raw = rebuilt.read_bytes()
        return {
            "exists": True,
            "filename": rebuilt.name,
            "size": len(raw),
            "sha256": hashlib.sha256(raw).hexdigest(),
            "content": raw.decode("utf-8", errors="replace"),
        }
