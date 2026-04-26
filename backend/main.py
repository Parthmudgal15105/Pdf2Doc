import uuid
import tempfile
from pathlib import Path

from fastapi import BackgroundTasks, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from converter import convert_pdf_to_docx

app = FastAPI(title="NoteConvert API", version="1.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=[
        "X-Page-Count",
        "X-Pages-With-Text",
        "X-Scanned-Warning",
        "X-Headings-Found",
        "X-Bullets-Converted",
        "X-Chars-Fixed",
    ],
)

MAX_FILE_SIZE = 50 * 1024 * 1024  # 50 MB
TEMP_DIR = Path(tempfile.gettempdir()) / "noteconvert"


def _delete(*paths: str) -> None:
    for p in paths:
        try:
            Path(p).unlink(missing_ok=True)
        except Exception:
            pass


@app.get("/health")
def health():
    return {"status": "ok", "service": "NoteConvert API", "version": "1.1.0"}


@app.post("/convert")
async def convert(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    preserve_page_breaks: bool = Form(False),
):
    # ── Validate ─────────────────────────────────────────────────────────────
    filename = file.filename or ""
    if not filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only .pdf files are accepted.")

    contents = await file.read()

    if len(contents) > MAX_FILE_SIZE:
        mb = len(contents) / 1_048_576
        raise HTTPException(
            status_code=400,
            detail=f"File too large ({mb:.1f} MB). Maximum is 50 MB.",
        )

    if not contents.startswith(b"%PDF"):
        raise HTTPException(status_code=400, detail="File does not appear to be a valid PDF.")

    # ── Write to temp files ───────────────────────────────────────────────────
    TEMP_DIR.mkdir(parents=True, exist_ok=True)
    uid = uuid.uuid4().hex
    pdf_path = TEMP_DIR / f"{uid}.pdf"
    docx_path = TEMP_DIR / f"{uid}.docx"

    try:
        pdf_path.write_bytes(contents)
        result = convert_pdf_to_docx(
            str(pdf_path),
            str(docx_path),
            preserve_page_breaks=preserve_page_breaks,
        )
    except ValueError as exc:
        _delete(str(pdf_path), str(docx_path))
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        _delete(str(pdf_path), str(docx_path))
        raise HTTPException(status_code=500, detail=f"Conversion failed: {exc}")

    background_tasks.add_task(_delete, str(pdf_path), str(docx_path))

    output_name = Path(filename).stem + ".docx"
    response = FileResponse(
        path=str(docx_path),
        filename=output_name,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )
    response.headers["X-Page-Count"]        = str(result["page_count"])
    response.headers["X-Pages-With-Text"]   = str(result["pages_with_text"])
    response.headers["X-Scanned-Warning"]   = str(result["scanned_warning"]).lower()
    response.headers["X-Headings-Found"]    = str(result["headings_found"])
    response.headers["X-Bullets-Converted"] = str(result["bullets_converted"])
    response.headers["X-Chars-Fixed"]       = str(result["chars_fixed"])
    return response
