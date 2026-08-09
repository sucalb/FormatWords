"""FastAPI application for formatting Word/PDF/image exam files."""

from __future__ import annotations

import io
import json
import logging
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import quote

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles

from app.exam import build_variants, package_variants
from app.extract import extract_lines
from app.formatter import render
from app.ocr import IMAGE_SUFFIXES, ocr_status
from app.parser import Block, parse_blocks, summarize
from app.richtext import plain
from app.sample import build_sample_docx
from app.settings import ALLOWED_FONTS, PAGE_SIZES, FormatSettings

logger = logging.getLogger("formatwords")

app = FastAPI(title="FormatWords", version="2.0.0")

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"
ALLOWED_EXTENSIONS = {".docx", ".doc", ".pdf"} | IMAGE_SUFFIXES

MAX_UPLOAD_BYTES = 25 * 1024 * 1024
MAX_BATCH_FILES = 20

DOCX_MEDIA_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


def build_content_disposition(filename: str) -> str:
    ascii_fallback = "".join(ch if ord(ch) < 128 else "_" for ch in filename) or "formatted.docx"
    return 'attachment; filename="{}"; filename*=UTF-8\'\'{}'.format(ascii_fallback, quote(filename))


def _check_extension(filename: str) -> Path:
    path = Path(filename or "")
    if not path.name:
        raise HTTPException(status_code=400, detail="Vui lòng chọn file để upload.")
    if path.suffix.lower() not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="Chỉ hỗ trợ file .docx, .pdf hoặc ảnh (.jpg, .png, .webp…).",
        )
    return path


