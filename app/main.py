"""FastAPI application for formatting Word/PDF exam files."""

from __future__ import annotations

from pathlib import Path
from urllib.parse import quote

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles

from app.formatter import format_file
from app.ocr import IMAGE_SUFFIXES
from app.settings import FormatSettings

app = FastAPI(title="FormatWords", version="1.1.0")

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"
ALLOWED_EXTENSIONS = {".docx", ".pdf"} | IMAGE_SUFFIXES


def build_content_disposition(filename: str) -> str:
    ascii_fallback = "".join(ch if ord(ch) < 128 else "_" for ch in filename) or "formatted.docx"
    encoded = quote(filename)
    return f'attachment; filename="{ascii_fallback}"; filename*=UTF-8\'\'{encoded}'


@app.get("/", response_class=HTMLResponse)
async def index() -> HTMLResponse:
    index_path = STATIC_DIR / "index.html"
    return HTMLResponse(index_path.read_text(encoding="utf-8"))


@app.get("/favicon.ico", include_in_schema=False)
async def favicon() -> RedirectResponse:
    return RedirectResponse(url="/static/icon.svg", status_code=301)


@app.post("/api/format")
async def format_upload(
    file: UploadFile = File(...),
    font_name: str = Form("Tahoma"),
    font_size: float = Form(11.0),
    line_spacing: float = Form(1.0),
    margin_cm: float = Form(1.27),
    tab_a: float = Form(0.5),
    tab_b: float = Form(2.0),
    tab_c: float = Form(3.5),
    tab_d: float = Form(5.0),
) -> Response:
    if not file.filename:
        raise HTTPException(status_code=400, detail="Vui lòng chọn file để upload.")

    source_path = Path(file.filename)
    if source_path.suffix.lower() not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="Chỉ hỗ trợ file .docx, .pdf hoặc ảnh (.jpg, .png, .webp…).",
        )

    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="File rỗng.")

    settings = FormatSettings.from_form(
        font_name=font_name,
        font_size=font_size,
        line_spacing=line_spacing,
        margin_cm=margin_cm,
        tab_a=tab_a,
        tab_b=tab_b,
        tab_c=tab_c,
        tab_d=tab_d,
    )

    try:
        output = format_file(source_path, data, settings)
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
