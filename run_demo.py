#!/usr/bin/env python3
"""
Automated 6-Test CLI Verification Runner (Windows, Linux & macOS)
Runs all 6 distributed systems tests headlessly and saves evidence/.
Pass --keep-running to keep the Web Control Center alive afterward.
"""

import argparse
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from swarm import run_headless_demo
from src.ui import init_console


def main() -> int:
    init_console()
    parser = argparse.ArgumentParser(description="Run all 6 P2P Swarm verification tests")
    parser.add_argument("--base-port", type=int, default=8000, help="Starting TCP port (default: 8000)")
    parser.add_argument("--keep-running", action="store_true", help="Keep Web UI & swarm running after tests")
    args = parser.parse_args()
    return run_headless_demo(base_port=args.base_port, keep_running=args.keep_running)


if __name__ == "__main__":
    sys.exit(main())
