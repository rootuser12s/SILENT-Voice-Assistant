"""GitHub and local Git operations with token redaction and explicit publishing intent."""
from __future__ import annotations
import json
import os
import subprocess
from pathlib import Path
import requests

ROOT = Path(__file__).resolve().parents[1]

def _token() -> str:
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    if token:
        return token
    cfg = ROOT / "config" / "api_keys.json"
    try:
        return str(json.loads(cfg.read_text(encoding="utf-8")).get("github_token", "")).strip()
    except Exception:
        return ""

def _git(repo: Path, args: list[str]) -> str:
    if not (repo / ".git").exists():
        return f"Not a Git repository: {repo}"
    try:
        result = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, timeout=30)
        output = (result.stdout + result.stderr).strip()
        return output or ("Git command completed." if result.returncode == 0 else f"Git exited with {result.returncode}.")
    except Exception as exc:
        return f"Git operation failed: {type(exc).__name__}: {exc}"

def github_tools(parameters: dict, player=None) -> str:
    p = parameters or {}
    action = str(p.get("action", "status")).strip().lower()
    repo = Path(str(p.get("repo_path", "."))).expanduser().resolve()
    if action == "status":
        return _git(repo, ["status", "--short", "--branch"])
    if action == "diff":
        return _git(repo, ["diff", "--", "."])
    if action == "log":
        return _git(repo, ["log", "-5", "--oneline"])
    if action == "commit":
        message = str(p.get("message", "")).strip()
        if not message:
            return "A commit message is required. Nothing was committed."
        add = _git(repo, ["add", "-A"])
        if "failed" in add.lower() or "not a git repository" in add.lower():
            return add
        return _git(repo, ["commit", "-m", message])
    if action == "push":
        if not bool(p.get("publish_confirmed", False)):
            return "Push not performed. Reissue the request with publish_confirmed=true after explicitly asking SILENT to publish/push these changes."
        return _git(repo, ["push"])
    if action in {"list_issues", "create_issue", "create_pr"}:
        token = _token()
        owner = str(p.get("owner", "")).strip()
        name = str(p.get("repository", "")).strip()
        if not owner or not name:
            return "Provide GitHub owner and repository."
        if not token:
            return "GitHub token missing. Set GITHUB_TOKEN or config/api_keys.json github_token; do not paste the token into chat."
        url = f"https://api.github.com/repos/{owner}/{name}/issues"
        headers = {"Accept": "application/vnd.github+json", "Authorization": f"Bearer {token}", "X-GitHub-Api-Version": "2022-11-28"}
        try:
            if action == "list_issues":
                r = requests.get(url, headers=headers, params={"state": "open", "per_page": 10}, timeout=20)
            elif action == "create_issue":
                title = str(p.get("title", "")).strip()
                body = str(p.get("body", "")).strip()
                if not title or not body:
                    return "Issue title and body are required."
                r = requests.post(url, headers=headers, json={"title": title, "body": body}, timeout=20)
            else:
                title = str(p.get("title", "")).strip()
                body = str(p.get("body", "")).strip()
                head = str(p.get("head", "")).strip()
                base = str(p.get("base", "main")).strip()
                if not title or not body or not head:
                    return "Pull request title, body, and head branch are required."
                r = requests.post(f"https://api.github.com/repos/{owner}/{name}/pulls", headers=headers,
                                  json={"title": title, "body": body, "head": head, "base": base}, timeout=20)
            if not r.ok:
                return f"GitHub API error {r.status_code}: {r.text[:500]}"
            data = r.json()
            if action == "list_issues":
                return "\n".join(f"#{i['number']} {i['title']} — {i['html_url']}" for i in data if "pull_request" not in i) or "No open issues."
            label = "Pull request" if action == "create_pr" else "Issue"
            return f"{label} created: #{data.get('number')} {data.get('html_url')}"
        except Exception as exc:
            return f"GitHub request failed: {type(exc).__name__}: {exc}"
    return "Supported actions: status, diff, log, commit, push, list_issues, create_issue, create_pr."

TOOL = {"name": "github_tools", "description": "Use Git/GitHub: inspect status/diff/log, commit local code, push only after explicit publish intent, list or create issues. Never print or reveal the GitHub token.", "parameters": {"type": "OBJECT", "properties": {"action": {"type": "STRING", "description": "status | diff | log | commit | push | list_issues | create_issue | create_pr"}, "repo_path": {"type": "STRING", "description": "Local repository path"}, "message": {"type": "STRING", "description": "Commit message"}, "publish_confirmed": {"type": "BOOLEAN", "description": "true only when user explicitly asked to publish/push"}, "owner": {"type": "STRING", "description": "GitHub owner"}, "repository": {"type": "STRING", "description": "GitHub repository name"}, "title": {"type": "STRING", "description": "Issue title"}, "body": {"type": "STRING", "description": "Issue/PR body"}, "head": {"type": "STRING", "description": "Pull request source branch"}, "base": {"type": "STRING", "description": "Pull request target branch; default main"}}, "required": ["action"]}, "handler": github_tools}
