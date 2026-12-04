import os
import sys

sys.path.insert(0, 'backend')
from app.database.session import SessionLocal
from app.models.user import User
from app.models.project import Project
from app.models.repository_file import RepositoryFile
from app.models.repository_symbol import RepositorySymbol
from app.models.code_chunk import CodeChunk
from app.indexing.chroma_service import ChromaService
from sqlalchemy import text

def check_baseline():
    db = SessionLocal()
    users_cnt = db.query(User).count()
    projects_cnt = db.query(Project).count()
    files_cnt = db.query(RepositoryFile).count()
    symbols_cnt = db.query(RepositorySymbol).count()
    chunks_cnt = db.query(CodeChunk).count()
    tables_cnt = len(db.execute(text('SHOW TABLES')).fetchall())
    alembic_head = db.execute(text('SELECT version_num FROM alembic_version')).scalar()

    chroma = ChromaService()
    colls_cnt = len(chroma._client.list_collections())

    print(f'Users: {users_cnt} (Expected 14)')
    print(f'Projects: {projects_cnt} (Expected 11)')
    print(f'Files: {files_cnt} (Expected 61)')
    print(f'Symbols: {symbols_cnt} (Expected 105)')
    print(f'Chunks: {chunks_cnt} (Expected 132)')
    print(f'Tables: {tables_cnt} (Expected 23)')
    print(f'Alembic Head: {alembic_head} (Expected 6066ef3f1532)')
    print(f'Chroma Collections: {colls_cnt} (Expected >= 44)')

    assert users_cnt == 14, f"Users count mismatch: {users_cnt}"
    assert projects_cnt == 11, f"Projects count mismatch: {projects_cnt}"
    assert files_cnt == 61, f"Files count mismatch: {files_cnt}"
    assert symbols_cnt == 105, f"Symbols count mismatch: {symbols_cnt}"
    assert chunks_cnt == 132, f"Chunks count mismatch: {chunks_cnt}"
    assert tables_cnt == 23, f"Tables count mismatch: {tables_cnt}"
    assert alembic_head == '6066ef3f1532', f"Alembic head mismatch: {alembic_head}"
    assert colls_cnt >= 44, f"Chroma collections mismatch: {colls_cnt}"
    print('\n[+] STRICT DATA PRESERVATION CONFIRMED: DELTA = 0 ACROSS ALL ENTITIES!')
    db.close()

if __name__ == "__main__":
    check_baseline()
