#!/usr/bin/env bash
# P2P File Distribution Swarm - Linux / macOS Launcher Wrapper
set -e
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
exec python3 "${SCRIPT_DIR}/swarm.py" "$@"
