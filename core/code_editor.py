"""
core/code_editor.py — Built-In Holographic Code Editor for SILENT V2.

Allows the user (and SILENT) to create, open, edit, save, syntax-highlight, and run
Python / code files directly inside SILENT V2 without depending on an external IDE.
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path
from typing import Optional

try:
    from PyQt6.QtCore import Qt
    from PyQt6.QtGui import QColor, QFont, QSyntaxHighlighter, QTextCharFormat
    from PyQt6.QtWidgets import (
        QDialog,
        QFileDialog,
        QHBoxLayout,
        QLabel,
        QMessageBox,
        QPlainTextEdit,
        QPushButton,
        QSplitter,
        QVBoxLayout,
    )
    _HAVE_QT = True
except Exception:
    _HAVE_QT = False


if _HAVE_QT:
    class _PythonHighlighter(QSyntaxHighlighter):
        def __init__(self, doc):
            super().__init__(doc)
            self._rules: list[tuple[re.Pattern, QTextCharFormat]] = []

            kw_fmt = QTextCharFormat()
            kw_fmt.setForeground(QColor("#38e8ff"))
            kw_fmt.setFontWeight(QFont.Weight.Bold)
            kws = (
                "and|as|assert|async|await|break|class|continue|def|del|elif|else|except|"
                "False|finally|for|from|global|if|import|in|is|lambda|None|nonlocal|not|or|"
                "pass|raise|return|True|try|while|with|yield"
            )
            self._rules.append((re.compile(rf"\b({kws})\b"), kw_fmt))

            str_fmt = QTextCharFormat()
            str_fmt.setForeground(QColor("#8fffa8"))
            self._rules.append((re.compile(r'"[^"\\]*(\\.[^"\\]*)*"'), str_fmt))
            self._rules.append((re.compile(r"'[^'\\]*(\\.[^'\\]*)*'"), str_fmt))

            num_fmt = QTextCharFormat()
            num_fmt.setForeground(QColor("#ffbe6b"))
            self._rules.append((re.compile(r"\b\d+(\.\d+)?\b"), num_fmt))

            com_fmt = QTextCharFormat()
            com_fmt.setForeground(QColor("#6288a8"))
            self._rules.append((re.compile(r"#[^\n]*"), com_fmt))

        def highlightBlock(self, text: str) -> None:
            for pattern, fmt in self._rules:
                for m in pattern.finditer(text):
                    self.setFormat(m.start(), m.end() - m.start(), fmt)


    class SilentCodeEditorDialog(QDialog):
        """Self-contained SILENT V2 Holographic Code Editor with syntax highlighting & live runner."""

        def __init__(self, parent=None, file_path: Optional[str] = None):
            super().__init__(parent)
            self.setWindowTitle("SILENT V2 — Built-In Code Editor")
            self.resize(980, 660)
            self._current_path: Optional[Path] = Path(file_path) if file_path else None

            self.setStyleSheet(
                "QDialog { background: #030d1d; color: #dff8ff; }"
                "QPushButton { background: #062140; color: #bfefff; border: 1px solid #00c8ff; "
                "border-radius: 5px; padding: 5px 12px; font-weight: bold; }"
                "QPushButton:hover { background: #0a4d82; color: #ffffff; }"
                "QPlainTextEdit { background: #020916; color: #e6fbff; border: 1px solid #0c4b75; "
                "border-radius: 6px; font-family: Consolas, 'Courier New', monospace; font-size: 13px; }"
            )

            root = QVBoxLayout(self)
            bar = QHBoxLayout()
            self.path_lbl = QLabel("Untitled.py")
            self.path_lbl.setStyleSheet("color: #66e8ff; font-weight: bold;")
            self.new_btn = QPushButton("New")
            self.open_btn = QPushButton("Open")
            self.save_btn = QPushButton("Save")
            self.run_btn = QPushButton("▶ Run Python")
            self.run_btn.setStyleSheet(
                "QPushButton { background: #07452c; color: #8dffbe; border: 1px solid #22ff99; "
                "border-radius: 5px; padding: 5px 14px; font-weight: bold; }"
                "QPushButton:hover { background: #0b6942; }"
            )
            for w in (self.new_btn, self.open_btn, self.save_btn, self.run_btn):
                bar.addWidget(w)
            bar.addStretch(1)
            bar.addWidget(self.path_lbl)
            root.addLayout(bar)

            splitter = QSplitter(Qt.Orientation.Vertical)
            self.editor = QPlainTextEdit()
            self.editor.setTabStopDistance(28)
            self._highlighter = _PythonHighlighter(self.editor.document())

            self.output = QPlainTextEdit()
            self.output.setReadOnly(True)
            self.output.setPlaceholderText("Execution output will appear here...")

            splitter.addWidget(self.editor)
            splitter.addWidget(self.output)
            splitter.setSizes([460, 170])
            root.addWidget(splitter, 1)

            self.new_btn.clicked.connect(self.new_file)
            self.open_btn.clicked.connect(self.open_file_dialog)
            self.save_btn.clicked.connect(self.save_file)
            self.run_btn.clicked.connect(self.run_current_code)

            if self._current_path and self._current_path.exists():
                self.load_file(self._current_path)

        def new_file(self) -> None:
            self._current_path = None
            self.editor.clear()
            self.path_lbl.setText("Untitled.py")

        def load_file(self, path: str | Path) -> None:
            p = Path(path)
            self._current_path = p
            self.editor.setPlainText(p.read_text(encoding="utf-8", errors="replace"))
            self.path_lbl.setText(str(p))

        def open_file_dialog(self) -> None:
            fname, _ = QFileDialog.getOpenFileName(
                self, "Open Code File", str(Path.cwd()),
                "Code Files (*.py *.js *.html *.css *.json *.txt *.sh *.md);;All Files (*)",
            )
            if fname:
                self.load_file(fname)

        def save_file(self) -> bool:
            if self._current_path is None:
                fname, _ = QFileDialog.getSaveFileName(
                    self, "Save Code File", str(Path.cwd() / "script.py"),
                    "Python Files (*.py);;All Files (*)",
                )
                if not fname:
                    return False
                self._current_path = Path(fname)
            self._current_path.write_text(self.editor.toPlainText(), encoding="utf-8")
            self.path_lbl.setText(str(self._current_path))
            self.output.appendPlainText(f"[Saved] {self._current_path}")
            return True

        def run_current_code(self) -> None:
            code = self.editor.toPlainText()
            if not code.strip():
                self.output.setPlainText("[Info] Editor is empty.")
                return
            self.output.setPlainText("[Running...]\n")
            try:
                res = subprocess.run(
                    [sys.executable, "-c", code],
                    capture_output=True, text=True, timeout=15,
                )
                out_text = (res.stdout or "") + (res.stderr or "")
                self.output.setPlainText(out_text or f"[Exited with code {res.returncode}]")
            except subprocess.TimeoutExpired:
                self.output.setPlainText("[Timeout] Script exceeded 15s execution limit.")
            except Exception as e:
                self.output.setPlainText(f"[Error] {e}")


def run_code_snippet_headless(code: str, timeout: int = 10) -> dict:
    """Headless helper used by SILENT tools & tests to run Python code cleanly."""
    try:
        res = subprocess.run(
            [sys.executable, "-c", str(code)],
            capture_output=True, text=True, timeout=max(1, min(30, int(timeout))),
        )
        return {"ok": res.returncode == 0, "returncode": res.returncode, "stdout": res.stdout, "stderr": res.stderr}
    except subprocess.TimeoutExpired:
        return {"ok": False, "returncode": -1, "stdout": "", "stderr": "Execution timed out."}
    except Exception as e:
        return {"ok": False, "returncode": -1, "stdout": "", "stderr": str(e)}
