# tp_ds-p2p-swarm

A local Peer-to-Peer (P2P) file-sharing swarm written in Python 3, controlled from a browser dashboard at `http://127.0.0.1:8000/`.

## What this project does

The program runs separate local Python processes on distinct TCP ports so you can observe hybrid P2P file distribution on one machine:

- A central Tracker (`:8000`) stores online node addresses and expected SHA-256 hashes. File data never passes through the Tracker.
- Independent Seeder processes (`:8001`, `:8002`, and up to 7 active seeders total) serve file chunks directly over HTTP.
- A Downloader client (`Peer_C`, `:8003`) queries the Tracker, pulls chunks from multiple seeders in parallel threads, checks each chunk's SHA-256 hash, and automatically retries on another seeder if a peer crashes, times out, or sends corrupted bytes.
- The browser dashboard at `http://127.0.0.1:8000/` lets you add, leave, crash, or restart nodes, watch transfers on a live network map, read logs, and run 6 built-in tests without stopping the swarm.

The entire codebase uses only the Python 3.8+ standard library. No `pip install` or external packages are required.

## Quick start

### Requirement

Install Python 3.8 or newer from [python.org/downloads](https://www.python.org/downloads/). On Windows, check "Add python.exe to PATH" during installation.

### Windows

```bat
git clone https://github.com/m7md3b/tp_ds-p2p-swarm.git
cd tp_ds-p2p-swarm
```

Double-click `run_windows.bat` (or run `python swarm.py` in Command Prompt). Your browser will open `http://127.0.0.1:8000/` automatically.

### Linux and macOS

```bash
git clone https://github.com/m7md3b/tp_ds-p2p-swarm.git
cd tp_ds-p2p-swarm
chmod +x run_linux.sh
./run_linux.sh
```

You can also run `python3 swarm.py` directly. If port `8000` is already in use, start on another range with `python3 swarm.py --base-port 9000`.

Press `Ctrl+C` in the terminal to stop all running nodes and release the ports. Avoid `Ctrl+Z` on Linux because it only suspends the process while keeping ports occupied.

## Browser dashboard controls (`http://127.0.0.1:8000/`)

1. Live Network Map and Data-Flow Visualizer:
   Shows the Head Tracker on the left, active or crashed seeders in the center, and `Peer_C` on the right, with periodic heartbeat pulses and step-by-step animation for Tracker lookup, direct parallel chunk transfers, and SHA-256 verification. Use the Speed slider (`0.25x` to `2.5x`) to slow down or speed up playback, or click any node to open its log.
2. Swarm Nodes Table:
   Lists every managed node with its port, status, hosted parts, direct download links, and transfer count. You can click Leave (clean unregister), Crash (abrupt kill leaving a stale Tracker entry until TTL expires), Restart, Remove, or Logs.
3. Add Seeder Form:
   Spawns extra Seeder processes (up to 7 active seeders) hosting Part 1, Part 2, or both parts as a full backup replica, in Normal, Slow (`2.5s` delay), or Corrupt (1-byte bit flip) mode.
4. One-Click Download (`Peer_C`):
   Fetches both chunks in parallel, checks per-chunk and full-file SHA-256 hashes, handles automatic backup failover, and displays the rebuilt `sample_document.txt` on the page.
5. Built-in 6-Test Lab (swarm stays online after running):
   - Test 1: Normal Parallel Download and SHA-256 verification
   - Test 2: Missing File Request (`HTTP 404 Not Found`)
   - Test 3: Seeder Crash Without Backup (safe abort, no partial file saved)
   - Test 4: Automatic Backup Seeder Failover
   - Test 5: Tampered File Defense (SHA-256 mismatch rejection and retry)
   - Test 6: Slow Peer and Timeout Recovery (`2.5s` delay vs. `1.0s` client timeout)
   Includes a single "Run All 6 Tests" button and a plain-text report download (`Report (.txt)`).
6. Right-Side Log Inspector:
   Switch between Simple (short event trace), Output (full command/test output), Events (Tracker event feed), and individual Node Logs (`Tracker`, `Peer_A`, `Peer_B`, and any added seeders).

## Repository layout

- `swarm.py`: Main launcher that starts the Tracker, Web UI, and default seeders (`Peer_A` and `Peer_B`).
- `run_windows.bat`: Windows batch launcher.
- `run_linux.sh`: Linux and macOS shell launcher.
- `run_demo.py`: Headless CLI runner for all 6 tests; writes `evidence/test_verification_report.txt`.
- `src/tracker.py`: Head Tracker (`:8000`) with JSON endpoints (`/peers`, `/metadata`, `/stats`, `/announce`, `/unregister`) and Web Control routes.
- `src/web_ui.py`: Self-contained HTML/CSS/JS Web Control Center and SVG visualizer.
- `src/cluster.py`: Local subprocess manager and 6-test verification engine.
- `src/peer.py`: Standalone Seeder HTTP server (`:8001`, `:8002`, `:8004+`).
- `src/leecher.py`: Parallel Downloader client (`:8003`) with SHA-256 verification and automatic failover.
- `src/hasher.py`: Cross-platform Unix-LF file splitter and SHA-256 manifest builder.
- `src/ui.py`: Cross-platform ANSI terminal color helper.

### CLI options

```bash
python3 swarm.py --base-port 9000      # Use a custom port range starting at 9000
python3 swarm.py --no-browser          # Start without auto-opening a browser tab
python3 run_demo.py                    # Run all 6 tests in the terminal and save evidence/
python3 run_demo.py --keep-running     # Run all 6 tests and keep the Web UI running afterward
```

## References

All code in this repository was written using the Python 3 standard library (`http.server`, `urllib`, `hashlib`, `socket`, `threading`, `ctypes`). The protocol model is based on the following papers and specifications:

1. Cohen, B. (2003). *Incentives Build Robustness in BitTorrent.* Proceedings of the 1st Workshop on Economics of Peer-to-Peer Systems (IPTPS '03), Berkeley, CA.
2. Cohen, B. (2008). *BEP 0003: The BitTorrent Protocol Specification.* BitTorrent Enhancement Proposals ([bittorrent.org](https://www.bittorrent.org/beps/bep_0003.html)).
3. Qiu, D., & Srikant, R. (2004). *Modeling and Performance Analysis of BitTorrent-like Peer-to-Peer Networks.* ACM SIGCOMM 2004, pp. 367-378.
4. Pouwelse, J. A., Garbacki, P., Epema, D. H., & Sips, H. J. (2005). *The BitTorrent P2P File-Sharing System: Measurements and Analysis.* IPTPS '05, LNCS 3640, pp. 205-216, Springer.
5. Tanenbaum, A. S., & van Steen, M. (2023). *Distributed Systems: Principles and Paradigms* (4th ed., Chapter 2: Architectures).

## License

Released under the [MIT License](LICENSE).
