"""
actions/system_index_tool.py — Workspace File Indexer, Smart Memory Cleanup & Built-In Code Editor Tool.
"""
from __future__ import annotations

from pathlib import Path
from core.system_indexer import get_system_indexer
from core.code_editor import run_code_snippet_headless


def system_workspace(parameters: dict, response=None, player=None, session_memory=None) -> str:
    params = parameters or {}
    action = str(params.get("action", "find_file")).lower().strip()
    indexer = get_system_indexer()

    if action == "scan_workspace":
        res = indexer.scan_now()
        return f"Workspace scan complete: indexed {res['indexed_files']} files across {len(res['roots_scanned'])} folders."

    if action == "find_file":
        query = str(params.get("query") or "").strip()
        if not query:
            return "Provide a 'query' filename or keyword to locate."
        matches = indexer.search(query, limit=10)
        if not matches:
            indexer.scan_now()
            matches = indexer.search(query, limit=10)
        if not matches:
            return f"No indexed files found matching '{query}'."
        return "Found files:\n" + "\n".join(f"- {m['name']} -> {m['path']}" for m in matches)

    if action == "open_code_editor":
        file_path = params.get("file_path")
        if player and hasattr(player, "open_code_editor"):
            player.open_code_editor(file_path=file_path)
            return f"Opened SILENT V2 built-in Code Editor{f' ({file_path})' if file_path else ''}."
        return "SILENT V2 Code Editor is available in the desktop GUI (Tools -> Code Editor)."

    if action == "run_code":
        code = str(params.get("code") or "").strip()
        if not code:
            return "Provide Python 'code' to run."
        res = run_code_snippet_headless(code, timeout=int(params.get("timeout", 10)))
        out = (res.get("stdout") or "") + (res.get("stderr") or "")
        return out.strip() or f"Exited with code {res.get('returncode')}"

    if action == "save_code_file":
        file_path = str(params.get("file_path") or "").strip()
        code = str(params.get("code") or "")
        if not file_path:
            return "Provide 'file_path' inside your workspace/home folder."
        target = Path(file_path).expanduser().resolve()
        home = Path.home().resolve()
        base = Path(__file__).resolve().parent.parent.resolve()
        if not (str(target).startswith(str(home)) or str(target).startswith(str(base))):
            return "Blocked: save_code_file only writes inside your home or SILENT workspace directory."
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(code, encoding="utf-8")
        return f"Saved code file: {target}"

    return f"Unknown system_workspace action: '{action}'"


TOOL = {
    "name": "system_workspace",
    "description": (
        "Scan and search indexed user files/projects, open SILENT's built-in Code Editor, "
        "save code files, or run Python scripts directly inside SILENT."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "STRING",
                "description": "scan_workspace | find_file | open_code_editor | save_code_file | run_code",
            },
            "query": {"type": "STRING", "description": "Filename or keyword for find_file"},
            "file_path": {"type": "STRING", "description": "Path to open in Code Editor or save"},
            "code": {"type": "STRING", "description": "Code content for save_code_file or run_code"},
            "timeout": {"type": "INTEGER", "description": "Timeout seconds for run_code (default: 10)"},
        },
        "required": ["action"],
    },
    "handler": system_workspace,
}
