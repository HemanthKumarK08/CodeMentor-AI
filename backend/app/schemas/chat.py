from datetime import datetime
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field, ConfigDict


class SourceCitationSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    citation_id: int
    file_path: str
    start_line: int
    end_line: int
    symbol_name: Optional[str] = None
    symbol_type: Optional[str] = None
    language: str = "plaintext"
    code_preview: str = ""


class MessageCreate(BaseModel):
    content: str = Field(..., min_length=2, max_length=2000, description="User question or prompt")


class MessageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    conversation_id: str
    sender_type: str
    content: str
    prompt_tokens: Optional[int] = 0
    completion_tokens: Optional[int] = 0
    citations: List[SourceCitationSchema] = []
    model: Optional[str] = "gemini-engine"
    created_at: datetime


class ConversationCreate(BaseModel):
    title: Optional[str] = Field("New Conversation", max_length=255)


class ConversationUpdate(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)


class ConversationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    project_id: str
    user_id: int
    title: str
    created_at: datetime
    updated_at: datetime
    message_count: int = 0
