import logging
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session
from app.core.rate_limit import limiter

from app.database.session import get_db
from app.api.deps import get_current_user
from app.models.user import User
from app.schemas.chat import (
    ConversationCreate,
    ConversationUpdate,
    ConversationResponse,
    MessageCreate,
    MessageResponse,
    SourceCitationSchema,
)
from app.chat.chat_service import ChatService, ChatNotFoundError
from app.ai.gemini_client import (
    GeminiAuthError,
    GeminiRateLimitError,
    GeminiTimeoutError,
    GeminiException,
)

logger = logging.getLogger("codementor.api.chat")
router = APIRouter()


def _map_message_to_response(msg) -> MessageResponse:
    """Helper to convert Message DB model to MessageResponse with parsed citations and model telemetry."""
    citations = []
    if msg.cited_files and isinstance(msg.cited_files, list):
        for c in msg.cited_files:
            try:
                citations.append(SourceCitationSchema(**c))
            except Exception:
                pass

    model_used = None
    if isinstance(msg.retrieved_context, dict):
        model_used = msg.retrieved_context.get("model_used")

    return MessageResponse(
        id=msg.id,
        conversation_id=msg.conversation_id,
        sender_type=msg.sender_type,
        content=msg.content,
        prompt_tokens=msg.prompt_tokens or 0,
        completion_tokens=msg.completion_tokens or 0,
        citations=citations,
        created_at=msg.created_at,
        model=model_used or "gemini-engine",
    )


@router.post(
    "/projects/{project_id}/conversations",
    response_model=ConversationResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new conversation for a project",
)
def create_project_conversation(
    project_id: str,
    payload: Optional[ConversationCreate] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    service = ChatService(db=db)
    title = payload.title if payload and payload.title else "New Conversation"
    try:
        conv = service.create_conversation(project_id=project_id, user_id=current_user.id, title=title)
        return ConversationResponse(
            id=conv.id,
            project_id=conv.project_id,
            user_id=conv.user_id,
            title=conv.title,
            created_at=conv.created_at,
            updated_at=conv.updated_at,
            message_count=0,
        )
    except ChatNotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.get(
    "/projects/{project_id}/conversations",
    response_model=List[ConversationResponse],
    summary="List all conversations for an authorized project",
)
def list_project_conversations(
    project_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    service = ChatService(db=db)
    try:
        items = service.list_conversations(project_id=project_id, user_id=current_user.id)
        results = []
        for conv, count in items:
            results.append(
                ConversationResponse(
                    id=conv.id,
                    project_id=conv.project_id,
                    user_id=conv.user_id,
                    title=conv.title,
                    created_at=conv.created_at,
                    updated_at=conv.updated_at,
                    message_count=count or 0,
                )
            )
        return results
    except ChatNotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.get(
    "/conversations/{conversation_id}",
    response_model=ConversationResponse,
    summary="Get conversation details by ID",
)
def get_conversation_details(
    conversation_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    service = ChatService(db=db)
    try:
        conv = service.get_conversation(conversation_id=conversation_id, user_id=current_user.id)
        # Count messages
        messages = service.get_messages(conversation_id=conv.id, user_id=current_user.id)
        return ConversationResponse(
            id=conv.id,
            project_id=conv.project_id,
            user_id=conv.user_id,
            title=conv.title,
            created_at=conv.created_at,
            updated_at=conv.updated_at,
            message_count=len(messages),
        )
    except ChatNotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.patch(
    "/conversations/{conversation_id}",
    response_model=ConversationResponse,
    summary="Rename a conversation",
)
def rename_conversation(
    conversation_id: str,
    payload: ConversationUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    service = ChatService(db=db)
    try:
        conv = service.rename_conversation(
            conversation_id=conversation_id,
            user_id=current_user.id,
            new_title=payload.title,
        )
        messages = service.get_messages(conversation_id=conv.id, user_id=current_user.id)
        return ConversationResponse(
            id=conv.id,
            project_id=conv.project_id,
            user_id=conv.user_id,
            title=conv.title,
            created_at=conv.created_at,
            updated_at=conv.updated_at,
            message_count=len(messages),
        )
    except ChatNotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.delete(
    "/conversations/{conversation_id}",
    status_code=status.HTTP_200_OK,
    summary="Delete a conversation and its messages",
)
def delete_conversation(
    conversation_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    service = ChatService(db=db)
    try:
        service.delete_conversation(conversation_id=conversation_id, user_id=current_user.id)
        return {"status": "success", "message": "Conversation deleted successfully."}
    except ChatNotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.get(
    "/conversations/{conversation_id}/messages",
    response_model=List[MessageResponse],
    summary="Retrieve chronological message history for a conversation",
)
def get_conversation_messages(
    conversation_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    service = ChatService(db=db)
    try:
        messages = service.get_messages(conversation_id=conversation_id, user_id=current_user.id)
        return [_map_message_to_response(m) for m in messages]
    except ChatNotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.post(
    "/conversations/{conversation_id}/messages",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    summary="Submit a question to the codebase and receive a grounded answer with citations",
)
@limiter.limit("30/minute")
def send_message(
    conversation_id: str,
    payload: MessageCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    service = ChatService(db=db)
    try:
        assistant_msg = service.send_user_message(
            conversation_id=conversation_id,
            user_id=current_user.id,
            content=payload.content,
        )
        return _map_message_to_response(assistant_msg)
    except ChatNotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except GeminiAuthError as e:
        logger.error(f"Gemini Auth failure: {e}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Gemini API is not configured or authentication failed. Please check GEMINI_API_KEY in settings.",
        )
    except GeminiRateLimitError as e:
        logger.warning(f"Gemini rate limit: {e}")
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Gemini API rate limit or quota exceeded. Please wait a moment and try again.",
        )
    except GeminiTimeoutError as e:
        logger.error(f"Gemini timeout: {e}")
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail="Gemini request timed out. Please try again with a more targeted question.",
        )
    except GeminiException as e:
        logger.error(f"Gemini error: {e}")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"AI inference error: {str(e)}",
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception as e:
        logger.error(f"Unexpected chat endpoint error: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An internal error occurred while processing the request.",
        )
