"""Automated tests for smart window/tab reuse (YouTube/WhatsApp), defensive local network monitor,
workspace file indexer + auto-pruning memory, built-in code editor runner, and safe Linux bridge."""
from __future__ import annotations

import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from core.window_manager import find_running_window, reuse_or_open_url
from core.network_monitor import LocalNetworkHealthMonitor
from core.system_indexer import SystemWorkspaceIndexer
from core.code_editor import run_code_snippet_headless
from actions.network_diagnostics_tool import network_diagnostics
from actions.system_index_tool import system_workspace
from actions.linux_bridge import linux_shell


class TestSmartWindowAndTabReuse(unittest.TestCase):
    def test_finds_existing_whatsapp_and_youtube_windows(self):
        mock_windows = [
            {"id": "101", "app": "WhatsApp", "title": "WhatsApp"},
            {"id": "202", "app": "chrome", "title": "Lo-Fi Beats - YouTube - Google Chrome"},
        ]
        wa = find_running_window("WhatsApp", windows=mock_windows)
        self.assertIsNotNone(wa)
        self.assertEqual(wa["id"], "101")

        yt = find_running_window("YouTube", windows=mock_windows)
        self.assertIsNotNone(yt)
        self.assertEqual(yt["id"], "202")

    def test_youtube_reuse_uses_existing_tab_not_new_window(self):
        mock_windows = [{"id": "202", "app": "chrome", "title": "Home - YouTube - Google Chrome"}]
        with patch("core.window_manager.focus_existing_window", return_value=True), \
             patch("core.window_manager._PYAUTOGUI", False):
            res = reuse_or_open_url("https://www.youtube.com", match_title="YouTube", windows=mock_windows)
            self.assertTrue(res["reused"])
            self.assertIn("YouTube", res["message"])


class TestDefensiveNetworkMonitor(unittest.TestCase):
    def test_local_snapshot_and_tool_dispatch(self):
        mon = LocalNetworkHealthMonitor(interval_sec=30.0)
        snap = mon.collect_snapshot(probe_internet=False)
        self.assertIn("listening_ports_count", snap)
        self.assertIn("active_interfaces", snap)
        self.assertTrue(snap["online"])

        out = network_diagnostics({"action": "local_ports"})
        self.assertIsInstance(out, str)
        self.assertGreater(len(out), 5)


class TestWorkspaceIndexerAndSmartMemoryPruner(unittest.TestCase):
    def test_scan_and_search_and_prune_memory(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "notes_dbms.txt").write_text("DBMS notes", encoding="utf-8")
            (root / "__pycache__").mkdir()
            (root / "__pycache__" / "junk.pyc").write_bytes(b"00")
            idx = SystemWorkspaceIndexer(index_path=root / "idx.json", scan_roots=[root])
            res = idx.scan_now()
            self.assertEqual(res["indexed_files"], 1)
            hits = idx.search("dbms")
            self.assertEqual(len(hits), 1)
            self.assertEqual(hits[0]["name"], "notes_dbms.txt")

            now = time.time()
            items = [
                {"text": "User studies DBMS and Python", "importance": 5, "pinned": True, "timestamp": now - 90 * 86400},
                {"text": "Random temporary chat noise", "importance": 1, "pinned": False, "timestamp": now - 30 * 86400},
                {"text": "User studies DBMS and Python", "importance": 5, "pinned": True, "timestamp": now},  # duplicate
            ]
            kept, removed = idx.prune_unimportant_data(items, max_age_days=14.0, min_importance=3)
            self.assertEqual(len(kept), 1)
            self.assertEqual(removed, 2)


class TestBuiltInCodeEditorAndSafeLinuxBridge(unittest.TestCase):
    def test_code_editor_runner_and_workspace_tool(self):
        res = run_code_snippet_headless("print(6 * 7)")
        self.assertTrue(res["ok"])
        self.assertEqual(res["stdout"].strip(), "42")

        out = system_workspace({"action": "run_code", "code": "print('silent_editor_ok')"})
        self.assertEqual(out, "silent_editor_ok")

    def test_safe_linux_bridge_allows_benign_and_blocks_destructive(self):
        ok_out = linux_shell({"command": "echo silent_linux_ready"})
        self.assertIn("silent_linux_ready", ok_out)

        blocked = linux_shell({"command": "rm -rf /tmp/some_folder"})
        self.assertIn("Confirmation required", blocked)


if __name__ == "__main__":
    unittest.main()
