#!/usr/bin/env python3
"""
Web Control Center UI (HTML / CSS / JS)
Browser interface for the local P2P swarm:
- Top bar with live Tracker, seeder, test, and uptime metrics
- Live SVG network map and step-by-step data-flow visualizer
- Node controls, shared file manifest, and 6-test verification lab
- Sticky right-hand log sidebar (Simple, Output, Events, and per-node logs)
Uses no external CDNs; polls /api/overview every 2 seconds.
"""


def render_web_ui_html(tracker_port: int, peer_ttl: int, managed: bool = True) -> str:
    managed_flag = "true" if managed else "false"
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>P2P Swarm Control Center</title>
    <style>
        * {{ box-sizing: border-box; }}
        html, body {{
            margin: 0;
            padding: 0;
            min-height: 100vh;
            background: #f2f3f5;
            color: #111;
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Arial, sans-serif;
            line-height: 1.4;
        }}

        /* Page shell */
        .app-shell {{
            width: 100%;
            min-height: 100vh;
            display: flex;
            flex-direction: column;
            padding: 10px 14px 14px 14px;
            gap: 10px;
        }}

        /* Top header and metrics bar */
        .top-header {{
            background: #fff;
            border: 1.5px solid #000;
            border-radius: 5px;
            padding: 9px 14px;
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 10px;
        }}
        .brand {{
            display: flex;
            flex-direction: column;
            gap: 1px;
        }}
        .brand h1 {{
            font-size: 16.5px;
            margin: 0;
            text-transform: uppercase;
            letter-spacing: 0.4px;
            color: #000;
        }}
        .brand .subtitle {{
            font-size: 11.5px;
            color: #555;
            margin: 0;
        }}
        .kpi-strip {{
            display: flex;
            align-items: center;
            flex-wrap: wrap;
            gap: 8px;
        }}
        .kpi-chip {{
            background: #fafafa;
            border: 1px solid #bbb;
            border-radius: 4px;
            padding: 4px 10px;
            display: flex;
            align-items: baseline;
            gap: 6px;
            font-size: 12px;
        }}
        .kpi-chip .k-lbl {{
            font-size: 10.5px;
            text-transform: uppercase;
            color: #555;
            font-weight: 600;
        }}
        .kpi-chip .k-val {{
            font-size: 13px;
            font-weight: 700;
            color: #000;
            font-family: "Liberation Mono", Consolas, monospace;
        }}
        .status-pill {{
            font-size: 11.5px;
            font-weight: 700;
            padding: 5px 10px;
            border: 1.5px solid #000;
            border-radius: 4px;
            background: #111;
            color: #fff;
            letter-spacing: 0.3px;
        }}
        .status-pill.busy {{
            background: #92400e;
            border-color: #92400e;
        }}
        .status-pill.err {{
            background: #991b1b;
            border-color: #991b1b;
        }}

        /* Main 2-column layout: left panels + right log sidebar */
        .workspace {{
            display: grid;
            grid-template-columns: minmax(0, 1fr) 390px;
            gap: 12px;
            align-items: start;
            flex: 1;
        }}
        @media (max-width: 1120px) {{
            .workspace {{
                grid-template-columns: 1fr;
            }}
        }}

        .main-col {{
            display: flex;
            flex-direction: column;
            gap: 12px;
            min-width: 0;
        }}

        /* Visual panel with top action bar */
        .visual-panel {{
            background: #fff;
            border: 1.5px solid #000;
            border-radius: 6px;
            overflow: hidden;
        }}
        .panel-navbar {{
            background: #111;
            color: #fff;
            padding: 8px 12px;
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 8px;
            border-bottom: 1.5px solid #000;
        }}
        .nav-title {{
            font-size: 12px;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.45px;
            display: flex;
            align-items: center;
            gap: 8px;
            color: #fff;
        }}
        .nav-dot {{
            width: 8px;
            height: 8px;
            border-radius: 50%;
            background: #22c55e;
            display: inline-block;
        }}
        .nav-actions {{
            display: flex;
            flex-wrap: wrap;
            gap: 6px;
            align-items: center;
        }}

        /* Buttons */
        .btn {{
            cursor: pointer;
            font-family: inherit;
            font-size: 12px;
            font-weight: 600;
            padding: 5px 11px;
            border-radius: 4px;
            border: 1px solid #000;
            background: #000;
            color: #fff;
            text-decoration: none;
            display: inline-flex;
            align-items: center;
            gap: 5px;
            white-space: nowrap;
        }}
        .btn:hover {{ background: #2d2d2d; }}
        .btn:disabled {{ opacity: 0.42; cursor: not-allowed; }}
        .btn-outline {{
            background: #fff;
            color: #000;
            border: 1px solid #333;
        }}
        .btn-outline:hover {{ background: #ededed; }}
        .btn-nav {{
            background: #fff;
            color: #000;
            border: 1px solid #fff;
            font-size: 11.5px;
            padding: 4px 10px;
        }}
        .btn-nav:hover {{ background: #e5e7eb; border-color: #e5e7eb; }}
        .btn-nav-ghost {{
            background: #242424;
            color: #f3f4f6;
            border: 1px solid #555;
            font-size: 11.5px;
            padding: 4px 10px;
        }}
        .btn-nav-ghost:hover {{ background: #363636; border-color: #888; }}
        .btn-nav-danger {{
            background: #242424;
            color: #fca5a5;
            border: 1px solid #7f1d1d;
            font-size: 11.5px;
            padding: 4px 10px;
        }}
        .btn-nav-danger:hover {{ background: #450a0a; border-color: #ef4444; }}
        .btn-sm {{
            font-size: 11px;
            padding: 3px 7px;
            border-radius: 3px;
        }}
        .btn-danger {{
            background: #fff;
            color: #991b1b;
            border: 1px solid #991b1b;
        }}
        .btn-danger:hover {{ background: #fef2f2; }}

        .panel-body {{
            padding: 10px 12px 12px 12px;
            background: #fafafa;
        }}

        .notice {{
            display: none;
            padding: 7px 10px;
            margin-bottom: 9px;
            border: 1px solid #333;
            border-left: 4px solid #000;
            background: #fff;
            font-size: 12.2px;
        }}
        .notice.show {{ display: block; }}
        .notice.err {{ border-left-color: #991b1b; background: #fef2f2; color: #7f1d1d; }}
        .notice.ok {{ border-left-color: #166534; background: #f0fdf4; color: #14532d; }}

        .guide-box {{
            display: none;
            background: #fff;
            border: 1px solid #bbb;
            border-radius: 4px;
            padding: 10px 14px;
            margin-bottom: 10px;
            font-size: 12.2px;
        }}
        .guide-box.show {{ display: block; }}
        .guide-box ul {{ margin: 5px 0 0 0; padding-left: 18px; }}
        .guide-box li {{ margin-bottom: 4px; }}

        .viz-steps {{
            display: grid;
            grid-template-columns: repeat(3, 1fr);
            gap: 8px;
            margin-bottom: 9px;
        }}
        @media (max-width: 720px) {{
            .viz-steps {{ grid-template-columns: 1fr; }}
        }}
        .viz-step {{
            font-size: 11.5px;
            padding: 5px 8px;
            border: 1px solid #ccc;
            border-radius: 3px;
            background: #fff;
            color: #444;
            text-align: center;
            transition: background 0.15s, color 0.15s, border-color 0.15s;
        }}
        .viz-step.active {{
            background: #000;
            color: #fff;
            border-color: #000;
            font-weight: 600;
        }}
        .viz-step.ok {{
            background: #ecfdf5;
            color: #166534;
            border-color: #166534;
            font-weight: 600;
        }}
        .viz-step.fail {{
            background: #fef2f2;
            color: #991b1b;
            border-color: #991b1b;
            font-weight: 600;
        }}
        .viz-stage {{
            background: #fff;
            border: 1px solid #cfcfcf;
            border-radius: 4px;
            overflow: hidden;
        }}
        #swarmSvg {{
            width: 100%;
            height: auto;
            display: block;
            user-select: none;
        }}
        .viz-node {{ cursor: pointer; }}
        .viz-node:hover rect.node-box {{ stroke-width: 2.6; }}

        .viz-footer-bar {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 8px;
            margin-top: 8px;
        }}
        .viz-narration {{
            flex: 1;
            min-width: 280px;
            padding: 7px 10px;
            background: #fff;
            border: 1px solid #d4d4d4;
            border-left: 4px solid #000;
            border-radius: 3px;
            font-size: 12px;
            color: #222;
        }}
        .viz-narration.ok {{ border-left-color: #166534; background: #f0fdf4; color: #14532d; }}
        .viz-narration.err {{ border-left-color: #991b1b; background: #fef2f2; color: #7f1d1d; }}
        .speed-box {{
            display: inline-flex;
            align-items: center;
            gap: 7px;
            background: #fff;
            border: 1px solid #cfcfcf;
            border-radius: 4px;
            padding: 5px 10px;
            font-size: 11.2px;
            color: #222;
            white-space: nowrap;
        }}
        .speed-box label {{
            font-weight: 700;
            text-transform: uppercase;
            font-size: 10.2px;
            color: #444;
        }}
        .speed-box input[type="range"] {{
            width: 110px;
            accent-color: #111;
            cursor: pointer;
            margin: 0;
        }}
        .speed-val {{
            font-family: "Liberation Mono", Consolas, monospace;
            font-weight: 700;
            font-size: 11.2px;
            min-width: 38px;
            text-align: right;
            color: #000;
        }}
        .speed-presets {{
            display: inline-flex;
            gap: 3px;
        }}
        .speed-pill {{
            background: #f3f4f6;
            border: 1px solid #bbb;
            border-radius: 3px;
            padding: 1px 5px;
            font-size: 10px;
            font-weight: 600;
            color: #222;
            cursor: pointer;
        }}
        .speed-pill:hover {{ background: #e5e7eb; }}
        .speed-pill.active {{ background: #111; color: #fff; border-color: #111; }}
        .viz-legend {{
            display: flex;
            flex-wrap: wrap;
            gap: 14px;
            font-size: 11px;
            color: #555;
            align-items: center;
            padding: 4px 2px 0 2px;
        }}
        .leg-item {{ display: inline-flex; align-items: center; gap: 5px; }}

        /* Section cards */
        .section-card {{
            background: #fff;
            border: 1px solid #cfcfcf;
            border-radius: 5px;
            padding: 12px 14px;
        }}
        .section-card h2 {{
            font-size: 13.5px;
            text-transform: uppercase;
            letter-spacing: 0.3px;
            border-bottom: 1.5px solid #000;
            padding-bottom: 4px;
            margin: 0 0 8px 0;
            color: #000;
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 8px;
        }}
        .section-hint {{ font-size: 12px; color: #555; margin: 0 0 8px 0; }}

        .table-wrap {{
            width: 100%;
            overflow-x: auto;
        }}
        table {{
            width: 100%;
            border-collapse: collapse;
            font-size: 12.2px;
            margin-bottom: 8px;
        }}
        th, td {{
            border: 1px solid #d4d4d4;
            padding: 6px 8px;
            text-align: left;
            vertical-align: middle;
        }}
        th {{
            background: #f1f1f1;
            font-weight: 700;
            color: #000;
            white-space: nowrap;
        }}
        code {{
            background: #f2f2f2;
            padding: 1px 4px;
            border-radius: 3px;
            font-family: "Liberation Mono", Consolas, monospace;
            font-size: 11.2px;
        }}
        .badge {{
            display: inline-block;
            padding: 2px 6px;
            border: 1px solid #333;
            border-radius: 3px;
            font-size: 10.5px;
            font-weight: 700;
            background: #f4f4f4;
            color: #000;
            white-space: nowrap;
        }}
        .badge-online, .badge-pass {{ background: #ecfdf5; border-color: #166534; color: #166534; }}
        .badge-stopped, .badge-fail {{ background: #fef2f2; border-color: #991b1b; color: #991b1b; }}
        .badge-warn {{ background: #fffbeb; border-color: #92400e; color: #92400e; }}

        .add-form {{
            display: grid;
            grid-template-columns: 1fr 0.65fr 1.35fr 1.35fr auto;
            gap: 8px;
            padding: 9px 10px;
            background: #fafafa;
            border: 1px solid #d0d0d0;
            border-radius: 4px;
            align-items: end;
            margin-top: 4px;
        }}
        @media (max-width: 820px) {{
            .add-form {{ grid-template-columns: 1fr 1fr; }}
        }}
        .field label {{
            display: block;
            font-size: 10.5px;
            font-weight: 700;
            color: #444;
            margin-bottom: 2px;
            text-transform: uppercase;
        }}
        .field input, .field select {{
            width: 100%;
            padding: 5px 7px;
            border: 1px solid #999;
            border-radius: 3px;
            font-size: 12px;
            background: #fff;
            color: #000;
        }}

        .rebuilt-box {{
            background: #fafafa;
            border: 1px solid #ccc;
            border-radius: 4px;
            padding: 8px 10px;
            margin-top: 6px;
            font-size: 12px;
        }}
        .rebuilt-box pre {{
            margin: 5px 0 0 0;
            padding: 7px 9px;
            background: #fff;
            border: 1px solid #ddd;
            font-family: "Liberation Mono", Consolas, monospace;
            font-size: 11.5px;
            white-space: pre-wrap;
        }}

        /* Sticky right log sidebar */
        .log-sidebar {{
            position: sticky;
            top: 10px;
            height: calc(100vh - 20px);
            display: flex;
            flex-direction: column;
            background: #161616;
            border: 1.5px solid #000;
            border-radius: 6px;
            overflow: hidden;
            color: #e5e5e5;
        }}
        @media (max-width: 1120px) {{
            .log-sidebar {{
                position: static;
                height: 440px;
            }}
        }}
        .sidebar-head {{
            background: #0d0d0d;
            border-bottom: 1px solid #333;
            padding: 9px 12px;
            display: flex;
            justify-content: space-between;
            align-items: center;
            gap: 8px;
        }}
        .sidebar-head-title {{
            font-size: 11.5px;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.45px;
            color: #fff;
        }}
        .sidebar-status {{
            font-size: 11px;
            color: #9ca3af;
            overflow: hidden;
            text-overflow: ellipsis;
            white-space: nowrap;
            max-width: 170px;
        }}
        .sidebar-tabs {{
            background: #222;
            border-bottom: 1px solid #333;
            padding: 7px 10px;
            display: flex;
            flex-wrap: wrap;
            gap: 5px;
            align-items: center;
        }}
        .tab-btn {{
            background: #333;
            color: #e5e7eb;
            border: 1px solid #555;
            padding: 3px 8px;
            border-radius: 3px;
            font-size: 11px;
            font-weight: 600;
            cursor: pointer;
        }}
        .tab-btn.active {{
            background: #fff;
            color: #000;
            border-color: #fff;
        }}
        .console-select {{
            background: #111;
            color: #fff;
            border: 1px solid #555;
            padding: 3px 6px;
            border-radius: 3px;
            font-size: 11px;
            flex: 1;
            min-width: 86px;
        }}
        pre.console {{
            flex: 1;
            min-height: 0;
            margin: 0;
            padding: 12px 13px;
            background: #161616;
            color: #e5e5e5;
            font-family: "Liberation Mono", Consolas, monospace;
            font-size: 11.5px;
            line-height: 1.48;
            overflow: auto;
            white-space: pre-wrap;
            word-break: break-word;
        }}
        .sl-ts {{ color: #737373; }}
        .sl-ok {{ color: #86efac; font-weight: 600; }}
        .sl-err {{ color: #fca5a5; font-weight: 600; }}
        .sl-warn {{ color: #fcd34d; }}
        .sl-hdr {{ color: #93c5fd; font-weight: 700; }}
        .sl-msg {{ color: #f3f4f6; }}
        .foot-link {{
            background: none;
            border: none;
            padding: 0;
            color: #e5e7eb;
            text-decoration: underline;
            font-size: 10.5px;
            cursor: pointer;
            font-family: inherit;
        }}
        .foot-link:hover {{ color: #fff; }}
        .sidebar-foot {{
            background: #111;
            border-top: 1px solid #333;
            padding: 6px 10px;
            font-size: 10.5px;
            color: #9ca3af;
            display: flex;
            justify-content: space-between;
            align-items: center;
            gap: 6px;
        }}
        .sidebar-foot code {{
            background: #262626;
            color: #e5e5e5;
            font-size: 10.5px;
        }}

        footer.page-foot {{
            font-size: 11px;
            color: #555;
            padding: 2px 4px;
            display: flex;
            justify-content: space-between;
            flex-wrap: wrap;
            gap: 8px;
        }}
    </style>
</head>
<body>
<div class="app-shell">
    <!-- Top header with live metrics -->
    <div class="top-header">
        <div class="brand">
            <h1>P2P File Distribution Swarm | Control Center</h1>
            <p class="subtitle">Local Hybrid P2P Lab | Tracker 127.0.0.1:{tracker_port} | Live Browser Controls</p>
        </div>
        <div class="kpi-strip">
            <div class="kpi-chip"><span class="k-lbl">Tracker</span><span class="k-val" id="mTracker">ONLINE</span></div>
            <div class="kpi-chip"><span class="k-lbl">Seeders</span><span class="k-val" id="mSeeders">0 / 7</span></div>
            <div class="kpi-chip"><span class="k-lbl">Tests</span><span class="k-val" id="mTests">0 / 6</span></div>
            <div class="kpi-chip"><span class="k-lbl">Uptime</span><span class="k-val" id="mUptime">0m 0s</span><span class="k-lbl" id="mReqs">(0 Reqs)</span></div>
            <div class="status-pill" id="busyPill">STATUS: ONLINE</div>
        </div>
    </div>

    <!-- Main 2-column layout -->
    <div class="workspace">
        <div class="main-col">

            <!-- Network visualizer panel -->
            <div class="visual-panel">
                <div class="panel-navbar" id="mainToolbar">
                    <div class="nav-title">
                        <span class="nav-dot" id="navDot"></span>
                        <span>Live Network &amp; Data-Flow Visualizer</span>
                    </div>
                    <div class="nav-actions">
                        <button class="btn btn-nav" onclick="apiAction('/api/control/leech', {{}}, 'Downloading File as Peer_C')">Download &amp; Watch Flow</button>
                        <button class="btn btn-nav-ghost" id="btnReplayFlow" onclick="replayLastFlow()" disabled>Replay Flow</button>
                        <button class="btn btn-nav-ghost" onclick="apiAction('/api/control/start-default', {{}}, 'Starting Default Swarm')">Start / Reset</button>
                        <button class="btn btn-nav-ghost" onclick="runTest('all')">Run All 6 Tests</button>
                        <button class="btn btn-nav-danger" onclick="apiAction('/api/control/stop-seeders', {{}}, 'Stopping All Seeders')">Stop Seeders</button>
                        <button class="btn btn-nav-ghost" onclick="toggleGuide()">How It Works</button>
                        <a class="btn btn-nav-ghost" href="/api/evidence/report" target="_blank">Report (.txt)</a>
                    </div>
                </div>

                <div class="panel-body">
                    <div id="noticeBox" class="notice"></div>

                    <div id="guideBox" class="guide-box">
                        <strong>How This Hybrid Peer-to-Peer Swarm Works:</strong>
                        <ul>
                            <li><strong>Head Tracker (Port {tracker_port}):</strong> Acts like a phonebook. Keeps live node addresses and expected SHA-256 hashes. File data <em>never</em> travels through the Tracker.</li>
                            <li><strong>Seeders (Ports {tracker_port + 1}, {tracker_port + 2}, ...):</strong> Independent Python HTTP servers hosting file chunks (<code>chunk_01.dat</code>, <code>chunk_02.dat</code>). Click any node box on the map to inspect its live logs in the right sidebar!</li>
                            <li><strong>Downloader (Peer_C):</strong> Queries the Tracker (dashed line), pulls all parts directly from Seeders in parallel (solid lines), checks SHA-256 fingerprints, and automatically switches to backup replicas on crash, corruption, or timeout.</li>
                        </ul>
                    </div>

                    <div class="viz-steps">
                        <div class="viz-step" id="vStep1">Step 1: Peer_C asks Tracker for peer list</div>
                        <div class="viz-step" id="vStep2">Step 2: Direct parallel P2P chunk download</div>
                        <div class="viz-step" id="vStep3">Step 3: SHA-256 verify &amp; file reassembly</div>
                    </div>

                    <div class="viz-stage">
                        <svg id="swarmSvg" viewBox="0 0 1120 382" xmlns="http://www.w3.org/2000/svg">
                            <defs>
                                <pattern id="dotGrid" width="22" height="22" patternUnits="userSpaceOnUse">
                                    <circle cx="2" cy="2" r="0.9" fill="#e5e7eb" />
                                </pattern>
                                <marker id="arrDark" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
                                    <path d="M 0 1 L 10 5 L 0 9 z" fill="#222" />
                                </marker>
                                <marker id="arrGreen" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
                                    <path d="M 0 1 L 10 5 L 0 9 z" fill="#166534" />
                                </marker>
                                <marker id="arrRed" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
                                    <path d="M 0 1 L 10 5 L 0 9 z" fill="#991b1b" />
                                </marker>
                            </defs>
                            <rect id="vizBgGrid" x="0" y="0" width="1120" height="382" fill="url(#dotGrid)" />
                            <g id="vizEdges"></g>
                            <g id="vizNodes"></g>
                            <g id="vizAnim"></g>
                        </svg>
                    </div>

                    <div class="viz-footer-bar">
                        <div id="vizNarration" class="viz-narration">Loading live topology...</div>
                        <div class="speed-box" title="Adjust animation playback speed (live)">
                            <label for="vizSpeedSlider">Speed</label>
                            <span style="font-size:10px; color:#666;">Slow</span>
                            <input type="range" id="vizSpeedSlider" min="0.25" max="2.5" step="0.25" value="0.75" oninput="setVizSpeed(this.value)">
                            <span style="font-size:10px; color:#666;">Fast</span>
                            <span class="speed-val" id="vizSpeedVal">0.75x</span>
                            <span class="speed-presets">
                                <button type="button" class="speed-pill" data-sp="0.5" onclick="setVizSpeed(0.5)">0.5x</button>
                                <button type="button" class="speed-pill active" data-sp="0.75" onclick="setVizSpeed(0.75)">0.75x</button>
                                <button type="button" class="speed-pill" data-sp="1" onclick="setVizSpeed(1)">1x</button>
                                <button type="button" class="speed-pill" data-sp="2" onclick="setVizSpeed(2)">2x</button>
                            </span>
                        </div>
                    </div>
                    <div class="viz-legend">
                        <span class="leg-item">
                            <svg width="26" height="10"><line x1="0" y1="5" x2="24" y2="5" stroke="#555" stroke-width="1.6" stroke-dasharray="5,3"/></svg>
                            Control Plane (Tracker Lookup &amp; Heartbeats, No File Data)
                        </span>
                        <span class="leg-item">
                            <svg width="26" height="10"><line x1="0" y1="5" x2="24" y2="5" stroke="#166534" stroke-width="2.4"/></svg>
                            Direct P2P Data Plane (File Chunks Peer -&gt; Peer)
                        </span>
                        <span class="leg-item">
                            <svg width="26" height="10"><line x1="0" y1="5" x2="24" y2="5" stroke="#991b1b" stroke-width="2" stroke-dasharray="4,3"/></svg>
                            Failed / Crashed / Rejected Chunk
                        </span>
                    </div>
                </div>
            </div>

            <!-- Swarm nodes table and add-seeder form -->
            <div class="section-card">
                <h2>
                    <span>Swarm Nodes Control (Add, Leave, Crash, or Restart)</span>
                    <span style="display:inline-flex; align-items:center; gap:8px; font-size:11px; font-weight:normal; text-transform:none; color:#555;">
                        <span>Heartbeat TTL: {peer_ttl}s | Click any node to view logs</span>
                        <button class="btn btn-outline btn-sm" id="btnClearStopped" style="display:none;" onclick="apiAction('/api/control/clear-stopped', {{}}, 'Clearing Stopped Nodes')">Clear Stopped</button>
                    </span>
                </h2>
                <div class="table-wrap">
                    <table>
                        <thead>
                            <tr>
                                <th>Node</th>
                                <th>Address</th>
                                <th>Process</th>
                                <th>Directory</th>
                                <th>Hosted Parts</th>
                                <th>Direct P2P Download</th>
                                <th>Transfers</th>
                                <th>Actions</th>
                            </tr>
                        </thead>
                        <tbody id="nodesBody">
                            <tr><td colspan="8" style="text-align:center; color:#666;">Loading live swarm state...</td></tr>
                        </tbody>
                    </table>
                </div>

                <div class="add-form" id="addSeederForm">
                    <div class="field">
                        <label for="fNodeId">New Seeder Name</label>
                        <input id="fNodeId" type="text" placeholder="Peer_D">
                    </div>
                    <div class="field">
                        <label for="fPort">Port</label>
                        <input id="fPort" type="number" placeholder="{tracker_port + 4}">
                    </div>
                    <div class="field">
                        <label for="fChunks">File Parts Hosted</label>
                        <select id="fChunks">
                            <option value="both">Both Parts (Full Backup Replica)</option>
                            <option value="chunk_01.dat">Part 1 Only (chunk_01.dat)</option>
                            <option value="chunk_02.dat">Part 2 Only (chunk_02.dat)</option>
                        </select>
                    </div>
                    <div class="field">
                        <label for="fMode">Behavior Mode</label>
                        <select id="fMode">
                            <option value="normal">Normal (Fast &amp; Valid)</option>
                            <option value="slow">Slow Peer (2.5s Delay)</option>
                            <option value="corrupt">Corrupt Peer (Alters 1 Byte)</option>
                        </select>
                    </div>
                    <div>
                        <button class="btn" id="btnAddSeeder" onclick="addSeeder()">+ Add Seeder</button>
                    </div>
                </div>
            </div>

            <!-- Shared file parts and rebuilt preview -->
            <div class="section-card">
                <h2><span>Shared File Parts &amp; SHA-256 Fingerprints</span></h2>
                <p class="section-hint" id="fileSummary">Loading manifest...</p>
                <div class="table-wrap">
                    <table>
                        <thead>
                            <tr>
                                <th>Part Name</th>
                                <th>Size</th>
                                <th>Expected SHA-256 Fingerprint</th>
                                <th>Currently Seeded By</th>
                            </tr>
                        </thead>
                        <tbody id="chunksBody">
                            <tr><td colspan="4" style="text-align:center; color:#666;">Loading...</td></tr>
                        </tbody>
                    </table>
                </div>
                <div id="rebuiltBox" class="rebuilt-box" style="display:none;">
                    <strong>Latest Rebuilt File on Peer_C:</strong> <span id="rebuiltMeta"></span>
                    <pre id="rebuiltContent"></pre>
                </div>
            </div>

            <!-- 6-test verification lab -->
            <div class="section-card">
                <h2>
                    <span>Distributed Systems 6-Test Lab (Swarm Stays ONLINE Afterward)</span>
                    <button class="btn btn-sm" onclick="runTest('all')">Run All 6 Tests</button>
                </h2>
                <div class="table-wrap">
                    <table>
                        <thead>
                            <tr>
                                <th style="width:23%;">Test Case</th>
                                <th style="width:37%;">What It Checks</th>
                                <th style="width:23%;">Last Observed Result</th>
                                <th style="width:10%; text-align:center;">Status</th>
                                <th style="width:7%; text-align:center;">Run</th>
                            </tr>
                        </thead>
                        <tbody id="testsBody">
                            <tr><td colspan="5" style="text-align:center; color:#666;">Loading test lab...</td></tr>
                        </tbody>
                    </table>
                </div>
            </div>

            <footer class="page-foot">
                <span>JSON APIs: <code>/peers</code>, <code>/metadata</code>, <code>/stats</code>, <code>/health</code>, <code>/api/overview</code></span>
                <span>Press <code>Ctrl+C</code> in the launcher terminal to stop all nodes cleanly.</span>
            </footer>
        </div>

        <!-- Sticky right log sidebar -->
        <aside class="log-sidebar" aria-label="Live Logs Sidebar">
            <div class="sidebar-head">
                <span class="sidebar-head-title">Live Logs &amp; Inspector</span>
                <span class="sidebar-status" id="consoleTitle">Ready</span>
            </div>
            <div class="sidebar-tabs">
                <button class="tab-btn active" id="tabSimple" onclick="switchTab('simple')">Simple</button>
                <button class="tab-btn" id="tabOutput" onclick="switchTab('output')">Output</button>
                <button class="tab-btn" id="tabEvents" onclick="switchTab('events')">Events</button>
                <button class="tab-btn" id="tabLog" onclick="switchTab('log')">Node Log</button>
                <select id="logNodeSelect" class="console-select" onchange="switchTab('log')">
                    <option value="Tracker">Tracker</option>
                    <option value="Peer_A">Peer_A</option>
                    <option value="Peer_B">Peer_B</option>
                </select>
            </div>
            <pre class="console" id="consolePre">Connecting to Control Center...</pre>
            <div class="sidebar-foot">
                <span>Auto-sync every 2s</span>
                <span style="display:inline-flex; gap:10px; align-items:center;">
                    <button id="btnClearSimple" class="foot-link" onclick="clearSimpleLogs()">Clear Simple</button>
                    <a href="/api/evidence/report" target="_blank" style="color:#e5e7eb; text-decoration:underline;">Open Report</a>
                </span>
            </div>
        </aside>
    </div>
</div>

<script>
const IS_MANAGED = {managed_flag};
const TRACKER_PORT = {tracker_port};
const STATIC_VIEW = new URLSearchParams(window.location.search).get('static') === '1';
const BASE_FLOW_MS = 8500;
let vizSpeed = 0.75;
let lastRafNow = null;
let hbPhase = 0;
let activeTab = 'simple';
let lastOverview = null;
let userEditedForm = false;
let lastSeenTransferSeq = 0;
let lastSimpleLen = 0;
let vizLayout = null;
let activeAnim = null;
let vizRafStarted = false;

function setVizSpeed(val) {{
    const num = Math.max(0.25, Math.min(2.5, parseFloat(val) || 0.75));
    vizSpeed = num;
    const slider = document.getElementById('vizSpeedSlider');
    if (slider) slider.value = String(num);
    const label = document.getElementById('vizSpeedVal');
    if (label) label.textContent = num.toFixed(2).replace(/\\.00$/, '') + 'x';
    document.querySelectorAll('.speed-pill').forEach(btn => {{
        btn.classList.toggle('active', Math.abs(parseFloat(btn.dataset.sp) - num) < 0.01);
    }});
}}

document.getElementById('fNodeId').addEventListener('input', () => userEditedForm = true);
document.getElementById('fPort').addEventListener('input', () => userEditedForm = true);

function esc(s) {{
    return String(s ?? '').replace(/[&<>"']/g, m => ({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}}[m]));
}}

function clipText(s, maxLen) {{
    const str = String(s ?? '');
    if (str.length <= maxLen) return str;
    return str.slice(0, Math.max(4, maxLen - 2)) + '..';
}}

function showNotice(msg, type = 'ok') {{
    const box = document.getElementById('noticeBox');
    box.textContent = msg;
    box.className = 'notice show ' + (type === 'err' ? 'err' : 'ok');
}}

function toggleGuide() {{
    document.getElementById('guideBox').classList.toggle('show');
}}

function switchTab(tab) {{
    activeTab = tab;
    document.getElementById('tabSimple').classList.toggle('active', tab === 'simple');
    document.getElementById('tabOutput').classList.toggle('active', tab === 'output');
    document.getElementById('tabEvents').classList.toggle('active', tab === 'events');
    document.getElementById('tabLog').classList.toggle('active', tab === 'log');
    document.getElementById('btnClearSimple').style.display = tab === 'simple' ? 'inline' : 'none';
    if (tab === 'log') {{
        fetchSelectedLog();
    }} else if (lastOverview) {{
        renderConsole(lastOverview, true);
    }}
}}

async function clearSimpleLogs() {{
    try {{
        await fetch('/api/control/clear-simple-logs', {{ method: 'POST', headers: {{ 'Content-Type': 'application/json' }}, body: '{{}}' }});
        lastSimpleLen = 0;
        await refreshOverview();
    }} catch (e) {{
        showNotice('Could not clear simple log: ' + e, 'err');
    }}
}}

async function fetchSelectedLog() {{
    const node = document.getElementById('logNodeSelect').value;
    document.getElementById('consoleTitle').textContent = 'Log: ' + node;
    try {{
        const res = await fetch('/api/control/logs?node=' + encodeURIComponent(node));
        const data = await res.json();
        document.getElementById('consolePre').textContent = data.log || '(empty)';
    }} catch (e) {{
        document.getElementById('consolePre').textContent = 'Error reading log: ' + e;
    }}
}}

async function apiAction(url, body, label) {{
    showNotice(label + '...', 'ok');
    const pill = document.getElementById('busyPill');
    pill.textContent = 'WORKING: ' + label.toUpperCase();
    pill.className = 'status-pill busy';
    try {{
        const res = await fetch(url, {{
            method: 'POST',
            headers: {{ 'Content-Type': 'application/json' }},
            body: JSON.stringify(body || {{}})
        }});
        const data = await res.json();
        showNotice((data.ok ? '[OK] ' : '[Error] ') + (data.message || label), data.ok ? 'ok' : 'err');
        if (data.output && activeTab === 'output') {{
            document.getElementById('consoleTitle').textContent = label;
            document.getElementById('consolePre').textContent = data.output;
        }}
        await refreshOverview();
    }} catch (e) {{
        showNotice('Request failed: ' + e, 'err');
    }}
}}

async function addSeeder() {{
    const nodeId = document.getElementById('fNodeId').value.trim();
    const port = parseInt(document.getElementById('fPort').value, 10);
    const chunkSel = document.getElementById('fChunks').value;
    const modeSel = document.getElementById('fMode').value;
    const chunks = chunkSel === 'both' ? ['chunk_01.dat', 'chunk_02.dat'] : [chunkSel];
    const delay = modeSel === 'slow' ? 2.5 : 0.0;
    const corrupt = modeSel === 'corrupt';
    userEditedForm = false;
    await apiAction('/api/control/add-seeder', {{ node_id: nodeId, port: port, chunks: chunks, delay: delay, corrupt: corrupt }}, 'Adding ' + nodeId);
}}

async function runTest(testId) {{
    const label = testId === 'all' ? 'Running All 6 Tests' : ('Running Test ' + testId);
    await apiAction('/api/control/run-test', {{ test_id: testId }}, label);
}}

function formatSimpleLineHtml(rawLine) {{
    const m = /^(\\[\\d{{2}}:\\d{{2}}:\\d{{2}}\\])\\s*(.*)$/.exec(rawLine);
    const ts = m ? m[1] : '';
    const msg = m ? m[2] : rawLine;
    const lower = msg.toLowerCase();
    let cls = 'sl-msg';
    if (msg.startsWith('---')) {{
        cls = 'sl-hdr';
    }} else if (
        lower.includes('failed') || lower.includes(' fail') || lower.endsWith('fail') ||
        lower.includes('crashed') || lower.includes('aborted') || lower.includes('timeout') ||
        lower.includes('no seeder') || lower.includes('reject')
    ) {{
        cls = 'sl-err';
    }} else if (
        lower.includes('retry') || lower.includes('404') || lower.includes('left') ||
        lower.includes('[corrupt]') || lower.includes('[slow')
    ) {{
        cls = 'sl-warn';
    }} else if (
        lower.includes(' ok') || lower.endsWith('ok') || lower.includes('pass') ||
        lower.includes('online') || lower.includes('seeding')
    ) {{
        cls = 'sl-ok';
    }}
    return (ts ? `<span class="sl-ts">${{esc(ts)}}</span> ` : '') + `<span class="${{cls}}">${{esc(msg)}}</span>`;
}}

function renderConsole(data, forceScroll = false) {{
    const pre = document.getElementById('consolePre');
    const title = document.getElementById('consoleTitle');
    if (activeTab === 'simple') {{
        const lines = data.simple_logs || [];
        title.textContent = `Simple Trace (${{lines.length}})`;
        if (!lines.length) {{
            pre.textContent = 'No actions yet. Click "Download & Watch Flow" or any test.';
        }} else {{
            const nearBottom = (pre.scrollHeight - pre.scrollTop - pre.clientHeight) < 40;
            pre.innerHTML = lines.map(formatSimpleLineHtml).join('\\n');
            if (forceScroll || nearBottom || lines.length !== lastSimpleLen) {{
                pre.scrollTop = pre.scrollHeight;
            }}
            lastSimpleLen = lines.length;
        }}
    }} else if (activeTab === 'output') {{
        title.textContent = data.last_action_title || 'Output';
        pre.textContent = data.last_output || '';
    }} else if (activeTab === 'events') {{
        title.textContent = 'Tracker Events (Newest First)';
        const ev = (data.tracker && data.tracker.recent_events) ? [...data.tracker.recent_events].reverse() : [];
        pre.textContent = ev.length ? ev.join('\\n') : 'No tracker events yet.';
    }}
}}

function renderOverview(data) {{
    lastOverview = data;
    const tr = data.tracker || {{}};
    const nodes = data.managed_nodes || [];
    const activeMap = {{}};
    for (const p of (tr.peers || [])) activeMap[p.peer_id] = p;

    const maxSeeders = data.max_seeders || 7;
    const onlineCount = nodes.filter(n => n.alive).length;
    const atLimit = onlineCount >= maxSeeders;
    document.getElementById('mSeeders').textContent = `${{onlineCount}} / ${{maxSeeders}}`;
    const btnAdd = document.getElementById('btnAddSeeder');
    if (btnAdd) {{
        btnAdd.disabled = atLimit;
        btnAdd.textContent = atLimit ? `Max Reached (${{maxSeeders}}/${{maxSeeders}})` : '+ Add Seeder';
        btnAdd.title = atLimit ? `Maximum ${{maxSeeders}} online seeders allowed. Stop a seeder first.` : 'Add a new Seeder process';
    }}
    const upSec = tr.uptime_seconds || 0;
    document.getElementById('mUptime').textContent = Math.floor(upSec / 60) + 'm ' + (upSec % 60) + 's';
    document.getElementById('mReqs').textContent = '(' + (tr.total_requests_served || 0) + ' Reqs)';

    const tests = Object.values(data.tests || {{}});
    const passCount = tests.filter(t => t.status === 'PASSED').length;
    document.getElementById('mTests').textContent = passCount + ' / ' + tests.length;
    const pill = document.getElementById('busyPill');
    if (data.busy_action) {{
        pill.textContent = 'BUSY: ' + data.busy_action;
        pill.className = 'status-pill busy';
    }} else {{
        pill.textContent = 'STATUS: ONLINE';
        pill.className = 'status-pill';
    }}

    if (!userEditedForm && data.suggested) {{
        document.getElementById('fNodeId').value = data.suggested.node_id;
        document.getElementById('fPort').value = data.suggested.port;
    }}

    const logSel = document.getElementById('logNodeSelect');
    const prevLogVal = logSel.value || 'Tracker';
    const knownNames = ['Tracker', ...nodes.map(n => n.node_id)];
    const currentOpts = Array.from(logSel.options).map(o => o.value);
    if (knownNames.join(',') !== currentOpts.join(',')) {{
        logSel.innerHTML = knownNames.map(n => `<option value="${{esc(n)}}">${{esc(n)}}</option>`).join('');
        if (knownNames.includes(prevLogVal)) logSel.value = prevLogVal;
    }}

    // Nodes Table
    const stoppedCount = nodes.filter(n => !n.alive).length;
    const btnClearStopped = document.getElementById('btnClearStopped');
    if (stoppedCount > 0) {{
        btnClearStopped.style.display = 'inline-flex';
        btnClearStopped.textContent = `Clear Stopped (${{stoppedCount}})`;
    }} else {{
        btnClearStopped.style.display = 'none';
    }}

    let nodesHtml = '';
    for (const n of nodes) {{
        const reg = activeMap[n.node_id];
        const procBadge = n.alive
            ? '<span class="badge badge-online">ONLINE</span>'
            : '<span class="badge badge-stopped">STOPPED</span>';
        let dirBadge = '<span class="badge">UNREGISTERED</span>';
        if (reg && n.alive) {{
            dirBadge = `<span class="badge badge-online">ACTIVE (${{reg.seconds_since_heartbeat}}s)</span>`;
        }} else if (reg && !n.alive) {{
            dirBadge = `<span class="badge badge-warn">STALE (${{reg.seconds_since_heartbeat}}s)</span>`;
        }}
        const modeTag = n.mode !== 'normal' ? ` <span class="badge badge-warn">${{esc(n.mode)}}</span>` : '';
        const links = n.alive
            ? n.chunks.map(c => `<a class="btn btn-sm" href="http://127.0.0.1:${{n.port}}/${{esc(c)}}" target="_blank">${{esc(c)}}</a>`).join(' ')
            : '<span style="color:#888;">Offline</span>';
        const actions = n.alive
            ? `<button class="btn btn-outline btn-sm" onclick="apiAction('/api/control/stop-node', {{node_id:'${{esc(n.node_id)}}', mode:'leave'}}, 'Clean Leave ${{esc(n.node_id)}}')">Leave</button>
               <button class="btn btn-danger btn-sm" onclick="apiAction('/api/control/stop-node', {{node_id:'${{esc(n.node_id)}}', mode:'crash'}}, 'Crash ${{esc(n.node_id)}}')">Crash</button>`
            : `<button class="btn btn-sm" ${{atLimit ? 'disabled title="Max seeders reached"' : ''}} onclick="apiAction('/api/control/restart-node', {{node_id:'${{esc(n.node_id)}}'}}, 'Restart ${{esc(n.node_id)}}')">Restart</button>
               <button class="btn btn-outline btn-sm" onclick="apiAction('/api/control/remove-node', {{node_id:'${{esc(n.node_id)}}'}}, 'Remove ${{esc(n.node_id)}}')">Remove</button>`;

        nodesHtml += `<tr>
            <td><strong>${{esc(n.node_id)}}</strong>${{modeTag}}</td>
            <td><code>:${{n.port}}</code></td>
            <td>${{procBadge}}</td>
            <td>${{dirBadge}}</td>
            <td><code>${{esc(n.chunks.join(', '))}}</code></td>
            <td>${{links}}</td>
            <td>${{n.transfers}} (${{n.bytes_sent}} B)</td>
            <td style="white-space:nowrap;">${{actions}} <button class="btn btn-outline btn-sm" onclick="document.getElementById('logNodeSelect').value='${{esc(n.node_id)}}'; switchTab('log');">Logs</button></td>
        </tr>`;
    }}
    const peerC = activeMap['Peer_C'];
    if (peerC) {{
        nodesHtml += `<tr style="background:#fcfcfc;">
            <td><strong>Peer_C</strong> <span class="badge">DOWNLOADER</span></td>
            <td><code>:${{peerC.port}}</code></td>
            <td><span class="badge">CLIENT</span></td>
            <td><span class="badge badge-online">${{esc(peerC.status)}} (${{peerC.seconds_since_heartbeat}}s)</span></td>
            <td><code>${{esc((peerC.chunks || []).join(', ') || 'None')}}</code></td>
            <td>Reassembled locally</td>
            <td>-</td>
            <td><button class="btn btn-sm" onclick="apiAction('/api/control/leech', {{}}, 'Downloading File as Peer_C')">Run Again</button></td>
        </tr>`;
    }}
    if (!nodesHtml) {{
        nodesHtml = '<tr><td colspan="8" style="text-align:center; color:#666;">No nodes running yet. Click <strong>Start / Reset</strong> in the top nav bar.</td></tr>';
    }}
    document.getElementById('nodesBody').innerHTML = nodesHtml;

    // Chunks Table
    const manifest = tr.manifest;
    if (manifest && manifest.chunks) {{
        document.getElementById('fileSummary').innerHTML =
            `Shared File: <strong>${{esc(manifest.filename)}}</strong> (${{manifest.total_size}} bytes, ${{manifest.chunk_count}} parts) | Full SHA-256: <code>${{esc(manifest.sha256)}}</code>`;
        let chHtml = '';
        for (const c of manifest.chunks) {{
            const cid = c.id || c.chunk_id;
            const liveHolders = nodes.filter(n => n.alive && n.chunks.includes(cid)).map(n => n.node_id);
            const holdersHtml = liveHolders.length
                ? liveHolders.map(h => `<span class="badge badge-online">${{esc(h)}}</span>`).join(' ')
                : '<span class="badge badge-stopped">NO ONLINE SEEDER</span>';
            chHtml += `<tr>
                <td><strong>${{esc(cid)}}</strong></td>
                <td>${{c.size}} bytes</td>
                <td><code>${{esc(c.sha256)}}</code></td>
                <td>${{holdersHtml}}</td>
            </tr>`;
        }}
        document.getElementById('chunksBody').innerHTML = chHtml;
    }} else {{
        document.getElementById('fileSummary').textContent = 'Manifest not generated yet. Click Start / Reset above.';
        document.getElementById('chunksBody').innerHTML = '<tr><td colspan="4" style="text-align:center; color:#666;">No chunks yet.</td></tr>';
    }}

    // Rebuilt Preview
    const rb = data.rebuilt || {{}};
    const rbBox = document.getElementById('rebuiltBox');
    if (rb.exists) {{
        rbBox.style.display = 'block';
        document.getElementById('rebuiltMeta').innerHTML =
            `<code>${{esc(rb.filename)}}</code> (${{rb.size}} B) | SHA-256: <code>${{esc(rb.sha256)}}</code>`;
        document.getElementById('rebuiltContent').textContent = rb.content;
    }} else {{
        rbBox.style.display = 'none';
    }}

    // Test Lab Table
    let tHtml = '';
    for (const tid of ['1', '2', '3', '4', '5', '6']) {{
        const t = (data.tests || {{}})[tid];
        if (!t) continue;
        let bClass = 'badge';
        if (t.status === 'PASSED') bClass = 'badge badge-pass';
        else if (t.status === 'FAILED') bClass = 'badge badge-fail';
        tHtml += `<tr>
            <td><strong>Test ${{esc(t.id)}}: ${{esc(t.name)}}</strong></td>
            <td style="color:#444;">${{esc(t.desc)}}</td>
            <td>${{esc(t.summary)}}${{t.updated_at ? ' <small style="color:#777;">(' + esc(t.updated_at) + ')</small>' : ''}}</td>
            <td style="text-align:center;"><span class="${{bClass}}">${{esc(t.status)}}</span></td>
            <td style="text-align:center;"><button class="btn btn-sm" onclick="runTest('${{esc(t.id)}}')">Run</button></td>
        </tr>`;
    }}
    document.getElementById('testsBody').innerHTML = tHtml;

    // Sidebar Console
    if (activeTab === 'log') {{
        fetchSelectedLog();
    }} else {{
        renderConsole(data);
    }}

    // Live SVG Visualizer
    renderVisualizer(data);
}}

function inspectNodeFromViz(nodeId) {{
    if (nodeId === 'Peer_C') {{
        switchTab('output');
        return;
    }}
    const sel = document.getElementById('logNodeSelect');
    if (Array.from(sel.options).some(o => o.value === nodeId)) {{
        sel.value = nodeId;
        switchTab('log');
    }} else {{
        switchTab('events');
    }}
}}

function replayLastFlow() {{
    if (lastOverview && lastOverview.last_transfer) {{
        startFlowAnimation(lastOverview.last_transfer);
    }}
}}

function startFlowAnimation(transfer) {{
    if (!transfer) return;
    const initReveal = {{ key: 'step1', maxRevealedWave: -1, showStep3: false, livePhase: 'discover' }};
    activeAnim = {{
        transfer: transfer,
        progress: 0,
        stageKey: initReveal.key,
    }};
    if (lastOverview) {{
        buildVizStatic(lastOverview, transfer, initReveal);
    }}
}}

function lerpPoint(p0, p1, t) {{
    return {{
        x: p0.x + (p1.x - p0.x) * t,
        y: p0.y + (p1.y - p0.y) * t,
    }};
}}

function samplePolyline(pts, t) {{
    const clamped = Math.max(0, Math.min(1, t));
    const lens = [];
    let total = 0;
    for (let i = 0; i < pts.length - 1; i++) {{
        const dx = pts[i + 1].x - pts[i].x;
        const dy = pts[i + 1].y - pts[i].y;
        const l = Math.hypot(dx, dy);
        lens.push(l);
        total += l;
    }}
    if (total <= 0) return pts[0];
    let dist = clamped * total;
    for (let i = 0; i < lens.length; i++) {{
        if (dist <= lens[i] || i === lens.length - 1) {{
            const localT = lens[i] > 0 ? (dist / lens[i]) : 0;
            return lerpPoint(pts[i], pts[i + 1], localT);
        }}
        dist -= lens[i];
    }}
    return pts[pts.length - 1];
}}

function buildVhvRailPath(pts, radius = 16) {{
    // 4-point vertical -> horizontal -> vertical bus: [P0, P1, P2, P3]
    const [p0, p1, p2, p3] = pts;
    const dirY1 = Math.sign(p1.y - p0.y);
    const dirX = Math.sign(p2.x - p1.x);
    const dirY2 = Math.sign(p3.y - p2.y);
    const r = Math.min(radius, Math.abs(p1.y - p0.y) / 2, Math.abs(p2.x - p1.x) / 2, Math.abs(p3.y - p2.y) / 2);
    return (
        `M ${{p0.x}} ${{p0.y}} ` +
        `L ${{p1.x}} ${{p1.y - dirY1 * r}} ` +
        `Q ${{p1.x}} ${{p1.y}} ${{p1.x + dirX * r}} ${{p1.y}} ` +
        `L ${{p2.x - dirX * r}} ${{p2.y}} ` +
        `Q ${{p2.x}} ${{p2.y}} ${{p2.x}} ${{p2.y + dirY2 * r}} ` +
        `L ${{p3.x}} ${{p3.y}}`
    );
}}

function setVizStepState(stepIdx, outcome) {{
    const s1 = document.getElementById('vStep1');
    const s2 = document.getElementById('vStep2');
    const s3 = document.getElementById('vStep3');
    s1.className = 'viz-step';
    s2.className = 'viz-step';
    s3.className = 'viz-step';
    if (stepIdx === 1) {{
        s1.classList.add('active');
    }} else if (stepIdx === 2) {{
        s1.classList.add('ok');
        s2.classList.add('active');
    }} else if (stepIdx === 3) {{
        s1.classList.add('ok');
        s2.classList.add(outcome === 'fail' ? 'fail' : 'ok');
        s3.classList.add(outcome === 'fail' ? 'fail' : 'ok');
    }}
}}

function setVizNarration(text, mode = '') {{
    const el = document.getElementById('vizNarration');
    el.textContent = text;
    el.className = 'viz-narration' + (mode ? (' ' + mode) : '');
}}

function summarizeTransferNarration(tr) {{
    if (!tr) return null;
    const transfers = tr.transfers || [];
    const winners = transfers.filter(x => x.status === 'PASS' && x.winner_peer);
    const failedAttempts = [];
    for (const item of transfers) {{
        for (const a of (item.attempts || [])) {{
            if (a.status !== 'PASS') failedAttempts.push(a);
        }}
    }}
    if (tr.success) {{
        const parts = winners.map(w => `${{w.chunk_id}} from ${{w.winner_peer}} (:${{w.winner_port}}, ${{w.duration_ms}}ms)`).join(' & ');
        if (failedAttempts.length) {{
            const bad = [...new Set(failedAttempts.map(a => `${{a.peer}} (${{a.status}})`))].join(', ');
            return `Failover succeeded (${{tr.timestamp}}): skipped ${{bad}} -> Peer_C downloaded ${{parts}} -> SHA-256 verified (${{tr.rebuilt_size}} B).`;
        }}
        return `Last download (${{tr.timestamp}}): Peer_C asked Tracker for peers, then pulled ${{parts}} directly in parallel -> 100% SHA-256 verified (${{tr.rebuilt_size}} B).`;
    }}
    return `Safety stop (${{tr.timestamp}}): ${{tr.reason || 'Transfer failed'}}. Peer_C refused to save a partial or corrupted file.`;
}}

function buildVizStatic(data, flowOverride, reveal = null) {{
    const tr = data.tracker || {{}};
    const managed = data.managed_nodes || [];
    const flow = flowOverride || data.last_transfer || null;
    const showStep3 = !reveal || Boolean(reveal.showStep3);
    const maxRevealedWave = reveal ? reveal.maxRevealedWave : 999;
    const leecherPort = data.leecher_port || (TRACKER_PORT + 3);
    const activeMap = {{}};
    for (const p of (tr.peers || [])) activeMap[p.peer_id] = p;

    // Identify peers referenced in the latest transfer trace so failover/crash playback is always shown
    const flowReferencedIds = new Set();
    if (flow && flow.transfers) {{
        for (const item of flow.transfers) {{
            for (const a of (item.attempts || [])) {{
                if (a.peer) flowReferencedIds.add(a.peer);
            }}
        }}
    }}

    // Collect relevant seeders for the LIVE map (hide cleanly-left STOPPED nodes unless part of latest transfer)
    const seederList = [];
    const seenIds = new Set();
    let hiddenStoppedCount = 0;

    for (const n of managed) {{
        const reg = activeMap[n.node_id];
        const isStale = Boolean(reg && !n.alive);
        const isFlowRef = flowReferencedIds.has(n.node_id);
        if (!n.alive && !isStale && !isFlowRef) {{
            hiddenStoppedCount += 1;
            continue;
        }}
        seederList.push({{
            id: n.node_id,
            port: n.port,
            alive: n.alive,
            stale: isStale,
            mode: n.mode || 'normal',
            chunks: n.chunks || [],
            transfers: n.transfers || 0,
            temp: false,
        }});
        seenIds.add(n.node_id);
    }}
    for (const p of (tr.peers || [])) {{
        if (p.peer_id !== 'Peer_C' && !seenIds.has(p.peer_id)) {{
            seederList.push({{
                id: p.peer_id,
                port: p.port,
                alive: true,
                stale: false,
                mode: p.note || 'normal',
                chunks: p.chunks || [],
                transfers: 0,
                temp: false,
            }});
            seenIds.add(p.peer_id);
        }}
    }}
    if (flow && flow.transfers) {{
        for (const item of flow.transfers) {{
            for (const a of (item.attempts || [])) {{
                if (a.peer && !seenIds.has(a.peer)) {{
                    seederList.push({{
                        id: a.peer,
                        port: a.port || 0,
                        alive: false,
                        stale: false,
                        mode: a.status === 'CORRUPT' ? 'corrupt' : (a.status === 'TIMEOUT' ? 'slow' : 'temp test'),
                        chunks: [item.chunk_id],
                        transfers: 0,
                        temp: true,
                    }});
                    seenIds.add(a.peer);
                }}
            }}
        }}
    }}

    // Left-to-right layered swimlane layout (1120px wide, non-crossing edges):
    //   Left column:    Head Tracker      x in [18..258]   (w=240, cx=138)
    //   Left corridor:  Heartbeat fan-in  x in [258..392]  (134px)
    //   Center column:  Seeders stack     x in [392..668]  (w=276, cx=530)
    //   Right corridor: Direct P2P data   x in [668..852]  (184px)
    //   Right column:   Downloader Peer_C x in [852..1102] (w=250, cx=977)
    //   Top rail (y=36):  1. LOOKUP (Peer_C <-> Tracker, JSON only)
    //   Bottom rail:      3. ANNOUNCE (Peer_C -> Tracker, status only)
    const count = seederList.length;
    const cardW = 276;
    const cardH = 56;
    const rowStep = 70;
    const stackTopY = 92;
    const minStackSpan = 196;
    const rawStackH = count > 0 ? ((count - 1) * rowStep + cardH) : 64;
    const contentSpan = Math.max(minStackSpan, rawStackH);
    const startYOffset = count > 0 ? Math.round((contentSpan - rawStackH) / 2) : Math.round((contentSpan - 64) / 2);

    const midY = Math.round(stackTopY + contentSpan / 2);
    const topRailY = 36;
    const botRailY = Math.round(stackTopY + contentSpan + 56);
    const svgHeight = botRailY + 38;

    const trackerNode = {{ id: 'Tracker', x: 138, y: midY, w: 240, h: 112 }};
    const peerCNode = {{ id: 'Peer_C', x: 977, y: midY, w: 250, h: 112 }};

    // Resize SVG height smoothly to fit any number of seeders without horizontal scrolling
    const svgEl = document.getElementById('swarmSvg');
    svgEl.setAttribute('viewBox', `0 0 1120 ${{svgHeight}}`);
    const bgGrid = document.getElementById('vizBgGrid');
    if (bgGrid) bgGrid.setAttribute('height', String(svgHeight));

    const seederPos = {{}};
    for (let i = 0; i < count; i++) {{
        const s = seederList[i];
        s.x = 530;
        s.y = Math.round(stackTopY + startYOffset + cardH / 2 + i * rowStep);
        s.w = cardW;
        s.h = cardH;
        s.idx = i;
        seederPos[s.id] = s;
    }}

    // Dedicated Top & Bottom Control-Plane Rails (strictly outside seeder column [392..668])
    const topRail = [
        {{ x: peerCNode.x, y: peerCNode.y - peerCNode.h / 2 }},
        {{ x: peerCNode.x, y: topRailY }},
        {{ x: trackerNode.x, y: topRailY }},
        {{ x: trackerNode.x, y: trackerNode.y - trackerNode.h / 2 }},
    ];
    const botRail = [
        {{ x: peerCNode.x, y: peerCNode.y + peerCNode.h / 2 }},
        {{ x: peerCNode.x, y: botRailY }},
        {{ x: trackerNode.x, y: botRailY }},
        {{ x: trackerNode.x, y: trackerNode.y + trackerNode.h / 2 }},
    ];

    vizLayout = {{ trackerNode, peerCNode, seederList, seederPos, topRail, botRail, flow, svgHeight }};

    let edgesSvg = '';
    const hasFlow = Boolean(flow);

    // Top Control Rail (1. LOOKUP) & Bottom Control Rail (3. ANNOUNCE)
    const topStroke = (hasFlow && flow.tracker_failed) ? '#991b1b' : (hasFlow ? '#222' : '#999');
    edgesSvg += `<path d="${{buildVhvRailPath(topRail, 16)}}" fill="none" stroke="${{topStroke}}" stroke-width="${{hasFlow ? '1.8' : '1.4'}}" stroke-dasharray="6,4" marker-end="url(#arrDark)" />`;
    edgesSvg += `<rect x="366" y="${{topRailY - 14}}" width="328" height="28" rx="4" fill="#fff" stroke="#bdbdbd" />`;
    edgesSvg += `<text x="530" y="${{topRailY + 4}}" text-anchor="middle" font-size="10.2" font-weight="bold" fill="#111">1. LOOKUP: GET /peers &amp; /metadata (JSON Only)</text>`;

    const botGreen = showStep3 && hasFlow && flow.success;
    const botStroke = botGreen ? '#166534' : '#bbb';
    edgesSvg += `<path d="${{buildVhvRailPath(botRail, 16)}}" fill="none" stroke="${{botStroke}}" stroke-width="${{botGreen ? '1.8' : '1.4'}}" stroke-dasharray="5,4" marker-end="${{botGreen ? 'url(#arrGreen)' : 'url(#arrDark)'}}" />`;
    edgesSvg += `<rect x="366" y="${{botRailY - 14}}" width="328" height="28" rx="4" fill="#fff" stroke="#bdbdbd" />`;
    edgesSvg += `<text x="530" y="${{botRailY + 4}}" text-anchor="middle" font-size="10.2" font-weight="bold" fill="#111">3. ANNOUNCE: Status SEEDING (No File Data)</text>`;

    // Left corridor: Seeder -> Tracker heartbeat lines (x: 392 -> 258)
    for (let i = 0; i < count; i++) {{
        const s = seederList[i];
        const frac = count === 1 ? 0.5 : (i / (count - 1));
        const x1 = s.x - s.w / 2;
        const y1 = s.y;
        const x2 = trackerNode.x + trackerNode.w / 2;
        const y2 = Math.round((trackerNode.y - trackerNode.h / 2 + 16) + frac * (trackerNode.h - 32));
        s.hbStart = {{ x: x1, y: y1 }};
        s.hbEnd = {{ x: x2, y: y2 }};

        if (s.alive) {{
            edgesSvg += `<line x1="${{x1}}" y1="${{y1}}" x2="${{x2}}" y2="${{y2}}" stroke="#777" stroke-width="1.4" stroke-dasharray="4,4" />`;
        }} else if (s.stale) {{
            edgesSvg += `<line x1="${{x1}}" y1="${{y1}}" x2="${{x2}}" y2="${{y2}}" stroke="#991b1b" stroke-width="1.7" stroke-dasharray="3,4" />`;
            const pt = lerpPoint(s.hbStart, s.hbEnd, 0.48);
            edgesSvg += `<rect x="${{pt.x - 30}}" y="${{pt.y - 9}}" width="60" height="18" rx="3" fill="#fef2f2" stroke="#991b1b" />`;
            edgesSvg += `<text x="${{pt.x}}" y="${{pt.y + 3}}" text-anchor="middle" font-size="9" font-weight="bold" fill="#991b1b">NO BEAT</text>`;
        }} else {{
            edgesSvg += `<line x1="${{x1}}" y1="${{y1}}" x2="${{x2}}" y2="${{y2}}" stroke="#ccc" stroke-width="1.2" stroke-dasharray="3,5" />`;
        }}
    }}

    // Right Corridor: Monotonic Direct P2P Data Lines (revealed progressively wave-by-wave during playback)
    const winnerByPeer = {{}};
    const failByPeer = {{}};
    if (flow && flow.transfers && maxRevealedWave >= 0) {{
        for (const item of flow.transfers) {{
            const attempts = item.attempts || [];
            for (let wIdx = 0; wIdx < attempts.length; wIdx++) {{
                if (wIdx > maxRevealedWave) continue;
                const a = attempts[wIdx];
                if (a.status === 'PASS') {{
                    if (!winnerByPeer[a.peer]) winnerByPeer[a.peer] = [];
                    winnerByPeer[a.peer].push({{ chunk: item.chunk_id.replace('.dat', ''), ms: a.ms }});
                }} else {{
                    if (!failByPeer[a.peer]) failByPeer[a.peer] = [];
                    const tag = a.status === 'CORRUPT' ? 'BAD SHA' : (a.status === 'TIMEOUT' ? 'TIMEOUT' : 'CRASH');
                    if (!failByPeer[a.peer].includes(tag)) failByPeer[a.peer].push(tag);
                }}
            }}
        }}
    }}

    for (let i = 0; i < count; i++) {{
        const s = seederList[i];
        const frac = count === 1 ? 0.5 : (i / (count - 1));
        const x1 = s.x + s.w / 2;
        const y1 = s.y;
        const x2 = peerCNode.x - peerCNode.w / 2;
        const y2 = Math.round((peerCNode.y - peerCNode.h / 2 + 16) + frac * (peerCNode.h - 32));
        s.dataStart = {{ x: x1, y: y1 }};
        s.dataEnd = {{ x: x2, y: y2 }};

        const wins = winnerByPeer[s.id];
        const fails = failByPeer[s.id];
        // Badge sits at t=0.40 inside the 184px open corridor, vertically aligned with its own sender row
        const pt = lerpPoint(s.dataStart, s.dataEnd, 0.40);

        if (wins && wins.length) {{
            edgesSvg += `<line x1="${{x1}}" y1="${{y1}}" x2="${{x2}}" y2="${{y2}}" stroke="#166534" stroke-width="2.6" marker-end="url(#arrGreen)" />`;
            let lbl = '';
            if (wins.length >= 2) {{
                const maxMs = Math.max(...wins.map(w => Number(w.ms) || 0)).toFixed(1);
                lbl = `Part 1+2 (${{maxMs}}ms)`;
            }} else {{
                lbl = `${{wins[0].chunk}} (${{wins[0].ms}}ms)`;
            }}
            const lw = Math.max(96, lbl.length * 6.1 + 16);
            edgesSvg += `<rect x="${{pt.x - lw / 2}}" y="${{pt.y - 10}}" width="${{lw}}" height="20" rx="3" fill="#ecfdf5" stroke="#166534" />`;
            edgesSvg += `<text x="${{pt.x}}" y="${{pt.y + 3.5}}" text-anchor="middle" font-size="9.5" font-weight="bold" fill="#166534">${{esc(lbl)}}</text>`;
        }} else if (fails && fails.length) {{
            edgesSvg += `<line x1="${{x1}}" y1="${{y1}}" x2="${{x2}}" y2="${{y2}}" stroke="#991b1b" stroke-width="2.1" stroke-dasharray="5,3" marker-end="url(#arrRed)" />`;
            const lbl = 'X ' + fails[0];
            edgesSvg += `<rect x="${{pt.x - 42}}" y="${{pt.y - 10}}" width="84" height="20" rx="3" fill="#fef2f2" stroke="#991b1b" />`;
            edgesSvg += `<text x="${{pt.x}}" y="${{pt.y + 3.5}}" text-anchor="middle" font-size="9.5" font-weight="bold" fill="#991b1b">${{esc(lbl)}}</text>`;
        }} else if (s.alive || s.stale || s.temp) {{
            edgesSvg += `<line x1="${{x1}}" y1="${{y1}}" x2="${{x2}}" y2="${{y2}}" stroke="${{s.alive ? '#d4d4d4' : '#e5d4d4'}}" stroke-width="1.2" stroke-dasharray="2,4" />`;
        }}
    }}

    document.getElementById('vizEdges').innerHTML = edgesSvg;

    // Build SVG node cards (Left Tracker | Center Seeders | Right Peer_C)
    let nodesSvg = '';
    const onlineSeeders = seederList.filter(s => s.alive).length;

    // Subtle badge if cleanly-left stopped nodes are hidden from live map
    if (hiddenStoppedCount > 0) {{
        const hLbl = `${{hiddenStoppedCount}} stopped hidden`;
        const hw = hLbl.length * 6.0 + 18;
        nodesSvg += `<rect x="${{1104 - hw}}" y="10" width="${{hw}}" height="22" rx="11" fill="#f3f4f6" stroke="#bdbdbd" />`;
        nodesSvg += `<text x="${{1104 - hw / 2}}" y="24.5" text-anchor="middle" font-size="9.8" font-weight="600" fill="#555">${{esc(hLbl)}}</text>`;
    }}

    // Left Column: Head Tracker Node
    nodesSvg += `<g class="viz-node" onclick="inspectNodeFromViz('Tracker')">
        <rect class="node-box" x="${{trackerNode.x - trackerNode.w / 2}}" y="${{trackerNode.y - trackerNode.h / 2}}" width="${{trackerNode.w}}" height="${{trackerNode.h}}" rx="6" fill="#fff" stroke="#000" stroke-width="2" />
        <circle cx="${{trackerNode.x - trackerNode.w / 2 + 18}}" cy="${{trackerNode.y - 34}}" r="5" fill="#166534" />
        <text x="${{trackerNode.x - trackerNode.w / 2 + 30}}" y="${{trackerNode.y - 30}}" font-size="13" font-weight="bold" fill="#000">HEAD TRACKER</text>
        <text x="${{trackerNode.x}}" y="${{trackerNode.y - 10}}" text-anchor="middle" font-size="11" font-family="monospace" font-weight="bold" fill="#222">127.0.0.1:${{TRACKER_PORT}}</text>
        <text x="${{trackerNode.x}}" y="${{trackerNode.y + 9}}" text-anchor="middle" font-size="10" fill="#555">Directory / Phonebook ONLY</text>
        <text x="${{trackerNode.x}}" y="${{trackerNode.y + 24}}" text-anchor="middle" font-size="9.5" fill="#555">No File Chunks Pass Here</text>
        <text x="${{trackerNode.x}}" y="${{trackerNode.y + 42}}" text-anchor="middle" font-size="10" font-family="monospace" font-weight="bold" fill="#166534">ONLINE | ${{onlineSeeders}} Live | ${{tr.total_requests_served || 0}} Reqs</text>
    </g>`;

    // Center Column: Single Vertical Stack of Seeders
    if (!seederList.length) {{
        nodesSvg += `<rect x="392" y="${{midY - 32}}" width="276" height="64" rx="5" fill="#fafafa" stroke="#aaa" stroke-dasharray="5,4" />
            <text x="530" y="${{midY - 5}}" text-anchor="middle" font-size="12" font-weight="bold" fill="#555">No Active Seeder Nodes</text>
            <text x="530" y="${{midY + 14}}" text-anchor="middle" font-size="10" fill="#777">Click "Start / Reset" above to launch Peer_A &amp; Peer_B</text>`;
    }} else {{
        for (const s of seederList) {{
            let fill = '#fff';
            let stroke = '#000';
            let dash = '';
            let dotColor = '#166534';
            let statusLine = `ONLINE | ${{s.transfers}} sent`;
            if (s.temp) {{
                fill = '#f9fafb';
                stroke = '#666';
                dash = 'stroke-dasharray="4,3"';
                dotColor = (s.mode === 'corrupt' || s.mode === 'slow') ? '#b45309' : '#166534';
                statusLine = `TEST (${{s.mode.toUpperCase()}})`;
            }} else if (s.stale) {{
                fill = '#fef2f2';
                stroke = '#991b1b';
                dash = 'stroke-dasharray="5,3"';
                dotColor = '#991b1b';
                statusLine = 'CRASHED (STALE)';
            }} else if (!s.alive) {{
                fill = '#f5f5f5';
                stroke = '#999';
                dash = 'stroke-dasharray="4,4"';
                dotColor = '#777';
                statusLine = 'STOPPED (LEFT)';
            }} else if (s.mode !== 'normal') {{
                fill = '#fffbeb';
                stroke = '#92400e';
                dotColor = '#b45309';
                statusLine = s.mode.toUpperCase();
            }}

            let partsTxt = '';
            if (s.chunks.length === 2) {{
                partsTxt = 'Part 1 + Part 2 (Backup)';
            }} else if (s.chunks[0] === 'chunk_01.dat') {{
                partsTxt = 'Part 1 (chunk_01.dat)';
            }} else if (s.chunks[0] === 'chunk_02.dat') {{
                partsTxt = 'Part 2 (chunk_02.dat)';
            }} else {{
                partsTxt = s.chunks.join(', ');
            }}

            const leftX = s.x - s.w / 2;
            const rightX = s.x + s.w / 2;
            const titleStr = clipText(`${{s.id}} :${{s.port || '?'}}`, 20);
            const statusStr = clipText(statusLine, 18);
            const partsStr = clipText(partsTxt, 34);

            nodesSvg += `<g class="viz-node" onclick="inspectNodeFromViz('${{esc(s.id)}}')">
                <rect class="node-box" x="${{leftX}}" y="${{s.y - s.h / 2}}" width="${{s.w}}" height="${{s.h}}" rx="6" fill="${{fill}}" stroke="${{stroke}}" stroke-width="1.8" ${{dash}} />
                <circle cx="${{leftX + 14}}" cy="${{s.y - 10}}" r="4.5" fill="${{dotColor}}" />
                <text x="${{leftX + 25}}" y="${{s.y - 6}}" font-size="12" font-weight="bold" fill="#000">${{esc(titleStr)}}</text>
                <text x="${{rightX - 11}}" y="${{s.y - 6}}" text-anchor="end" font-size="9.5" font-weight="bold" fill="${{dotColor}}">${{esc(statusStr)}}</text>
                <text x="${{leftX + 25}}" y="${{s.y + 15}}" font-size="10.2" font-family="monospace" fill="#333">${{esc(partsStr)}}</text>
            </g>`;
        }}
    }}

    // Right Column: Downloader Peer_C Node (progressive state during playback, final state when done)
    let pcFill = '#fff';
    let pcStroke = '#000';
    let pcDot = '#555';
    let pcStatus = 'READY';
    let pcMeta = 'Click "Download & Watch Flow"';
    let pcSub = 'Pulls directly from Seeders';
    if (reveal && !showStep3) {{
        if (reveal.livePhase === 'discover') {{
            pcDot = '#111';
            pcStatus = 'DISCOVERING PEERS...';
            pcMeta = `Querying Tracker :${{TRACKER_PORT}}`;
            pcSub = 'Waiting for JSON peer list';
        }} else if (reveal.livePhase === 'pull') {{
            pcDot = '#111';
            pcStatus = 'DOWNLOADING CHUNKS...';
            pcMeta = 'Direct P2P HTTP GET';
            pcSub = 'Bypassing Tracker (Control Plane)';
        }} else if (reveal.livePhase === 'retry') {{
            pcFill = '#fffbeb';
            pcStroke = '#92400e';
            pcDot = '#b45309';
            pcStatus = 'FAILOVER RETRY...';
            pcMeta = 'Switching to backup seeder';
            pcSub = 'Direct P2P automatic recovery';
        }} else if (reveal.livePhase === 'no_seeder') {{
            pcFill = '#fef2f2';
            pcStroke = '#991b1b';
            pcDot = '#991b1b';
            pcStatus = 'NO SEEDER FOUND';
            pcMeta = 'Missing required file part';
            pcSub = 'Preparing safety abort';
        }}
    }} else if (flow) {{
        if (flow.success) {{
            pcFill = '#f0fdf4';
            pcStroke = '#166534';
            pcDot = '#166534';
            pcStatus = 'VERIFIED SHA-256';
            pcMeta = `${{flow.rebuilt_size || 183}} B in ${{flow.total_ms || 0}}ms`;
            pcSub = `Rebuilt: ${{clipText(flow.filename || 'sample_document.txt', 22)}} -> SEEDING`;
        }} else {{
            pcFill = '#fef2f2';
            pcStroke = '#991b1b';
            pcDot = '#991b1b';
            pcStatus = 'SAFETY ABORT';
            pcMeta = 'No broken file saved';
            pcSub = clipText(flow.reason || 'Transfer failed', 34);
        }}
    }}
    nodesSvg += `<g class="viz-node" onclick="inspectNodeFromViz('Peer_C')">
        <rect class="node-box" x="${{peerCNode.x - peerCNode.w / 2}}" y="${{peerCNode.y - peerCNode.h / 2}}" width="${{peerCNode.w}}" height="${{peerCNode.h}}" rx="6" fill="${{pcFill}}" stroke="${{pcStroke}}" stroke-width="2" />
        <circle cx="${{peerCNode.x - peerCNode.w / 2 + 18}}" cy="${{peerCNode.y - 34}}" r="5" fill="${{pcDot}}" />
        <text x="${{peerCNode.x - peerCNode.w / 2 + 30}}" y="${{peerCNode.y - 30}}" font-size="12.5" font-weight="bold" fill="#000">DOWNLOADER | Peer_C</text>
        <text x="${{peerCNode.x}}" y="${{peerCNode.y - 10}}" text-anchor="middle" font-size="11" font-family="monospace" font-weight="bold" fill="#222">127.0.0.1:${{leecherPort}}</text>
        <text x="${{peerCNode.x}}" y="${{peerCNode.y + 10}}" text-anchor="middle" font-size="10.5" font-weight="bold" fill="${{pcDot}}">${{esc(pcStatus)}}</text>
        <text x="${{peerCNode.x}}" y="${{peerCNode.y + 26}}" text-anchor="middle" font-size="9.8" font-family="monospace" fill="#333">${{esc(pcMeta)}}</text>
        <text x="${{peerCNode.x}}" y="${{peerCNode.y + 42}}" text-anchor="middle" font-size="9.2" fill="#555">${{esc(pcSub)}}</text>
    </g>`;

    document.getElementById('vizNodes').innerHTML = nodesSvg;

    document.getElementById('btnReplayFlow').disabled = !flow;
    if (!activeAnim) {{
        if (flow) {{
            setVizStepState(3, flow.success ? 'ok' : 'fail');
            setVizNarration(summarizeTransferNarration(flow), flow.success ? 'ok' : 'err');
        }} else {{
            setVizStepState(0, '');
            setVizNarration(
                onlineSeeders > 0
                    ? `Live: ${{onlineSeeders}} online seeder(s) sending heartbeats to Tracker (:${{TRACKER_PORT}}). Click "Download & Watch Flow" in the nav bar to trace a live parallel download.`
                    : 'No seeders running yet. Click "Start / Reset" in the top nav bar to launch Peer_A and Peer_B.',
                ''
            );
        }}
    }}
}}

function renderVisualizer(data) {{
    const tr = data.last_transfer;
    if (tr && tr.seq && tr.seq > lastSeenTransferSeq) {{
        lastSeenTransferSeq = tr.seq;
        if (STATIC_VIEW) {{
            buildVizStatic(data, tr, null);
        }} else {{
            startFlowAnimation(tr);
        }}
    }} else if (!activeAnim) {{
        buildVizStatic(data, tr, null);
    }}
    if (!vizRafStarted) {{
        vizRafStarted = true;
        requestAnimationFrame(vizTick);
    }}
}}

function drawPacketPill(x, y, label, fill, stroke, textColor) {{
    const w = Math.max(64, label.length * 6.4 + 16);
    return `<g transform="translate(${{x.toFixed(1)}}, ${{y.toFixed(1)}})">
        <rect x="${{-w / 2}}" y="-10" width="${{w}}" height="20" rx="10" fill="${{fill}}" stroke="${{stroke}}" stroke-width="1.5" />
        <text x="0" y="3.5" text-anchor="middle" font-size="9.5" font-weight="bold" fill="${{textColor}}">${{esc(label)}}</text>
    </g>`;
}}

function groupWaveByPeer(transfers, waveIndex) {{
    // Group chunks sent to the same peer in exact waveIndex so pills never collide on one line
    const byPeer = {{}};
    for (const item of transfers) {{
        const attempts = item.attempts || [];
        const a = attempts[waveIndex];
        if (!a || !a.peer) continue;
        if (!byPeer[a.peer]) {{
            byPeer[a.peer] = {{ peer: a.peer, status: a.status, chunks: [] }};
        }}
        byPeer[a.peer].chunks.push(item.chunk_id.replace('.dat', ''));
        if (a.status !== 'PASS') byPeer[a.peer].status = a.status;
    }}
    return Object.values(byPeer);
}}

function drawWavePills(entries, reqStart, reqEnd, respEnd, p, isRetry) {{
    let out = '';
    for (const entry of entries) {{
        const node = vizLayout.seederPos[entry.peer];
        if (!node || !node.dataStart || !node.dataEnd) continue;
        const cLabel = entry.chunks.length >= 2 ? 'Part 1+2' : entry.chunks[0];

        if (p >= reqStart && p < reqEnd) {{
            // Request travels right -> left from Peer_C to Seeder
            const t = (p - reqStart) / (reqEnd - reqStart);
            const pt = lerpPoint(node.dataEnd, node.dataStart, t);
            if (isRetry) {{
                out += drawPacketPill(pt.x, pt.y, `RETRY ${{cLabel}}`, '#fffbeb', '#92400e', '#92400e');
            }} else {{
                out += drawPacketPill(pt.x, pt.y, `REQ ${{cLabel}}`, '#111', '#111', '#fff');
            }}
        }} else if (p >= reqEnd && p <= respEnd) {{
            // Response travels left -> right from Seeder to Peer_C
            const t = (p - reqEnd) / (respEnd - reqEnd);
            if (entry.status === 'PASS') {{
                const pt = lerpPoint(node.dataStart, node.dataEnd, t);
                out += drawPacketPill(pt.x, pt.y, `${{cLabel}} OK`, '#166534', '#14532d', '#fff');
            }} else if (entry.status === 'CORRUPT') {{
                const pt = lerpPoint(node.dataStart, node.dataEnd, Math.min(0.84, t * 0.95));
                out += drawPacketPill(pt.x, pt.y, 'X BAD SHA', '#fef2f2', '#991b1b', '#991b1b');
            }} else if (entry.status === 'TIMEOUT') {{
                const pt = lerpPoint(node.dataStart, node.dataEnd, Math.min(0.5, t * 0.7));
                out += drawPacketPill(pt.x, pt.y, 'X TIMEOUT', '#fef2f2', '#991b1b', '#991b1b');
            }} else {{
                const pt = lerpPoint(node.dataStart, node.dataEnd, Math.min(0.28, t * 0.4));
                out += drawPacketPill(pt.x, pt.y, 'X OFFLINE', '#fef2f2', '#991b1b', '#991b1b');
            }}
        }}
    }}
    return out;
}}

function vizTick(now) {{
    const dt = lastRafNow === null ? 16 : Math.min(80, Math.max(0, now - lastRafNow));
    lastRafNow = now;
    hbPhase = (hbPhase + (dt * Math.max(0.4, vizSpeed)) / 3600) % 1;

    const animLayer = document.getElementById('vizAnim');
    if (vizLayout && animLayer) {{
        let svg = '';

        // Live heartbeat pulses from online seeders to Tracker (matches POST /announce loop)
        vizLayout.seederList.forEach((s, idx) => {{
            if (s.alive && s.hbStart && s.hbEnd) {{
                const t = (hbPhase + idx * 0.27) % 1;
                const pt = lerpPoint(s.hbStart, s.hbEnd, t);
                const opacity = (t < 0.12 ? t / 0.12 : (t > 0.88 ? (1 - t) / 0.12 : 1)) * 0.65;
                svg += `<circle cx="${{pt.x.toFixed(1)}}" cy="${{pt.y.toFixed(1)}}" r="3.2" fill="#333" opacity="${{opacity.toFixed(2)}}" />`;
            }}
        }});

        if (activeAnim) {{
            activeAnim.progress = Math.min(1, activeAnim.progress + (dt * vizSpeed) / BASE_FLOW_MS);
            const p = activeAnim.progress;
            const flow = activeAnim.transfer;
            const transfers = flow.transfers || [];
            const maxWaves = Math.max(0, ...transfers.map(x => (x.attempts || []).length));

            let desiredReveal = null;
            if (p < 0.24) {{
                desiredReveal = {{ key: 'step1', maxRevealedWave: -1, showStep3: false, livePhase: 'discover' }};
            }} else if (p < 0.80) {{
                if (maxWaves === 0) {{
                    desiredReveal = {{ key: 'no_seeder', maxRevealedWave: -1, showStep3: false, livePhase: 'no_seeder' }};
                }} else {{
                    const waveSpan = (0.80 - 0.24) / maxWaves;
                    const waveIdx = Math.min(maxWaves - 1, Math.floor((p - 0.24) / waveSpan));
                    desiredReveal = {{
                        key: 'wave_' + waveIdx,
                        maxRevealedWave: waveIdx - 1,
                        showStep3: false,
                        livePhase: waveIdx === 0 ? 'pull' : 'retry',
                    }};
                }}
            }} else {{
                desiredReveal = {{ key: 'step3', maxRevealedWave: 999, showStep3: true, livePhase: 'done' }};
            }}

            if (desiredReveal && desiredReveal.key !== activeAnim.stageKey) {{
                activeAnim.stageKey = desiredReveal.key;
                if (lastOverview) buildVizStatic(lastOverview, flow, desiredReveal);
            }}

            if (p < 0.24) {{
                // Step 1: Control Plane ONLY along Top Rail (Peer_C -> Tracker -> Peer_C)
                setVizStepState(1, '');
                setVizNarration('Step 1 (Control Plane): Peer_C asks Tracker (:' + TRACKER_PORT + ') for metadata & online peer list along the top rail. No file chunks travel here.');
                if (p < 0.12) {{
                    const t = p / 0.12;
                    const pt = samplePolyline(vizLayout.topRail, t);
                    svg += drawPacketPill(pt.x, pt.y, 'GET /peers', '#111', '#111', '#fff');
                }} else {{
                    const t = (p - 0.12) / 0.12;
                    if (flow.tracker_failed) {{
                        const pt = samplePolyline(vizLayout.topRail, 1.0);
                        svg += drawPacketPill(pt.x, pt.y, 'X TRACKER FAIL', '#fef2f2', '#991b1b', '#991b1b');
                    }} else {{
                        const pt = samplePolyline(vizLayout.topRail, 1 - t);
                        svg += drawPacketPill(pt.x, pt.y, 'Peer List (JSON)', '#fff', '#111', '#111');
                    }}
                }}
            }} else if (p < 0.80) {{
                // Step 2: Direct P2P Data Plane strictly between Peer_C <-> Seeders (all real attempt waves in order)
                setVizStepState(2, '');
                if (maxWaves === 0) {{
                    setVizNarration('Step 2 (Aborted): No online seeder holds the required file part, so Peer_C cannot pull chunks.', 'err');
                }} else {{
                    const stepSpan = 0.80 - 0.24;
                    const waveSpan = stepSpan / maxWaves;
                    const waveIdx = Math.min(maxWaves - 1, Math.floor((p - 0.24) / waveSpan));
                    const wStart = 0.24 + waveIdx * waveSpan;
                    const wReqEnd = wStart + waveSpan * 0.40;
                    const wEnd = wStart + waveSpan;
                    const entries = groupWaveByPeer(transfers, waveIdx);

                    if (waveIdx === 0) {{
                        if (p < wReqEnd) {{
                            setVizNarration('Step 2 (Direct P2P Request): Peer_C sends HTTP GET directly to Seeders in parallel, bypassing the Tracker.');
                        }} else {{
                            setVizNarration('Step 2 (Direct P2P Transfer): Seeders send chunks directly to Peer_C for SHA-256 verification.');
                        }}
                    }} else {{
                        setVizNarration(`Step 2 (Failover Wave ${{waveIdx + 1}}): Previous peer failed/rejected -> Peer_C retries directly on backup seeder!`);
                    }}
                    svg += drawWavePills(entries, wStart, wReqEnd, wEnd, p, waveIdx > 0);
                }}
            }} else {{
                // Step 3: SHA-256 Verification & (if valid) SEEDING announcement along Bottom Rail
                setVizStepState(3, flow.success ? 'ok' : 'fail');
                setVizNarration(summarizeTransferNarration(flow), flow.success ? 'ok' : 'err');
                if (flow.success) {{
                    const t = Math.min(1, (p - 0.80) / 0.20);
                    const pt = samplePolyline(vizLayout.botRail, t);
                    svg += drawPacketPill(pt.x, pt.y, 'SHA OK -> SEEDING', '#ecfdf5', '#166534', '#166534');
                }}
            }}

            if (p >= 1) {{
                activeAnim = null;
                if (lastOverview) buildVizStatic(lastOverview, lastOverview.last_transfer, null);
            }}
        }}

        animLayer.innerHTML = svg;
    }}
    requestAnimationFrame(vizTick);
}}

async function refreshOverview() {{
    try {{
        const res = await fetch('/api/overview');
        if (!res.ok) return;
        const data = await res.json();
        renderOverview(data);
    }} catch (e) {{
        const pill = document.getElementById('busyPill');
        pill.textContent = 'DISCONNECTED';
        pill.className = 'status-pill err';
    }}
}}

refreshOverview();
setInterval(refreshOverview, 2000);
</script>
</body>
</html>
"""
