#!/usr/bin/env python3
"""
P2P File Sharing Swarm - Web Launcher (Windows, Linux & macOS)
Uses only the Python 3.8+ standard library.

Starts the Head Tracker + Full Web Control Center on http://127.0.0.1:8000/,
launches the default Seeder nodes (Peer_A :8001, Peer_B :8002), and opens
the Web Control Center automatically in your browser.

Usage:
  Launch Web Control Center:      python swarm.py
  Use custom port range:          python swarm.py --base-port 9000
  Launch without opening browser: python swarm.py --no-browser
  Run headless 6-test suite:      python swarm.py demo
"""

import argparse
import platform
import shutil
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
SRC_DIR = BASE_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from cluster import check_port_open
from tracker import create_server
from ui import C, badge_fail, badge_pass, banner, c_text, dim, err, info, init_console, ok, warn


def open_browser_detached(url: str) -> None:
    try:
        if platform.system() == "Windows":
            webbrowser.open(url)
        else:
            opener = shutil.which("xdg-open") or shutil.which("open")
            if opener:
                subprocess.Popen(
                    [opener, url],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    start_new_session=True,
                )
            else:
                webbrowser.open(url)
    except Exception:
        pass


def launch_web_control_center(base_port: int = 8000, open_browser: bool = True, ttl: int = 45) -> int:
    os_name = f"{platform.system()} (Python {platform.python_version()})"
    banner(
        "P2P File Sharing Swarm - Web Control Center",
        f"Environment: {os_name}  |  Python Standard Library",
    )

    if check_port_open("127.0.0.1", base_port):
        print(err(f"Port {base_port} is already in use by another terminal (or a paused Ctrl+Z job)."))
        print(dim(f"     Fix: Close old swarm terminals, OR run: python swarm.py --base-port {base_port + 100}"))
        return 1

    try:
        httpd, manager = create_server(host="127.0.0.1", port=base_port, ttl=ttl, managed=True)
    except OSError as e:
        print(err(f"Could not bind port {base_port}: {e}"))
        print(dim(f"     Tip: Try another port range: python swarm.py --base-port {base_port + 100}"))
        return 1

    server_thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    server_thread.start()

    print(info("Preparing sample file chunks and launching default seeders..."))
    ok_start, start_out = manager.start_default_seeders()
    if ok_start:
        print(ok(f"Peer_A (:{base_port + 1}) and Peer_B (:{base_port + 2}) are ONLINE."))
    else:
        print(warn(f"Default seeder startup warning:\n{start_out}"))

    url = f"http://127.0.0.1:{base_port}/"
    print("\n" + c_text("=" * 72, C.GREEN, C.BOLD))
    print(ok(f"Web Control Center is LIVE at: {c_text(url, C.CYAN, C.BOLD)}"))
    print(dim("     Control EVERYTHING from your browser:"))
    print(dim("       - Add or remove/crash Seeder nodes live"))
    print(dim("       - Download file as Peer_C (parallel pull + SHA-256 check)"))
    print(dim("       - Run all 6 tests (Normal, 404, Crash, Failover, Corrupt, Slow)"))
    print(dim("       - Inspect live logs and download the test report"))
    print(c_text("=" * 72, C.GREEN, C.BOLD))
    print("\n" + warn("Keep this window open while using the Web UI."))
    print(info("Press Ctrl+C here whenever you want to stop all nodes cleanly.\n"))

    if open_browser and sys.stdin.isatty():
        open_browser_detached(url)

    try:
        while server_thread.is_alive():
            time.sleep(0.5)
    except KeyboardInterrupt:
        print("\n" + info("Ctrl+C pressed. Stopping all running swarm nodes cleanly..."))
    finally:
        manager.stop_all_seeders(notify_tracker=False)
        httpd.shutdown()
        httpd.server_close()
        print(ok("All nodes stopped and ports released. Goodbye!"))
    return 0


def run_headless_demo(base_port: int = 8000, keep_running: bool = False, ttl: int = 45) -> int:
    banner(
        "P2P File Sharing Swarm - Headless 6-Test Suite",
        f"Base Port: {base_port} | Platform: {platform.system()} (Python {platform.python_version()})",
    )
    if check_port_open("127.0.0.1", base_port):
        print(err(f"Port {base_port} is already busy. Try --base-port {base_port + 100}."))
        return 1

    httpd, manager = create_server(host="127.0.0.1", port=base_port, ttl=ttl, managed=True)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    try:
        all_ok, _ = manager.run_test("all")
        print("\n" + c_text("=" * 72, C.CYAN, C.BOLD))
        print(c_text("  6-TEST SCOREBOARD", C.WHITE, C.BOLD))
        print(c_text("=" * 72, C.CYAN, C.BOLD))
        passed_n = 0
        for tid in ("1", "2", "3", "4", "5", "6"):
            r = manager.test_results[tid]
            if r["status"] == "PASSED":
                passed_n += 1
            b = badge_pass("PASSED") if r["status"] == "PASSED" else badge_fail(r["status"])
            print(f"  Test {tid}: {r['name']:<34} [ {b} ]  {dim(r['summary'])}")
        print(c_text("-" * 72, C.DIM))
        print(ok(f"Passed: {passed_n} / 6 | Report saved in evidence/test_verification_report.txt"))
        print(c_text("=" * 72, C.CYAN, C.BOLD))

        if keep_running:
            url = f"http://127.0.0.1:{base_port}/"
            print("\n" + ok(f"Swarm is still running at {c_text(url, C.CYAN, C.BOLD)}. Press Ctrl+C to stop."))
            try:
                while True:
                    time.sleep(0.5)
            except KeyboardInterrupt:
                print("\n" + info("Stopping swarm cleanly..."))
        return 0 if all_ok else 1
    finally:
        manager.stop_all_seeders(notify_tracker=False)
        httpd.shutdown()
        httpd.server_close()


def main() -> int:
    init_console()
    parser = argparse.ArgumentParser(description="P2P File Sharing Swarm - Web Control Center Launcher")
    parser.add_argument("command", nargs="?", default="web", choices=["web", "start", "demo"], help="Mode: web (default) or demo")
    parser.add_argument("--base-port", type=int, default=8000, help="Starting TCP port (default: 8000)")
    parser.add_argument("--ttl", type=int, default=45, help="Tracker peer heartbeat TTL in seconds")
    parser.add_argument("--no-browser", action="store_true", help="Do not auto-open the web browser")
    parser.add_argument("--keep-running", action="store_true", help="In demo mode, keep Web UI running after tests finish")
    args = parser.parse_args()

    if args.command == "demo":
        return run_headless_demo(base_port=args.base_port, keep_running=args.keep_running, ttl=args.ttl)
    return launch_web_control_center(base_port=args.base_port, open_browser=not args.no_browser, ttl=args.ttl)


if __name__ == "__main__":
    sys.exit(main())
