from pydantic import BaseModel
from typing import List, Optional, Literal


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str


class UploadResponse(BaseModel):
    session_id: str
    message: str
    filename: str


class SetJDRequest(BaseModel):
    session_id: str
    job_description: str


class ChatRequest(BaseModel):
    session_id: str
    message: str


class LatexResponse(BaseModel):
    session_id: str
    latex_content: str
    filename: str
