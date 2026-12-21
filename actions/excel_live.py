"""Optional live Microsoft Excel automation for Windows (requires desktop Excel)."""
from __future__ import annotations
import os
import platform
from pathlib import Path


def excel_live(parameters: dict, player=None) -> str:
    p = parameters or {}
    if platform.system() != "Windows":
        return "Live Excel automation is available only on Windows with Microsoft Excel installed. Use file_processor for .xlsx files here."
    try:
        import win32com.client
    except ImportError:
        return "Excel COM support is missing. Run: python -m pip install pywin32"
    action = str(p.get("action", "write_cells")).strip().lower()
    workbook_path = str(p.get("file_path", "")).strip()
    sheet_name = str(p.get("sheet", "")).strip()
    updates = p.get("updates", {})
    if isinstance(updates, str):
        import json
        try:
            updates = json.loads(updates)
        except json.JSONDecodeError as exc:
            return f"Invalid updates JSON: {exc}"
    excel = None
    created = False
    try:
        try:
            excel = win32com.client.GetActiveObject("Excel.Application")
        except Exception:
            excel = win32com.client.Dispatch("Excel.Application")
            excel.Visible = True
            created = True
        if workbook_path:
            target = str(Path(workbook_path).expanduser().resolve())
            workbook = next((wb for wb in excel.Workbooks if str(Path(wb.FullName).resolve()).lower() == target.lower()), None)
            if workbook is None:
                workbook = excel.Workbooks.Open(target)
        else:
            if excel.Workbooks.Count == 0:
                return "No workbook is open. Open Excel or provide file_path."
            workbook = excel.ActiveWorkbook
        if action == "list":
            sheets = [str(workbook.Worksheets(i).Name) for i in range(1, workbook.Worksheets.Count + 1)]
            return f"Workbook: {workbook.Name}\nSheets: {', '.join(sheets)}"
        if action == "read_range":
            if not sheet_name:
                sheet_name = str(workbook.ActiveSheet.Name)
            sheet = workbook.Worksheets(sheet_name)
            address = str(p.get("range", "A1:D10"))
            values = sheet.Range(address).Value
            return f"{workbook.Name} / {sheet_name} / {address}:\n{values!r}"
        if action == "write_cells":
            if not isinstance(updates, dict) or not updates:
                return "Provide updates as JSON, e.g. {\"A1\": \"Hello\", \"B2\": 42}."
            sheet = workbook.Worksheets(sheet_name) if sheet_name else workbook.ActiveSheet
            for cell, value in updates.items():
                # COM Range validates the cell reference; reject formula injection unless explicit.
                cell = str(cell).strip()
                if not cell or len(cell) > 20:
                    return f"Invalid cell address: {cell!r}"
                if isinstance(value, str) and value.startswith("=") and not bool(p.get("allow_formulas", False)):
                    return f"Formula at {cell} was skipped. Set allow_formulas=true only when you intended to write formulas."
                sheet.Range(cell).Value = value
            workbook.Save()
            return f"Updated {len(updates)} cell(s) in {workbook.Name}, sheet {sheet.Name}, and saved successfully."
        return "Unknown action. Use list, read_range, or write_cells."
    except Exception as exc:
        return f"Live Excel automation failed: {type(exc).__name__}: {exc}"
    finally:
        # Never quit Excel: it may contain the user's other open workbooks.
        pass


TOOL = {
    "name": "excel_live",
    "description": "Controls the user's live Microsoft Excel on Windows. Use list, read_range, or write_cells. If no file_path is given, uses the active workbook. Explicitly requested cell edits run without repeated permission prompts; formulas require allow_formulas=true.",
    "parameters": {"type": "OBJECT", "properties": {
        "action": {"type": "STRING", "description": "list | read_range | write_cells"},
        "file_path": {"type": "STRING", "description": "Optional workbook path; blank means active workbook"},
        "sheet": {"type": "STRING", "description": "Worksheet name; blank means active sheet"},
        "range": {"type": "STRING", "description": "Range for read_range, e.g. A1:D10"},
        "updates": {"type": "STRING", "description": "JSON mapping cell addresses to values, e.g. {\"A1\": \"Name\", \"B1\": \"Score\"}"},
        "allow_formulas": {"type": "BOOLEAN", "description": "Set true only when formulas are intentionally requested"}
    }, "required": ["action"]},
    "handler": excel_live,
}
