"""FastAPI application for formatting Word/PDF exam files."""

from __future__ import annotations

from pathlib import Path
from urllib.parse import quote

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import HTMLResponse, Response
from fastapi.staticfiles import StaticFiles

from app.formatter import format_file

app = FastAPI(title="FormatWords", version="1.0.0")

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"
ALLOWED_EXTENSIONS = {".docx", ".pdf"}


def build_content_disposition(filename: str) -> str:
    ascii_fallback = "".join(ch if ord(ch) < 128 else "_" for ch in filename) or "formatted.docx"
    encoded = quote(filename)
    return f'attachment; filename="{ascii_fallback}"; filename*=UTF-8\'\'{encoded}'


@app.get("/", response_class=HTMLResponse)
async def index() -> HTMLResponse:
    index_path = STATIC_DIR / "index.html"
    return HTMLResponse(index_path.read_text(encoding="utf-8"))


@app.post("/api/format")
async def format_upload(file: UploadFile = File(...)) -> Response:
    if not file.filename:
        raise HTTPException(status_code=400, detail="Vui lòng chọn file để upload.")

    source_path = Path(file.filename)
    if source_path.suffix.lower() not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="Chỉ hỗ trợ file .docx hoặc .pdf.",
        )

    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="File rỗng.")

    try:
        output = format_file(source_path, data)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Không thể xử lý file: {exc}",
        ) from exc

    output_name = f"{source_path.stem}_formatted.docx"
    headers = {"Content-Disposition": build_content_disposition(output_name)}
    return Response(
        content=output,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers=headers,
    )


if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
