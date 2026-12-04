import uuid
from sqlalchemy import Column, String, Text, Integer, DateTime, Enum, JSON, ForeignKey, func
from sqlalchemy.orm import relationship
from app.database.session import Base


class Message(Base):
    __tablename__ = "messages"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    conversation_id = Column(String(36), ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False, index=True)
    sender_type = Column(Enum("USER", "ASSISTANT", "SYSTEM", name="sender_type_enum"), nullable=False)
    content = Column(Text, nullable=False)
    prompt_tokens = Column(Integer, default=0, nullable=True)
    completion_tokens = Column(Integer, default=0, nullable=True)
    retrieved_context = Column(JSON, nullable=True)
    cited_files = Column(JSON, nullable=True)
    created_at = Column(DateTime, server_default=func.now(), nullable=False, index=True)

    # Relationships
    conversation = relationship("Conversation", back_populates="messages")

    def __repr__(self) -> str:
        return f"<Message(id='{self.id}', sender='{self.sender_type}')>"
