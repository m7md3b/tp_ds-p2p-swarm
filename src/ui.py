#!/usr/bin/env python3
"""
Cross-Platform Terminal Color Helper (Windows, Linux, macOS)
Uses only the Python 3.8+ standard library.
Enables ANSI escape sequences on Windows 10/11 consoles automatically.
"""

import os
import sys


def _enable_windows_ansi() -> bool:
    if os.name != "nt":
        return True
    try:
        import ctypes

        kernel32 = ctypes.windll.kernel32
        handle = kernel32.GetStdHandle(-11)  # STD_OUTPUT_HANDLE
        mode = ctypes.c_uint32()
        if not kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
            return False
        ENABLE_VIRTUAL_TERMINAL_PROCESSING = 0x0004
        return bool(kernel32.SetConsoleMode(handle, mode.value | ENABLE_VIRTUAL_TERMINAL_PROCESSING))
    except Exception:
        return False


def _supports_color() -> bool:
    if os.environ.get("NO_COLOR"):
        return False
    if os.environ.get("FORCE_COLOR") == "1":
        return True
    if os.name == "nt":
        return _enable_windows_ansi()
    return hasattr(sys.stdout, "isatty") and sys.stdout.isatty()


USE_COLOR = _supports_color()


class C:
    RESET = "\033[0m" if USE_COLOR else ""
    BOLD = "\033[1m" if USE_COLOR else ""
    DIM = "\033[2m" if USE_COLOR else ""

    RED = "\033[91m" if USE_COLOR else ""
    GREEN = "\033[92m" if USE_COLOR else ""
    YELLOW = "\033[93m" if USE_COLOR else ""
    BLUE = "\033[94m" if USE_COLOR else ""
    MAGENTA = "\033[95m" if USE_COLOR else ""
    CYAN = "\033[96m" if USE_COLOR else ""
    WHITE = "\033[97m" if USE_COLOR else ""


def init_console() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def c_text(text: str, *styles: str) -> str:
    if not USE_COLOR or not styles:
        return str(text)
    return "".join(styles) + str(text) + C.RESET


def banner(title: str, subtitle: str = "") -> None:
    line = "=" * 72
    print(c_text(line, C.CYAN, C.BOLD))
    print(c_text(f"  {title}", C.WHITE, C.BOLD))
    if subtitle:
        print(c_text(f"  {subtitle}", C.CYAN))
    print(c_text(line, C.CYAN, C.BOLD))


def section(title: str) -> None:
    print("\n" + c_text(f"--- {title} ", C.BLUE, C.BOLD) + c_text("-" * max(4, 66 - len(title)), C.DIM))


def ok(msg: str) -> str:
    return c_text("[OK] ", C.GREEN, C.BOLD) + msg


def info(msg: str) -> str:
    return c_text("[*] ", C.CYAN, C.BOLD) + msg


def warn(msg: str) -> str:
    return c_text("[!] ", C.YELLOW, C.BOLD) + msg


def err(msg: str) -> str:
    return c_text("[FAIL] ", C.RED, C.BOLD) + msg


def dim(msg: str) -> str:
    return c_text(msg, C.DIM)


def badge_pass(label: str = "PASS") -> str:
    return c_text(label, C.GREEN, C.BOLD)


def badge_fail(label: str = "FAIL") -> str:
    return c_text(label, C.RED, C.BOLD)


def badge_warn(label: str = "WARN") -> str:
    return c_text(label, C.YELLOW, C.BOLD)
