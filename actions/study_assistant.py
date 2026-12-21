"""
actions/study_assistant.py — Action Tool for Document Understanding & Study Mode in SILENT V2.

Auto-discovered by `core/action_loader.py` so SILENT V2 can upload syllabi/notes,
explain units in simple English or Hinglish, generate short/long exam answers,
create revision notes, generate MCQs, and compare documents via voice or text.
"""
from __future__ import annotations

from pathlib import Path
from core.document_engine import DOCUMENT_ENGINE
from core.study_mode import STUDY_MANAGER


def study_assistant(parameters: dict | None = None, player=None, **_kw) -> str:
    params = parameters or {}
    action = str(params.get("action") or "ask").strip().lower()
    file_path = str(params.get("file_path") or "").strip()
    query = str(params.get("query") or params.get("topic") or "").strip()
    unit = str(params.get("unit") or "").strip()
    count = int(params.get("count") or 10)

    if file_path and Path(file_path).exists():
        doc = STUDY_MANAGER.upload_study_material(file_path)
        if action == "upload":
            units_str = ", ".join(doc.units.keys())
            return f"Loaded '{doc.filename}' ({doc.total_pages_or_sections} page(s)/section(s)). Detected units: {units_str}."

    if unit:
        STUDY_MANAGER.current_unit = unit

    if action in ("explain", "explain_hinglish"):
        res = STUDY_MANAGER.explain_topic(query, hinglish=("hinglish" in action or "hinglish" in query.lower()))
    elif action == "short_notes":
        res = STUDY_MANAGER.generate_notes(detailed=False)
    elif action == "detailed_notes":
        res = STUDY_MANAGER.generate_notes(detailed=True)
    elif action == "short_exam_answers":
        res = STUDY_MANAGER.generate_exam_answers(mode="short")
    elif action == "long_exam_answers":
        res = STUDY_MANAGER.generate_exam_answers(mode="long")
    elif action == "mcqs":
        res = STUDY_MANAGER.format_mcqs_as_text(count=count)
    elif action == "compare":
        docs = DOCUMENT_ENGINE.list_documents()
        if len(docs) >= 2:
            res = DOCUMENT_ENGINE.compare_documents(docs[-2].doc_id, docs[-1].doc_id)
        else:
            res = "Upload at least two documents to compare them."
    elif action == "progress":
        prog = STUDY_MANAGER.get_progress_summary()
        res = (
            f"Study Progress: {prog['documents_count']} document(s) uploaded, "
            f"{prog['topics_completed']} study activities completed, "
            f"MCQ Accuracy: {prog['mcq_correct']}/{prog['mcq_attempts']} ({prog['mcq_accuracy_pct']}%)."
        )
    else:
        res = STUDY_MANAGER.ask_question(query or "Summarize the current unit.")

    if player and hasattr(player, "show_content"):
        try:
            player.show_content(f"STUDY MODE — {STUDY_MANAGER.current_unit}", res)
        except Exception:
            pass
    return res


TOOL = {
    "name": "study_assistant",
    "description": (
        "Personal AI Study Assistant and Document/Syllabus Analyzer. Supports uploading PDF, DOCX, PPTX, "
        "TXT, MD, and Images (PNG/JPG/WEBP), explaining syllabus units in simple English or Hinglish, "
        "generating short/long exam answers, revision notes, MCQs, comparing two documents, and tracking study progress."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "STRING",
                "description": (
                    "Action to perform: upload | explain | explain_hinglish | short_notes | "
                    "detailed_notes | short_exam_answers | long_exam_answers | mcqs | compare | progress | ask"
                ),
            },
            "file_path": {
                "type": "STRING",
                "description": "Optional path to a syllabus, notes, PDF, DOCX, PPTX, TXT, or Image file to upload.",
            },
            "unit": {
                "type": "STRING",
                "description": "Optional unit name (e.g., 'Unit 1', 'Unit 2').",
            },
            "query": {
                "type": "STRING",
                "description": "Question or topic instruction (e.g., 'Explain Unit 1 in simple Hinglish').",
            },
            "count": {
                "type": "INTEGER",
                "description": "Number of MCQs to generate when action='mcqs' (default 10 or 20).",
            },
        },
        "required": [],
    },
    "handler": study_assistant,
}
