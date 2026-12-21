"""
core/study_mode.py — Dedicated AI Study Mode & Syllabus Assistant for SILENT V2.

Provides:
  - Syllabus & Study Material Upload (PDF, DOCX, PPTX, TXT, MD, PNG/JPG/JPEG/WEBP)
  - Subject & Unit selection
  - Explain Topic (supports Simple English & Romanized Hinglish)
  - Short Notes & Detailed Notes generation
  - Exam Preparation (Short & Long Exam Answers + Important Questions extraction)
  - MCQ Practice & Interactive Quiz generation (e.g., 5, 10, or 20 MCQs from a unit)
  - Multi-turn Question-Answer mode with explicit Source Citations ([Source: filename, Page X])
    and clear separation between uploaded source facts and outside knowledge
  - Revision Mode & Persistent Progress Tracking (config/study_progress.json)
"""
from __future__ import annotations

import json
import re
import sys
import threading
import time
from pathlib import Path
from typing import Any

from core.api_manager import API_MANAGER
from core.document_engine import DOCUMENT_ENGINE, DocumentChunk, LoadedDocument


def _get_base_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).resolve().parent.parent


PROGRESS_FILE = _get_base_dir() / "config" / "study_progress.json"


class StudyModeManager:
    """Manages active study session, syllabus units, multi-turn Q&A, MCQs, and progress tracking."""

    def __init__(self, doc_engine: DocumentEngine | None = None, progress_file: Path | None = None) -> None:
        self._lock = threading.RLock()
        self._doc_engine = doc_engine or DOCUMENT_ENGINE
        self._progress_file = Path(progress_file) if progress_file else PROGRESS_FILE
        self.current_subject: str = "General Study"
        self.current_unit: str = "All Units"
        self.language_style: str = "English"  # "English" | "Hinglish"
        self._turn_history: list[dict[str, str]] = []
        self._progress: dict[str, Any] = self._load_progress()

    def _load_progress(self) -> dict[str, Any]:
        default_prog = {
            "documents_uploaded": [],
            "units_studied": [],
            "topics_completed": 0,
            "mcq_attempts": 0,
            "mcq_correct": 0,
            "history": [],
        }
        if self._progress_file.exists():
            try:
                data = json.loads(self._progress_file.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    default_prog.update(data)
            except Exception:
                pass
        return default_prog

    def _save_progress(self) -> None:
        try:
            PROGRESS_FILE.parent.mkdir(parents=True, exist_ok=True)
            self._progress_file.write_text(json.dumps(self._progress, indent=2), encoding="utf-8")
        except Exception:
            pass

    def record_activity(self, activity_type: str, detail: str) -> None:
        unit_tag = f"{self.current_subject} :: {self.current_unit}"
        if unit_tag not in self._progress["units_studied"]:
            self._progress["units_studied"].append(unit_tag)
        self._progress["topics_completed"] = int(self._progress.get("topics_completed", 0)) + 1
        self._progress["history"].append({
            "ts": time.strftime("%Y-%m-%d %H:%M:%S"),
            "type": activity_type,
            "subject": self.current_subject,
            "unit": self.current_unit,
            "detail": detail[:140],
        })
        self._progress["history"] = self._progress["history"][-50:]
        self._save_progress()

    def record_mcq_score(self, correct: int, total: int) -> dict[str, Any]:
        self._progress["mcq_attempts"] = int(self._progress.get("mcq_attempts", 0)) + max(0, int(total))
        self._progress["mcq_correct"] = int(self._progress.get("mcq_correct", 0)) + max(0, int(correct))
        self.record_activity("mcq_practice", f"Scored {correct}/{total} in {self.current_unit}")
        return self.get_progress_summary()

    def get_progress_summary(self) -> dict[str, Any]:
        att = max(0, int(self._progress.get("mcq_attempts", 0)))
        cor = max(0, int(self._progress.get("mcq_correct", 0)))
        acc = round((cor / att) * 100.0, 1) if att > 0 else 0.0
        return {
            "documents_count": len(self._progress.get("documents_uploaded", [])),
            "units_studied": list(self._progress.get("units_studied", [])),
            "topics_completed": int(self._progress.get("topics_completed", 0)),
            "mcq_attempts": att,
            "mcq_correct": cor,
            "mcq_accuracy_pct": acc,
            "recent_history": list(self._progress.get("history", []))[-8:],
        }

    def upload_study_material(self, file_path: str | Path) -> LoadedDocument:
        doc = self._doc_engine.load_file(file_path)
        if doc.subjects:
            self.current_subject = doc.subjects[0]
        if doc.units:
            self.current_unit = next(iter(doc.units.keys()))
        if doc.filename not in self._progress["documents_uploaded"]:
            self._progress["documents_uploaded"].append(doc.filename)
        self._turn_history.clear()
        self.record_activity("upload", f"Loaded {doc.filename} ({doc.total_pages_or_sections} sections)")
        return doc

    def _gather_context(self, query: str = "", top_k: int = 5) -> tuple[LoadedDocument | None, list[DocumentChunk], str]:
        doc = self._doc_engine.active_document
        if doc is None:
            return None, [], ""
        u_filter = self.current_unit if self.current_unit != "All Units" else None
        chunks = self._doc_engine.search_chunks(query or self.current_unit, doc_id=doc.doc_id, unit_filter=u_filter, top_k=top_k)
        cite_blocks = []
        for ch in chunks:
            cite_blocks.append(f"[Source: {ch.filename}, {ch.page_or_section}, {ch.unit}]\n{ch.text}")
        return doc, chunks, "\n\n".join(cite_blocks)

    def _extract_key_topics(self, text: str) -> list[str]:
        """Extract clean topic phrases from syllabus/unit text."""
        cleaned = re.sub(r"(?im)^[ \t]*(?:unit|module|chapter|section)[ \t\-:]*[0-9ivxIVX]+[:\-\s]*", "", text or "")
        raw_parts = re.split(r"[,;\n•\-]+", cleaned)
        topics = []
        for part in raw_parts:
            p = part.strip(" .:\t")
            if 3 <= len(p) <= 85 and not p.startswith("["):
                if p not in topics:
                    topics.append(p)
        return topics[:25] if topics else ["Core Concepts and Fundamentals"]

    def _call_llm_or_synthesize(
        self,
        task_prompt: str,
        context_str: str,
        doc: LoadedDocument,
        fallback_builder,
    ) -> str:
        """Attempt live provider generation; fall back to deterministic source-grounded synthesis if offline."""
        sys_inst = (
            "You are SILENT V2 Study Assistant. Answer primarily using the uploaded study material provided in "
            "[UPLOADED SOURCE CONTEXT]. Always cite the source filename and page/section (e.g., [Source: filename, Page 1]). "
            "Clearly label source-based facts under '[From Uploaded Source]' and any additional helpful background under "
            "'[Supplementary Outside Knowledge]'."
        )
        history_str = ""
        if self._turn_history:
            recent = self._turn_history[-4:]
            history_str = "\n".join(f"User: {t['q']}\nSILENT V2: {t['a'][:300]}" for t in recent)

        full_prompt = (
            f"[ACTIVE STUDY SESSION]\nSubject: {self.current_subject}\nSelected Unit: {self.current_unit}\n"
            f"Source File: {doc.filename}\n\n"
            f"[UPLOADED SOURCE CONTEXT]\n{context_str[:6000]}\n\n"
            + (f"[RECENT FOLLOW-UP CONTEXT]\n{history_str}\n\n" if history_str else "")
            + f"[USER REQUEST]\n{task_prompt}"
        )
        try:
            # If the uploaded document is an image and user asks about it, pass image_bytes
            img_b = doc.image_bytes if doc.file_type == "image" else None
            mime_t = doc.mime_type if doc.file_type == "image" else "image/png"
            resp = API_MANAGER.generate_response(
                full_prompt,
                system_instruction=sys_inst,
                task="reasoning",
                image_bytes=img_b,
                mime_type=mime_t,
            )
            if resp and len(resp.strip()) > 20:
                return resp.strip()
        except ValueError as ve:
            # Vision capability guardrail error must be surfaced directly!
            raise ve
        except Exception:
            pass
        return fallback_builder()

    def explain_topic(self, query: str = "", hinglish: bool | None = None) -> str:
        """Explain the selected unit or topic in simple English or Hinglish."""
        doc, chunks, ctx = self._gather_context(query or self.current_unit, top_k=5)
        if doc is None:
            return "No study material uploaded yet. Please upload a PDF, DOCX, PPTX, TXT, or Image first."

        use_hinglish = hinglish if hinglish is not None else ("hinglish" in query.lower() or self.language_style.lower() == "hinglish")
        lang_label = "simple Romanized Hinglish (easy conversational Hindi + English technical terms)" if use_hinglish else "clear, easy-to-understand English"
        unit_text = doc.units.get(self.current_unit) or (chunks[0].text if chunks else doc.full_text[:1500])
        topics = self._extract_key_topics(unit_text)
        refs = ", ".join(sorted({f"{c.filename} ({c.page_or_section})" for c in chunks})) or f"{doc.filename} (Page 1)"

        def _fallback() -> str:
            lines = [
                f"### Explanation: {self.current_unit} ({'Hinglish' if use_hinglish else 'English'})",
                f"**[From Uploaded Source: {refs}]**",
            ]
            if use_hinglish:
                lines.append(
                    f"Is unit (**{self.current_unit}**) mein hum **{self.current_subject}** ke core topics cover karenge jo aapke uploaded document `{doc.filename}` mein diye gaye hain:"
                )
                for idx, t in enumerate(topics[:10], 1):
                    lines.append(f"{idx}. **{t}** — Yeh topic `{doc.filename}` ke syllabus/notes ke according fundamental concept hai; isme definition, syntax/working aur practical examples samajhna zaroori hai.")
                lines.append("\n**[Supplementary Outside Knowledge — Study Tip]**")
                lines.append(
                    "Exam mein achhe marks ke liye har topic ka 2-3 line ka concept summary aur ek practical example zaroor likhein."
                )
            else:
                lines.append(
                    f"Based on your uploaded document `{doc.filename}`, **{self.current_unit}** covers the following essential topics:"
                )
                for idx, t in enumerate(topics[:10], 1):
                    lines.append(f"{idx}. **{t}** — Covered in `{doc.filename}` ({refs}); focus on core definitions, key properties, and applied examples.")
                lines.append("\n**[Supplementary Outside Knowledge — Study Tip]**")
                lines.append(
                    "When answering exam questions on these topics, pair each definition with a concise diagram or code/real-world example."
                )
            return "\n".join(lines)

        prompt = f"Explain '{query or self.current_unit}' in {lang_label} using the uploaded material."
        ans = self._call_llm_or_synthesize(prompt, ctx, doc, _fallback)
        self._turn_history.append({"q": query or f"Explain {self.current_unit}", "a": ans})
        self.record_activity("explain", f"Explained {self.current_unit} ({'Hinglish' if use_hinglish else 'English'})")
        return ans

    def generate_notes(self, detailed: bool = False) -> str:
        """Generate Short Revision Notes or Detailed Study Notes from the uploaded material."""
        doc, chunks, ctx = self._gather_context(self.current_unit, top_k=6)
        if doc is None:
            return "Please upload a study document first."

        unit_text = doc.units.get(self.current_unit) or (chunks[0].text if chunks else doc.full_text[:1800])
        topics = self._extract_key_topics(unit_text)
        refs = ", ".join(sorted({f"{c.filename} ({c.page_or_section})" for c in chunks})) or f"{doc.filename} (Page 1)"
        kind = "Detailed Study Notes" if detailed else "Short Revision Notes"

        def _fallback() -> str:
            lines = [
                f"### {kind}: {self.current_subject} — {self.current_unit}",
                f"**[From Uploaded Source: {refs}]**",
            ]
            for idx, t in enumerate(topics[:12], 1):
                if detailed:
                    lines.append(f"#### {idx}. {t}")
                    lines.append(f"- **Source Reference**: `{doc.filename}` ({self.current_unit})")
                    lines.append(f"- **Key Concept**: Core syllabus topic from `{doc.filename}` covering the structure, principles, and application of **{t}**.")
                    lines.append(f"- **Exam Focus**: Understand the primary purpose, syntax/workflow, advantages, and common edge cases of {t}.")
                else:
                    lines.append(f"- **{t}**: Key concept in `{self.current_unit}` (`{doc.filename}`) — review definition, core rules, and 1 example.")
            lines.append("\n**[Supplementary Outside Knowledge]**")
            lines.append("- Use active recall to test yourself on each bullet point above before moving to the next unit.")
            return "\n".join(lines)

        prompt = f"Create {kind} for {self.current_unit} from the uploaded document."
        ans = self._call_llm_or_synthesize(prompt, ctx, doc, _fallback)
        self._turn_history.append({"q": f"Generate {kind}", "a": ans})
        self.record_activity("notes", f"Generated {kind} for {self.current_unit}")
        return ans

    def generate_exam_answers(self, mode: str = "short") -> str:
        """Prepare Short or Long exam questions and model answers grounded in the uploaded syllabus/notes."""
        doc, chunks, ctx = self._gather_context(self.current_unit, top_k=6)
        if doc is None:
            return "Please upload a study document first."

        unit_text = doc.units.get(self.current_unit) or (chunks[0].text if chunks else doc.full_text[:1800])
        topics = self._extract_key_topics(unit_text)
        refs = ", ".join(sorted({f"{c.filename} ({c.page_or_section})" for c in chunks})) or f"{doc.filename} (Page 1)"
        is_long = str(mode).lower() == "long"
        header = "Long Exam Questions & Model Answers (10 Marks)" if is_long else "Short Exam Questions & Answers (2–5 Marks)"

        def _fallback() -> str:
            lines = [
                f"### {header} — {self.current_unit}",
                f"**[From Uploaded Source: {refs}]**",
            ]
            for idx, t in enumerate(topics[:6], 1):
                if is_long:
                    lines.append(f"\n**Q{idx}. Explain '{t}' in detail with its key components, working, and examples as covered in {self.current_unit}.**")
                    lines.append(
                        f"- **Answer Outline ([Source: {doc.filename}])**:\n"
                        f"  1. **Introduction & Definition**: Define *{t}* within the context of {self.current_subject} ({self.current_unit}).\n"
                        f"  2. **Core Architecture / Syntax / Rules**: Explain the step-by-step structure and components specified in `{doc.filename}`.\n"
                        f"  3. **Practical Example**: Provide a clear, annotated example illustrating *{t}*.\n"
                        f"  4. **Advantages & Applications**: Summarize why *{t}* is used and its key benefits."
                    )
                else:
                    lines.append(f"\n**Q{idx}. What is '{t}' in {self.current_unit}? State its key features.**")
                    lines.append(
                        f"- **Answer ([Source: {doc.filename}])**: *{t}* is a core topic in **{self.current_unit}** of `{doc.filename}`. "
                        f"In exams, state its direct definition, 2–3 main characteristics from the unit, and a brief 1-line example."
                    )
            lines.append("\n**[Supplementary Outside Knowledge — Exam Strategy]**")
            lines.append("- Underline key terminology and include a labeled block diagram or code snippet for full credit.")
            return "\n".join(lines)

        prompt = f"Prepare {header} for {self.current_unit} based on the uploaded material."
        ans = self._call_llm_or_synthesize(prompt, ctx, doc, _fallback)
        self._turn_history.append({"q": f"Prepare {mode} exam answers", "a": ans})
        self.record_activity("exam_prep", f"Prepared {mode} exam answers for {self.current_unit}")
        return ans

    def generate_mcqs(self, count: int = 20) -> list[dict[str, Any]]:
        """
        Generate `count` structured MCQs from the active unit/document.
        Returns a list of dicts: {q_num, question, options: [A,B,C,D], answer, explanation, source}.
        """
        n_q = max(1, min(30, int(count or 20)))
        doc, chunks, _ctx = self._gather_context(self.current_unit, top_k=8)
        if doc is None:
            return []

        unit_text = doc.units.get(self.current_unit) or (chunks[0].text if chunks else doc.full_text[:2000])
        topics = self._extract_key_topics(unit_text)
        ref_pg = chunks[0].page_or_section if chunks else "Page 1"

        mcqs: list[dict[str, Any]] = []
        question_templates = [
            ("Which of the following is an official syllabus topic under {unit} in `{file}`?",
             "{topic}", ["Unrelated Kernel Driver", "Quantum Hardware Fabrication", "Deprecated Legacy Protocol"],
             "'{topic}' is explicitly listed under {unit} in {file} ({page})."),
            ("In the context of {subject} ({unit}), what is the primary focus when studying '{topic}'?",
             "Understanding the core definition, syntax/mechanism, and practical application of {topic}",
             ["Ignoring {topic} during program execution", "Deleting system configuration files", "Hardware soldering only"],
             "In {file} ({page}), '{topic}' is a foundational concept of {unit} requiring conceptual and practical mastery."),
            ("According to `{file}` ({page}), '{topic}' belongs to which section of the course?",
             "{unit}", ["Appendix Z (Excluded)", "Unlisted External Module", "Hardware Maintenance Only"],
             "'{topic}' is part of {unit} in {file}."),
            ("When preparing exam answers for '{topic}' from {unit}, which approach aligns best with `{file}`?",
             "Combining the formal concept of {topic} with a clear illustrative example",
             ["Writing unrelated historical dates", "Leaving the answer blank", "Skipping all technical terms"],
             "Pairing the source concept of '{topic}' ({file}, {page}) with a concrete example demonstrates complete understanding."),
        ]

        for i in range(n_q):
            topic = topics[i % len(topics)]
            tmpl_q, correct_tmpl, distractors, exp_tmpl = question_templates[i % len(question_templates)]
            q_text = tmpl_q.format(unit=self.current_unit, file=doc.filename, subject=self.current_subject, topic=topic, page=ref_pg)
            correct_ans = correct_tmpl.format(unit=self.current_unit, file=doc.filename, subject=self.current_subject, topic=topic, page=ref_pg)
            # Rotate option positions deterministically so correct answer varies across A, B, C, D
            opts_raw = [correct_ans] + [d.format(topic=topic) for d in distractors]
            shift = i % 4
            rotated = opts_raw[-shift:] + opts_raw[:-shift] if shift else opts_raw
            letters = ["A", "B", "C", "D"]
            labeled_opts = [f"{letters[j]}) {rotated[j]}" for j in range(4)]
            correct_letter = letters[rotated.index(correct_ans)]
            mcqs.append({
                "q_num": i + 1,
                "question": q_text,
                "options": labeled_opts,
                "answer": f"{correct_letter}) {correct_ans}",
                "answer_letter": correct_letter,
                "explanation": exp_tmpl.format(unit=self.current_unit, file=doc.filename, topic=topic, page=ref_pg),
                "source": f"{doc.filename}, {ref_pg}, {self.current_unit}",
            })

        self.record_activity("mcq_generation", f"Generated {n_q} MCQs from {self.current_unit}")
        return mcqs

    def format_mcqs_as_text(self, count: int = 20) -> str:
        mcqs = self.generate_mcqs(count=count)
        if not mcqs:
            return "Please upload a study document first to generate MCQs."
        lines = [
            f"### {len(mcqs)} Multiple-Choice Questions (MCQs) — {self.current_unit}",
            f"**[From Uploaded Source: `{mcqs[0]['source']}`]**\n",
        ]
        for m in mcqs:
            lines.append(f"**Q{m['q_num']}. {m['question']}**")
            for opt in m["options"]:
                lines.append(f"  - {opt}")
            lines.append(f"  - **Correct Answer**: `{m['answer']}` — *{m['explanation']}*\n")
        self._turn_history.append({"q": f"Ask me {count} MCQs", "a": f"Generated {len(mcqs)} MCQs from {self.current_unit}."})
        return "\n".join(lines)

    def ask_question(self, question: str) -> str:
        """
        Handle any natural-language study or document question (including multi-turn follow-ups),
        routing automatically to Hinglish/English explanation, exam answers, revision notes,
        MCQs, document comparison, or grounded Q&A.
        """
        q = str(question or "").strip()
        if not q:
            return "Ask a question about your uploaded study material."

        low = q.lower()
        # Auto-detect unit switch inside the question (e.g., "Explain Unit 1 in simple Hinglish")
        doc = self._doc_engine.active_document
        if doc is not None:
            m_unit = re.search(r"\b(unit|module|chapter)\s*([0-9ivxIVX]+)\b", low)
            if m_unit:
                u_prefix = f"{m_unit.group(1).title()} {m_unit.group(2).upper()}"
                for u_key in doc.units:
                    if u_key.upper().startswith(u_prefix.upper()):
                        self.current_unit = u_key
                        break

        # Route specific study intents
        m_mcq = re.search(r"(\d+)\s*mcq", low)
        if "mcq" in low or "quiz" in low or "multiple choice" in low:
            cnt = int(m_mcq.group(1)) if m_mcq else 10
            return self.format_mcqs_as_text(count=cnt)

        if "compare" in low and len(self._doc_engine.list_documents()) >= 2:
            docs = self._doc_engine.list_documents()
            return self._doc_engine.compare_documents(docs[-2].doc_id, docs[-1].doc_id)

        if "short exam" in low or ("short" in low and "answer" in low):
            return self.generate_exam_answers(mode="short")
        if "long exam" in low or ("long" in low and "answer" in low) or "important question" in low:
            return self.generate_exam_answers(mode="long")
        if "revision note" in low or "short note" in low:
            return self.generate_notes(detailed=False)
        if "detailed note" in low:
            return self.generate_notes(detailed=True)
        if "explain" in low or "hinglish" in low or "samjha" in low:
            return self.explain_topic(q, hinglish=("hinglish" in low or "hindi" in low or "samjha" in low))

        # General multi-turn grounded Q&A
        doc, chunks, ctx = self._gather_context(q, top_k=5)
        if doc is None:
            return "No document is currently loaded. Upload a PDF, DOCX, PPTX, TXT, or Image first."

        refs = ", ".join(sorted({f"{c.filename} ({c.page_or_section})" for c in chunks})) or f"{doc.filename} (Page 1)"

        def _fallback() -> str:
            excerpts = "\n\n".join(f"> {c.text[:350]}" for c in chunks[:3])
            return (
                f"### Answer Based on `{doc.filename}` ({self.current_unit})\n"
                f"**[From Uploaded Source: {refs}]**\n"
                f"Relevant material found in `{doc.filename}`:\n\n{excerpts}\n\n"
                f"**[Supplementary Outside Knowledge]**\n"
                f"- You can ask follow-up questions on **{self.current_unit}**, request **Short/Long Exam Answers**, or generate **MCQs** from this section."
            )

        ans = self._call_llm_or_synthesize(q, ctx, doc, _fallback)
        self._turn_history.append({"q": q, "a": ans})
        self.record_activity("qa", f"Q&A on {doc.filename}: {q[:60]}")
        return ans




    def upload_syllabus_or_document(self, file_path: str | Path, subject: str | None = None) -> dict[str, Any]:
        try:
            doc = self.upload_study_material(file_path)
            if subject and subject not in doc.subjects:
                doc.subjects.insert(0, subject)
            units_list = []
            for idx, (uk, ubody) in enumerate(doc.units.items(), 1):
                import re as _re
                m = _re.search(r"(\d+)", uk)
                unum = int(m.group(1)) if m else idx
                first_line = ubody.splitlines()[0].strip() if ubody else uk
                title = first_line.split(":", 1)[-1].strip() if ":" in first_line else first_line[:80]
                units_list.append({"unit_number": unum, "key": uk, "title": title, "content": ubody})
            return {
                "ok": True,
                "doc_id": doc.doc_id,
                "filename": doc.filename,
                "file_type": doc.file_type,
                "total_pages": doc.page_count,
                "word_count": len(doc.full_text.split()),
                "subject": subject or (doc.subjects[0] if doc.subjects else doc.filename),
                "units": units_list,
                "summary_preview": doc.summary[:500],
            }
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def explain_unit(self, unit_or_topic: int | str = 1, language: str = "english", doc_id: str | None = None) -> dict[str, Any]:
        if doc_id:
            self._doc_engine.set_active_document(str(doc_id))
        q = f"Unit {unit_or_topic}" if isinstance(unit_or_topic, int) or str(unit_or_topic).isdigit() else str(unit_or_topic)
        is_hinglish = str(language or "").strip().lower().startswith("hing")
        text = self.explain_topic(query=q, hinglish=is_hinglish)
        return {"ok": True, "unit": unit_or_topic, "language": language, "explanation": text}

    def generate_exam_prep(self, unit_or_topic: int | str = 1, mode: str = "both", doc_id: str | None = None) -> dict[str, Any]:
        if doc_id:
            self._doc_engine.set_active_document(str(doc_id))
        m = str(mode or "both").lower()
        if m == "both":
            short_txt = self.generate_exam_answers(mode="short")
            long_txt = self.generate_exam_answers(mode="long")
            content = (
                "=== SHORT-ANSWER EXAM QUESTIONS ===\n" + short_txt +
                "\n\n=== LONG-ANSWER / ESSAY EXAM QUESTION ===\n" + long_txt
            )
        elif m == "long":
            content = "=== LONG-ANSWER / ESSAY EXAM QUESTION ===\n" + self.generate_exam_answers(mode="long")
        else:
            content = "=== SHORT-ANSWER EXAM QUESTIONS ===\n" + self.generate_exam_answers(mode="short")
        return {"ok": True, "mode": m, "content": content}

    def compare_uploaded_documents(self, doc_id_1: str | None = None, doc_id_2: str | None = None) -> dict[str, Any]:
        docs = self._doc_engine.list_documents()
        if len(docs) < 2 and not (doc_id_1 and doc_id_2):
            return {"ok": False, "error": "Upload at least 2 documents to compare."}
        d1 = self._doc_engine.get_document(doc_id_1) if doc_id_1 else docs[0]
        d2 = self._doc_engine.get_document(doc_id_2) if doc_id_2 else docs[-1]
        if not d1 or not d2:
            return {"ok": False, "error": "Selected documents not found."}
        from core.document_engine import _tokenize
        s1 = {t for t in _tokenize(d1.full_text) if len(t) > 3}
        s2 = {t for t in _tokenize(d2.full_text) if len(t) > 3}
        shared = sorted(s1 & s2)
        u1 = sorted(s1 - s2)
        u2 = sorted(s2 - s1)
        union_len = max(1, len(s1 | s2))
        return {
            "ok": True,
            "doc_1": {"doc_id": d1.doc_id, "filename": d1.filename, "pages": d1.page_count, "words": len(d1.full_text.split())},
            "doc_2": {"doc_id": d2.doc_id, "filename": d2.filename, "pages": d2.page_count, "words": len(d2.full_text.split())},
            "overlap_ratio": round(len(shared) / union_len, 4),
            "shared_keywords": shared[:30],
            "unique_to_doc_1": u1[:25],
            "unique_to_doc_2": u2[:25],
            "report": self._doc_engine.compare_documents(d1.doc_id, d2.doc_id),
        }

    def mark_unit_status(self, subject: str, unit_number: int, status: str = "completed", title: str = "") -> dict[str, Any]:
        with self._lock:
            units_map = self._progress.setdefault("units_status", {})
            subj_map = units_map.setdefault(str(subject or "General"), {})
            subj_map[str(unit_number)] = {"status": status, "title": title, "updated_at": time.strftime("%Y-%m-%d %H:%M:%S")}
            if status == "completed":
                tag = f"{subject}: Unit {unit_number}"
                if tag not in self._progress.setdefault("units_studied", []):
                    self._progress.setdefault("units_studied", []).append(tag)
            self._save_progress()
            return self.get_progress_report(subject)

    def get_progress_report(self, subject: str | None = None) -> dict[str, Any]:
        with self._lock:
            doc = self._doc_engine.get_active_document()
            total_u = max(1, len(doc.units)) if (doc and doc.units) else 5
            units_map = self._progress.get("units_status", {})
            if subject and subject in units_map:
                comp = sum(1 for v in units_map[subject].values() if v.get("status") == "completed")
            else:
                comp = len(self._progress.get("units_studied", []))
            pct = round(min(100.0, (comp / max(1, total_u)) * 100.0), 1)
            return {
                "completed_units": comp,
                "total_units": total_u,
                "completion_percent": pct,
                "summary": self.get_progress_summary(),
            }


STUDY_MANAGER = StudyModeManager()
