"""
main.py
-------
Entry point for the SmartMatch AI FastAPI backend.

Endpoints:
  GET  /health       – quick liveness check
  POST /api/analyze  – accept a PDF resume and a job description, extract
                       the resume text, run NLP matching, and return
                       structured JSON with similarity scores and skill lists.

Design decisions (beginner-friendly notes):
  * We never save the uploaded file to disk — we read it into memory
    as bytes and pass those bytes directly to PyMuPDF. This is simpler
    and safer.
  * File size is limited to 5 MB. We read one extra byte beyond the
    limit so we can tell whether the caller sent too large a file
    without loading the whole thing first.
  * The PDF magic-byte check (%PDF-) is a quick sanity guard against
    someone accidentally uploading a .docx or image and getting a
    confusing PyMuPDF error message.
  * Matching is intentionally kept honest: text_similarity and
    skill_coverage are labelled clearly and we include notes that
    explain their limitations.
"""

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from app.services.matcher import match_resume_to_job
from app.services.pdf_parser import extract_pdf_text

app = FastAPI(
    title="SmartMatch AI API",
    description="Backend for the AI Resume–Job Matcher project.",
    version="0.2.0",
)

# ---------------------------------------------------------------------------
# CORS — allow the Vite dev server (port 5173) and any localhost origin.
# Adjust origins for production before deploying.
# ---------------------------------------------------------------------------
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",   # in case port changes
        "http://127.0.0.1:3000",
    ],
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

MAX_FILE_SIZE = 5 * 1024 * 1024  # 5 MB in bytes


# ---------------------------------------------------------------------------
# Health check
# ---------------------------------------------------------------------------

@app.get("/health", tags=["Health"])
def health_check():
    """Return a simple status object so callers can verify the server is up."""
    return {"status": "ok", "project": "SmartMatch AI"}


# ---------------------------------------------------------------------------
# Resume analysis
# ---------------------------------------------------------------------------

@app.post("/api/analyze", tags=["Analyze"])
async def analyze_resume(
    resume: UploadFile = File(..., description="PDF resume (max 5 MB)"),
    job_description: str = Form(..., description="The target job description text"),
):
    """
    Accept a PDF resume and a job description, extract the resume text,
    run TF-IDF + cosine-similarity matching, and return structured JSON.

    Response fields:
      filename            – original upload filename
      extracted_text      – full text extracted from the PDF
      character_count     – length of extracted_text in characters
      text_similarity     – 0-to-1 float; vocabulary overlap score
      skill_coverage      – 0-to-1 float; proportion of JD skills found in
                            resume (null when JD has no recognised skills)
      matched_skills      – skills present in both resume and JD
      missing_skills      – skills listed in JD but not detected in resume
      resume_only_skills  – skills detected in resume but not in JD
      notes               – plain-English caveats about the scores
    """

    # --- 1. Validate job description ---
    if not job_description.strip():
        raise HTTPException(
            status_code=400,
            detail="job_description cannot be empty.",
        )

    # --- 2. Validate file type by extension ---
    if not resume.filename or not resume.filename.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=400,
            detail="Please upload a PDF file (.pdf extension required).",
        )

    # --- 3. Read file bytes (one byte over the limit to detect oversized files) ---
    pdf_bytes = await resume.read(MAX_FILE_SIZE + 1)

    if len(pdf_bytes) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail="Resume file must be 5 MB or smaller.",
        )

    # --- 4. Validate PDF magic bytes (%PDF- at the start of every real PDF) ---
    if not pdf_bytes.startswith(b"%PDF-"):
        raise HTTPException(
            status_code=400,
            detail="The uploaded file does not appear to be a valid PDF.",
        )

    # --- 5. Extract text ---
    try:
        extracted_text = extract_pdf_text(pdf_bytes)
    except ValueError as exc:
        # extract_pdf_text raises ValueError when the PDF has no text layer
        raise HTTPException(status_code=422, detail=str(exc))
    except Exception:
        raise HTTPException(
            status_code=400,
            detail=(
                "Could not read this PDF. "
                "The file may be corrupted — please try another file."
            ),
        )

    # --- 6. Run NLP matching ---
    match = match_resume_to_job(extracted_text, job_description)

    # --- 7. Return structured response ---
    return {
        "filename":           resume.filename,
        "extracted_text":     extracted_text,
        "character_count":    len(extracted_text),
        "text_similarity":    match["text_similarity"],
        "skill_coverage":     match["skill_coverage"],
        "matched_skills":     match["matched_skills"],
        "missing_skills":     match["missing_skills"],
        "resume_only_skills": match["resume_only_skills"],
        "notes":              match["notes"],
    }
