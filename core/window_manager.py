"""
core/window_manager.py — Smart Existing-Window & Browser-Tab Reuse for SILENT V2.

Before launching any application (WhatsApp, Chrome, Edge, YouTube, VS Code, etc.),
checks whether a matching window is already open and focuses/reuses it instead of
spawning duplicate windows or redundant browser tabs.
"""
from __future__ import annotations

import platform
import subprocess
import time
from typing import Optional

try:
    import pyautogui
    pyautogui.FAILSAFE = True
    _PYAUTOGUI = True
except ImportError:
    _PYAUTOGUI = False

try:
    import pyperclip
    _PYPERCLIP = True
except ImportError:
    _PYPERCLIP = False

_SYSTEM = platform.system().lower()
_WIN_HIDE = {"creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0)} if _SYSTEM == "windows" else {}

_BROWSER_TITLES = ("chrome", "google chrome", "edge", "microsoft edge", "firefox", "brave", "opera")


def list_open_windows() -> list[dict]:
    """Return list of currently visible top-level windows: [{'title': str, 'app': str, 'id': str}]."""
    windows: list[dict] = []
    if _SYSTEM == "windows":
        try:
            ps = (
                "Get-Process | Where-Object {$_.MainWindowTitle -ne ''} | "
                "ForEach-Object {\"$($_.Id)|$($_.ProcessName)|$($_.MainWindowTitle)\"}"
            )
            res = subprocess.run(
                ["powershell", "-NoProfile", "-NonInteractive", "-Command", ps],
                capture_output=True, text=True, timeout=5, **_WIN_HIDE,
            )
            for line in (res.stdout or "").splitlines():
                parts = line.split("|", 2)
                if len(parts) == 3 and parts[2].strip():
                    windows.append({"id": parts[0].strip(), "app": parts[1].strip(), "title": parts[2].strip()})
        except Exception:
            pass
    elif _SYSTEM == "linux":
        try:
            res = subprocess.run(["wmctrl", "-lx"], capture_output=True, text=True, timeout=4)
            if res.returncode == 0:
                for line in (res.stdout or "").splitlines():
                    parts = line.split(None, 4)
                    if len(parts) >= 5:
                        windows.append({"id": parts[0], "app": parts[2], "title": parts[4].strip()})
        except Exception:
            pass
    elif _SYSTEM == "darwin":
        try:
            script = 'tell application "System Events" to get {name, title of windows} of (processes where visible is true)'
            res = subprocess.run(["osascript", "-e", script], capture_output=True, text=True, timeout=4)
            if res.returncode == 0 and res.stdout.strip():
                windows.append({"id": "mac", "app": "macOS", "title": res.stdout.strip()})
        except Exception:
            pass
    return windows


def find_running_window(query: str, windows: Optional[list[dict]] = None) -> Optional[dict]:
    """Find an already-open window matching `query` (by title or process/app name)."""
    q = str(query or "").strip().lower()
    if not q:
        return None
    win_list = windows if windows is not None else list_open_windows()
    # Exact/strong title match first
    for w in win_list:
        title = str(w.get("title", "")).lower()
        app = str(w.get("app", "")).lower()
        if q in title or q in app:
            return w
    return None


def focus_existing_window(query: str, windows: Optional[list[dict]] = None) -> bool:
    """If a window matching `query` is already open, bring it to foreground and return True."""
    match = find_running_window(query, windows=windows)
    if match is None:
        return False

    title = match["title"]
    win_id = match["id"]
    try:
        if _SYSTEM == "windows":
            safe_title = title.replace('"', "")
            script = (
                f'$ws = New-Object -ComObject WScript.Shell; '
                f'if (-not $ws.AppActivate({win_id})) {{ $ws.AppActivate("{safe_title}") }}'
            )
            subprocess.run(
                ["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
                capture_output=True, timeout=4, **_WIN_HIDE,
            )
            time.sleep(0.35)
            return True
        if _SYSTEM == "linux":
            res = subprocess.run(["wmctrl", "-i", "-a", win_id], capture_output=True, timeout=4)
            if res.returncode == 0:
                time.sleep(0.25)
                return True
            res2 = subprocess.run(["xdotool", "windowactivate", win_id], capture_output=True, timeout=4)
            if res2.returncode == 0:
                time.sleep(0.25)
                return True
        if _SYSTEM == "darwin":
            app = match.get("app") or query
            subprocess.run(
                ["osascript", "-e", f'tell application "{app}" to activate'],
                capture_output=True, timeout=4,
            )
            time.sleep(0.3)
            return True
    except Exception:
        pass
    return False


def _paste_into_active(text: str) -> None:
    if not _PYAUTOGUI:
        return
    mod = "command" if _SYSTEM == "darwin" else "ctrl"
    if _PYPERCLIP:
        pyperclip.copy(text)
        time.sleep(0.08)
        pyautogui.hotkey(mod, "v")
    else:
        pyautogui.write(text, interval=0.025)


def reuse_or_open_url(
    url: str,
    match_title: str = "",
    in_page_search: str = "",
    windows: Optional[list[dict]] = None,
) -> dict:
    """
    Smart URL/App navigator:
    1. If a window matching `match_title` (e.g. 'YouTube', 'WhatsApp') is already open:
       - Focuses that exact window instead of opening a new tab/window.
       - If `match_title` is YouTube and `in_page_search` is given, uses YouTube's
         native `/` search shortcut inside the existing YouTube tab!
       - Otherwise navigates inside the active tab via Ctrl+L -> URL -> Enter.
    2. Else if any browser window is already open:
       - Focuses the existing browser and navigates in-place via Ctrl+L (or Ctrl+T if needed)
         without spawning a brand-new browser window.
    3. Else opens the URL with the OS default browser.

    Returns dict: {'reused': bool, 'method': str, 'message': str}
    """
    win_list = windows if windows is not None else list_open_windows()
    mod = "command" if _SYSTEM == "darwin" else "ctrl"

    # Case 1: Specific site/app tab already open (e.g., YouTube or WhatsApp Web)
    if match_title and focus_existing_window(match_title, windows=win_list):
        if _PYAUTOGUI and "youtube" in match_title.lower() and in_page_search:
            time.sleep(0.25)
            pyautogui.press("/")  # YouTube native search bar shortcut
            time.sleep(0.25)
            pyautogui.hotkey(mod, "a")
            _paste_into_active(in_page_search)
            time.sleep(0.15)
            pyautogui.press("enter")
            return {
                "reused": True,
                "method": "youtube_in_page_search",
                "message": f"Reused existing YouTube tab and searched: '{in_page_search}'",
            }
        if _PYAUTOGUI and url:
            time.sleep(0.2)
            pyautogui.hotkey(mod, "l")
            time.sleep(0.15)
            _paste_into_active(url)
            time.sleep(0.12)
            pyautogui.press("enter")
            return {
                "reused": True,
                "method": "reused_matching_window",
                "message": f"Reused existing '{match_title}' window for {url}",
            }
        return {
            "reused": True,
            "method": "focused_matching_window",
            "message": f"Focused already-open '{match_title}' window.",
        }

    # Case 2: Any existing browser window is open -> reuse it instead of opening a new browser instance
    for b_name in _BROWSER_TITLES:
        if focus_existing_window(b_name, windows=win_list):
            if _PYAUTOGUI and url:
                time.sleep(0.2)
                pyautogui.hotkey(mod, "l")
                time.sleep(0.15)
                _paste_into_active(url)
                time.sleep(0.12)
                pyautogui.press("enter")
                return {
                    "reused": True,
                    "method": "reused_browser_address_bar",
                    "message": f"Reused existing {b_name} browser window to open {url}",
                }
            break

    # Case 3: No matching browser open -> launch OS default
    try:
        if _SYSTEM == "darwin":
            subprocess.Popen(["open", url])
        elif _SYSTEM == "linux":
            subprocess.Popen(["xdg-open", url])
        else:
            subprocess.Popen(["cmd", "/c", "start", "", url], shell=False)
        return {"reused": False, "method": "os_open", "message": f"Opened {url} in default browser."}
    except Exception as e:
        return {"reused": False, "method": "error", "message": f"Failed to open {url}: {e}"}
