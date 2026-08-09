"""A messy demo exam so new users can try the tool without their own file."""

from __future__ import annotations

import io

from docx import Document

SAMPLE_LINES = [
    ("SỞ GD&ĐT — ĐỀ KHẢO SÁT CHẤT LƯỢNG", "b"),
    ("Môn: Tiếng Anh — Thời gian làm bài: 60 phút", ""),
    ("Mark the letter A, B, C or D to indicate the correct answer.", "i"),
    ("Question 1. She has been working here ______ 2010.", ""),
    ("A. since   B. for", ""),
    ("C. from   D. in", ""),
    ("Question 2. Choose the word whose underlined part is pronounced differently.", ""),
    ("A. grasp", ""),
    ("B. gift", ""),
    ("C. grips", ""),
    ("D. grabs", ""),
    ("Read the following passage and answer questions 3 to 4.", "i"),
    (
        "Artificial intelligence is quietly changing the world. Many companies now use "
        "these tools every day, and that creates both opportunity and risk for workers.",
        "",
    ),
    ("Câu 3. What is the passage mainly about?", ""),
    ("A. AI and work   B. Sports   C. Cooking   D. Travel", ""),
    ("Câu 4. The word “risk” is closest in meaning to", ""),
    ("A. danger   B. chance   C. profit   D. safety", ""),
    ("5. Đâu là thủ đô của Việt Nam?", ""),
    ("A. Hà Nội   B. Huế   C. Đà Nẵng   D. Cần Thơ", ""),
    ("--------- HẾT ---------", ""),
]


def build_sample_docx() -> bytes:
    doc = Document()
    for text, style in SAMPLE_LINES:
        paragraph = doc.add_paragraph()
        run = paragraph.add_run(text)
        run.bold = "b" in style
        run.italic = "i" in style
    buffer = io.BytesIO()
    doc.save(buffer)
    return buffer.getvalue()
