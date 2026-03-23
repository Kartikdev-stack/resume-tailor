"""
main.py — FastAPI server for the Resume Tailor application.
"""
import logging
import os
import shutil
import tempfile
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from dotenv import load_dotenv

from agent import create_session, get_session, stream_agent_response, start_session_message
from models import ChatRequest, LatexResponse, SetJDRequest, UploadResponse
from latex_tools import read_latex

load_dotenv()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Resume Tailor API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In prod, restrict to your frontend origin
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Temp directory for uploaded resumes
UPLOAD_DIR = Path(tempfile.gettempdir()) / "resume_tailor_uploads"
UPLOAD_DIR.mkdir(exist_ok=True)


def _get_api_key() -> str:
    key = os.getenv("ANTHROPIC_API_KEY")
    if not key:
        raise HTTPException(status_code=500, detail="ANTHROPIC_API_KEY not configured on server.")
    return key


# ─── Routes ───────────────────────────────────────────────────────────────────

@app.get("/api/health")
async def health():
    return {"status": "ok", "service": "resume-tailor"}


@app.post("/api/upload-resume", response_model=UploadResponse)
async def upload_resume(file: UploadFile = File(...)):
    """Upload a .tex resume file and create a session."""
    filename = file.filename or "resume.tex"
    if not filename.lower().endswith(".tex"):
        logger.warning(f"Rejected upload of file with invalid extension: {filename}")
        raise HTTPException(status_code=400, detail="Only .tex files are accepted.")

    # Save to temp
    dest = UPLOAD_DIR / f"{filename}"
    with open(dest, "wb") as f:
        shutil.copyfileobj(file.file, f)

    session = create_session(resume_path=str(dest), filename=filename)
    logger.info(f"Created session {session.session_id} for {filename}")

    return UploadResponse(
        session_id=session.session_id,
        message=f"Resume '{filename}' uploaded successfully. Now paste the job description to begin.",
        filename=filename,
    )


@app.post("/api/set-jd")
async def set_job_description(req: SetJDRequest):
    """Store the job description for a session."""
    session = get_session(req.session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found.")

    session.set_job_description(req.job_description)
    opening = start_session_message(session)
    logger.info(f"JD set for session {req.session_id}")
    return {"status": "ok", "opening_message": opening}


@app.post("/api/chat")
async def chat(req: ChatRequest):
    """
    Send a user message and get an SSE-streamed agent response.
    Returns Server-Sent Events.
    """
    session = get_session(req.session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found.")
    if not session.jd_set:
        raise HTTPException(status_code=400, detail="Job description not set yet.")

    api_key = _get_api_key()

    return StreamingResponse(
        stream_agent_response(session, req.message, api_key),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@app.get("/api/latex/{session_id}", response_model=LatexResponse)
async def get_latex(session_id: str):
    """Get the current LaTeX content of the resume for a session."""
    session = get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found.")

    try:
        content = read_latex(session.resume_path)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Resume file not found.")

    return LatexResponse(
        session_id=session_id,
        latex_content=content,
        filename=session.filename,
    )
