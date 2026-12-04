import pytest
from unittest.mock import MagicMock
from fastapi.testclient import TestClient
from main import app
from app.database.session import get_db
from app.models.user import User
from app.models.project import Project
from app.models.repository_file import RepositoryFile
from app.models.conversation import Conversation
from app.models.message import Message
from app.ai.provider_interface import LLMProvider, LLMResponse
from app.chat.chat_service import ChatService


class MockLLMProvider(LLMProvider):
    def generate_response(self, prompt: str, **kwargs) -> LLMResponse:
        return LLMResponse(
            content=(
                "In [Source 1], the `authenticate` function processes the user credentials.\n\n"
                "Sources Cited:\n"
                "- [Source 1] src/auth.py (Lines 1-5)"
            ),
            prompt_tokens=120,
            completion_tokens=60,
            model="mock-gemini-2.0-flash",
            finish_reason="STOP",
        )


@pytest.fixture
def chat_test_env(db, tmp_path):
    # 1. Create two test users for isolation testing
    user_a = User(
        id=8801,
        email="user_a_chat@codementor.ai",
        hashed_password="hashed_pw_test",
        full_name="User A",
    )
    user_b = User(
        id=8802,
        email="user_b_chat@codementor.ai",
        hashed_password="hashed_pw_test",
        full_name="User B",
    )
    db.add(user_a)
    db.add(user_b)
    db.commit()

    # 2. Create sample source file inside project vault
    proj_dir = tmp_path / "proj_vault"
    proj_dir.mkdir()
    src_dir = proj_dir / "src"
    src_dir.mkdir()
    auth_file = src_dir / "auth.py"
    auth_file.write_text(
        "def authenticate(user, password):\n"
        "    '''Validates credentials'''\n"
        "    return user == 'admin' and password == 'secret'\n",
        encoding="utf-8",
    )

    # 3. Create Project for user_a
    project = Project(
        id="proj-chat-test-1",
        user_id=user_a.id,
        name="Chat Auth Service",
        source_type="ZIP",
        local_path=str(proj_dir),
        status="READY",
        is_indexed=True,
        total_files=1,
        total_lines=3,
    )
    db.add(project)
    db.commit()

    # 4. Add RepositoryFile record
    repo_file = RepositoryFile(
        id=9901,
        project_id=project.id,
        file_path="src/auth.py",
        file_name="auth.py",
        file_extension=".py",
        language="python",
        file_size_bytes=len(auth_file.read_bytes()),
        line_count=3,
        sha256_hash="test-hash",
    )
    db.add(repo_file)
    db.commit()

    return {
        "user_a": user_a,
        "user_b": user_b,
        "project": project,
        "repo_file": repo_file,
    }


def test_chat_service_create_list_and_send_message(db, chat_test_env):
    user_a = chat_test_env["user_a"]
    project = chat_test_env["project"]

    mock_llm = MockLLMProvider()
    service = ChatService(db=db)
    service.rag.llm = mock_llm

    # 1. Create conversation
    conv = service.create_conversation(
        project_id=project.id,
        user_id=user_a.id,
        title="Auth Architecture Discussion",
    )
    assert conv.id is not None
    assert conv.title == "Auth Architecture Discussion"

    # 2. List conversations
    convs = service.list_conversations(project_id=project.id, user_id=user_a.id)
    assert len(convs) == 1
    assert convs[0][0].id == conv.id

    # 3. Send message
    assistant_msg = service.send_user_message(
        conversation_id=conv.id,
        user_id=user_a.id,
        content="How does authenticate() work in src/auth.py?",
    )

    assert assistant_msg.sender_type == "ASSISTANT"
    assert "In [Source 1]" in assistant_msg.content
    assert assistant_msg.prompt_tokens == 120
    assert assistant_msg.completion_tokens == 60
    assert len(assistant_msg.cited_files) >= 1
    assert assistant_msg.cited_files[0]["file_path"] == "src/auth.py"

    # 4. Check message history
    messages = service.get_messages(conversation_id=conv.id, user_id=user_a.id)
    assert len(messages) == 2  # 1 User + 1 Assistant
    assert messages[0].sender_type == "USER"
    assert messages[1].sender_type == "ASSISTANT"


def test_chat_isolation_user_b_cannot_access_user_a(db, chat_test_env):
    user_a = chat_test_env["user_a"]
    user_b = chat_test_env["user_b"]
    project = chat_test_env["project"]

    service = ChatService(db=db)
    conv = service.create_conversation(
        project_id=project.id,
        user_id=user_a.id,
        title="Confidential Conversation",
    )

    # User B attempts to access User A's conversation
    with pytest.raises(Exception):
        service.get_conversation(conversation_id=conv.id, user_id=user_b.id)

    with pytest.raises(Exception):
        service.get_messages(conversation_id=conv.id, user_id=user_b.id)

    with pytest.raises(Exception):
        service.send_user_message(
            conversation_id=conv.id,
            user_id=user_b.id,
            content="Attempted snooping",
        )
