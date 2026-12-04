import uuid
import logging
from typing import List, Optional, Dict, Any, Tuple
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.models.project import Project
from app.models.conversation import Conversation
from app.models.message import Message
from app.rag.rag_service import RAGService
from app.rag.rag_models import SourceCitation

logger = logging.getLogger("codementor.chat.service")


class ChatServiceError(Exception):
    """Base exception for chat service operations."""
    pass


class ChatNotFoundError(ChatServiceError):
    """Raised when conversation or project is not found or unauthorized."""
    pass


class ChatService:
    """Manages persistent conversations, message history, and RAG execution."""

    def __init__(self, db: Session, rag_service: Optional[RAGService] = None):
        self.db = db
        self.rag = rag_service or RAGService(db=db)

    def create_conversation(
        self,
        project_id: str,
        user_id: int,
        title: Optional[str] = "New Conversation",
    ) -> Conversation:
        """Creates a new conversation under an authorized project."""
        project = self.db.query(Project).filter(
            Project.id == project_id,
            Project.user_id == user_id,
        ).first()

        if not project:
            raise ChatNotFoundError("Project not found or access denied.")

        conv = Conversation(
            id=str(uuid.uuid4()),
            project_id=project.id,
            user_id=user_id,
            title=(title or "New Conversation").strip()[:255],
        )
        self.db.add(conv)
        self.db.commit()
        self.db.refresh(conv)
        logger.info(f"Created conversation '{conv.id}' for project '{project.id}'.")
        return conv

    def list_conversations(self, project_id: str, user_id: int) -> List[Tuple[Conversation, int]]:
        """Lists conversations for a project with message counts, sorted by latest activity."""
        project = self.db.query(Project).filter(
            Project.id == project_id,
            Project.user_id == user_id,
        ).first()

        if not project:
            raise ChatNotFoundError("Project not found or access denied.")

        # Subquery or group by to calculate message counts
        conversations = (
            self.db.query(
                Conversation,
                func.count(Message.id).label("message_count"),
            )
            .outerjoin(Message, Conversation.id == Message.conversation_id)
            .filter(
                Conversation.project_id == project_id,
                Conversation.user_id == user_id,
            )
            .group_by(Conversation.id)
            .order_by(Conversation.updated_at.desc())
            .all()
        )

        return conversations

    def get_conversation(self, conversation_id: str, user_id: int) -> Conversation:
        """Retrieves a single conversation, verifying user ownership."""
        conv = self.db.query(Conversation).filter(
            Conversation.id == conversation_id,
            Conversation.user_id == user_id,
        ).first()

        if not conv:
            raise ChatNotFoundError("Conversation not found or access denied.")

        return conv

    def rename_conversation(self, conversation_id: str, user_id: int, new_title: str) -> Conversation:
        """Renames an existing conversation."""
        conv = self.get_conversation(conversation_id, user_id)
        conv.title = new_title.strip()[:255]
        self.db.commit()
        self.db.refresh(conv)
        return conv

    def delete_conversation(self, conversation_id: str, user_id: int) -> bool:
        """Permanently deletes a conversation and all its messages."""
        conv = self.get_conversation(conversation_id, user_id)
        self.db.delete(conv)
        self.db.commit()
        logger.info(f"Deleted conversation '{conversation_id}'.")
        return True

    def get_messages(self, conversation_id: str, user_id: int) -> List[Message]:
        """Retrieves chronological message history for an authorized conversation."""
        conv = self.get_conversation(conversation_id, user_id)
        messages = (
            self.db.query(Message)
            .filter(Message.conversation_id == conv.id)
            .order_by(Message.created_at.asc())
            .all()
        )
        return messages

    def send_user_message(
        self,
        conversation_id: str,
        user_id: int,
        content: str,
    ) -> Message:
        """
        Saves user question, loads multi-turn context, triggers RAG inference,
        saves assistant response with validated citations, and updates conversation metadata.
        """
        conv = self.get_conversation(conversation_id, user_id)
        project = self.db.query(Project).filter(Project.id == conv.project_id).first()
        if not project:
            raise ChatNotFoundError("Associated project not found.")

        # 1. Save USER message
        user_msg = Message(
            id=str(uuid.uuid4()),
            conversation_id=conv.id,
            sender_type="USER",
            content=content.strip(),
        )
        self.db.add(user_msg)
        self.db.commit()

        # Update conversation title if it is still the default "New Conversation"
        if conv.title == "New Conversation":
            # Generate short title from first 6 words of user message
            words = content.strip().split()
            auto_title = " ".join(words[:6])
            if len(words) > 6:
                auto_title += "..."
            conv.title = auto_title[:255]
            self.db.commit()

        # 2. Retrieve recent message history for conversational context (last 6 messages)
        past_msgs = (
            self.db.query(Message)
            .filter(Message.conversation_id == conv.id)
            .order_by(Message.created_at.desc())
            .limit(6)
            .all()
        )
        past_msgs.reverse()

        conversation_history = [
            {"role": "user" if m.sender_type == "USER" else "assistant", "content": m.content}
            for m in past_msgs
        ]

        # 3. Execute RAG Pipeline
        rag_response = self.rag.ask(
            project=project,
            question=content.strip(),
            conversation_history=conversation_history,
        )

        # 4. Serialize citations and retrieved context into JSON
        cited_json = [c.model_dump() for c in rag_response.citations]
        sources_json = {
            "model_used": rag_response.model,
            "sources": [
                {
                    "context_id": s.context_id,
                    "file_path": s.file_path,
                    "start_line": s.start_line,
                    "end_line": s.end_line,
                    "similarity_score": s.similarity_score,
                    "retrieval_method": s.retrieval_method,
                }
                for s in rag_response.sources_used
            ],
        }

        # 5. Save ASSISTANT message
        assistant_msg = Message(
            id=str(uuid.uuid4()),
            conversation_id=conv.id,
            sender_type="ASSISTANT",
            content=rag_response.answer,
            prompt_tokens=rag_response.prompt_tokens,
            completion_tokens=rag_response.completion_tokens,
            retrieved_context=sources_json,
            cited_files=cited_json,
        )
        self.db.add(assistant_msg)
        self.db.commit()
        self.db.refresh(assistant_msg)

        logger.info(
            f"Assistant response saved for conv '{conv.id}': message '{assistant_msg.id}' with {len(cited_json)} citations."
        )

        return assistant_msg