async def _read_upload(file: UploadFile) -> bytes:
    """Read with a hard cap so one oversized upload cannot exhaust memory."""
    chunks: List[bytes] = []
    total = 0
    while True:
        chunk = await file.read(1024 * 1024)
        if not chunk:
            break
        total += len(chunk)
        if total > MAX_UPLOAD_BYTES:
            raise HTTPException(
                status_code=413,
                detail="File quá lớn. Giới hạn {} MB.".format(MAX_UPLOAD_BYTES // (1024 * 1024)),
            )
        chunks.append(chunk)

    data = b"".join(chunks)
    if not data:
        raise HTTPException(status_code=400, detail="File rỗng.")
    return data


def _parse_settings(raw: Optional[str]) -> FormatSettings:
    if not raw:
        return FormatSettings()
    try:
        payload = json.loads(raw)
    except (TypeError, ValueError):
        raise HTTPException(status_code=400, detail="Thông số định dạng không hợp lệ.")
    if not isinstance(payload, dict):
        raise HTTPException(status_code=400, detail="Thông số định dạng không hợp lệ.")
    return FormatSettings.from_payload(payload)


def _parse_blocks_payload(raw: Optional[str]) -> List[Block]:
    if not raw:
        raise HTTPException(status_code=400, detail="Không có nội dung để xuất file.")
    try:
        payload = json.loads(raw)
    except (TypeError, ValueError):
        raise HTTPException(status_code=400, detail="Nội dung gửi lên không hợp lệ.")
    if not isinstance(payload, list) or not payload:
        raise HTTPException(status_code=400, detail="Không có nội dung để xuất file.")
    return [Block.from_dict(item) for item in payload if isinstance(item, dict)]


def _fail(exc: Exception) -> HTTPException:
    """ValueError carries a message meant for the user; anything else is a bug."""
    if isinstance(exc, ValueError):
        return HTTPException(status_code=400, detail=str(exc))
    logger.exception("Xử lý file thất bại")
    return HTTPException(
        status_code=500,
        detail="Không thể xử lý file này. Hãy thử lại hoặc kiểm tra lại file nguồn.",
    )


def _docx_response(content: bytes, filename: str) -> Response:
    return Response(
        content=content,
        media_type=DOCX_MEDIA_TYPE,
        headers={"Content-Disposition": build_content_disposition(filename)},
    )


@app.get("/", response_class=HTMLResponse)
async def index() -> HTMLResponse:
    return HTMLResponse((STATIC_DIR / "index.html").read_text(encoding="utf-8"))


@app.get("/favicon.ico", include_in_schema=False)
async def favicon() -> RedirectResponse:
    return RedirectResponse(url="/static/icon.svg", status_code=301)


@app.get("/api/capabilities")
async def capabilities() -> JSONResponse:
    return JSONResponse(
        {
            "ocr": ocr_status(),
            "fonts": list(ALLOWED_FONTS),
            "page_sizes": list(PAGE_SIZES),
            "max_upload_mb": MAX_UPLOAD_BYTES // (1024 * 1024),
            "max_batch_files": MAX_BATCH_FILES,
            "defaults": FormatSettings().to_dict(),
        }
    )


@app.get("/api/sample")
async def sample() -> Response:
    return _docx_response(build_sample_docx(), "de-thi-mau.docx")


@app.post("/api/parse")
async def parse_upload(file: UploadFile = File(...)) -> JSONResponse:
    path = _check_extension(file.filename or "")
    data = await _read_upload(file)

    try:
        lines, used_ocr = extract_lines(path, data)
        blocks = parse_blocks(lines)
    except HTTPException:
        raise
    except Exception as exc:
        raise _fail(exc) from exc

    return JSONResponse(
        {
            "filename": path.name,
            "stem": path.stem,
            "used_ocr": used_ocr,
            "raw": [plain(line) for line in lines],
            "blocks": [block.to_dict() for block in blocks],
            "summary": summarize(blocks),
        }
    )


@app.post("/api/format")
async def format_upload(
    file: UploadFile = File(...),
    settings: Optional[str] = Form(None),
) -> Response:
    """One-shot: upload a file, get the formatted .docx back."""
    path = _check_extension(file.filename or "")
    data = await _read_upload(file)
    config = _parse_settings(settings)

    try:
        lines, _ = extract_lines(path, data)
        blocks = parse_blocks(lines)
        output = render(blocks, config)
    except HTTPException:
        raise
    except Exception as exc:
        raise _fail(exc) from exc

    return _docx_response(output, "{}_formatted.docx".format(path.stem))


@app.post("/api/export")
async def export_blocks(
    blocks: str = Form(...),
    settings: Optional[str] = Form(None),
    filename: str = Form("de-thi"),
) -> Response:
    """Export the questions the user reviewed and edited in the browser."""
    parsed = _parse_blocks_payload(blocks)
    config = _parse_settings(settings)
    try:
        output = render(parsed, config)
    except Exception as exc:
        raise _fail(exc) from exc

    stem = Path(filename or "de-thi").stem or "de-thi"
    return _docx_response(output, "{}_formatted.docx".format(stem))


@app.post("/api/variants")
async def export_variants(
    blocks: str = Form(...),
    settings: Optional[str] = Form(None),
    filename: str = Form("de-thi"),
    count: int = Form(4),
    first_code: int = Form(101),
    shuffle_questions: bool = Form(True),
    shuffle_answers: bool = Form(True),
    seed: Optional[int] = Form(None),
) -> Response:
    parsed = _parse_blocks_payload(blocks)
    config = _parse_settings(settings)
    stem = Path(filename or "de-thi").stem or "de-thi"

    try:
        variants = build_variants(
            parsed,
            config,
            count=count,
            first_code=first_code,
            shuffle_questions=shuffle_questions,
            shuffle_answers=shuffle_answers,
            seed=seed,
        )
        archive = package_variants(variants, config, base_name=stem)
    except Exception as exc:
        raise _fail(exc) from exc

    return Response(
        content=archive,
        media_type="application/zip",
        headers={"Content-Disposition": build_content_disposition("{}_bo-ma-de.zip".format(stem))},
    )


@app.post("/api/batch")
async def format_batch(
    files: List[UploadFile] = File(...),
    settings: Optional[str] = Form(None),
) -> Response:
    """Format many files at once and return them as a zip."""
    if not files:
        raise HTTPException(status_code=400, detail="Chưa chọn file nào.")
    if len(files) > MAX_BATCH_FILES:
        raise HTTPException(
            status_code=400,
            detail="Tối đa {} file mỗi lần.".format(MAX_BATCH_FILES),
        )

    config = _parse_settings(settings)
    buffer = io.BytesIO()
    report: List[Dict[str, Any]] = []

    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        used_names = set()
        for upload in files:
            name = upload.filename or "file"
            try:
                path = _check_extension(name)
                data = await _read_upload(upload)
                lines, _ = extract_lines(path, data)
                blocks = parse_blocks(lines)
                output = render(blocks, config)
            except HTTPException as exc:
                report.append({"file": name, "ok": False, "error": exc.detail})
                continue
            except Exception as exc:  # noqa: BLE001 - reported per file, never fatal
                logger.exception("Batch: lỗi khi xử lý %s", name)
                report.append({"file": name, "ok": False, "error": str(exc)})
                continue

            out_name = "{}_formatted.docx".format(path.stem)
            suffix = 2
            while out_name in used_names:
                out_name = "{}_formatted_{}.docx".format(path.stem, suffix)
                suffix += 1
            used_names.add(out_name)

            archive.writestr(out_name, output)
            stats = summarize(blocks)
            report.append({"file": name, "ok": True, "questions": stats["questions"]})

        archive.writestr(
            "_bao-cao.json",
            json.dumps(report, ensure_ascii=False, indent=2),
        )

    if not any(item["ok"] for item in report):
        detail = report[0]["error"] if report else "Không xử lý được file nào."
        raise HTTPException(status_code=400, detail=detail)

    return Response(
        content=buffer.getvalue(),
        media_type="application/zip",
        headers={"Content-Disposition": build_content_disposition("formatwords_batch.zip")},
    )


if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
