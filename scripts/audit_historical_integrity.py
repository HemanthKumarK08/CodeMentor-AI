"""
CodeMentor AI — Deep Historical Data Integrity & Checksum Audit
Phase 9.2 Verification Closure - Item 5
"""
import os
import sys
import gzip
import tarfile
import hashlib
import json
from sqlalchemy import text

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../backend")))
from app.database.session import engine
from app.core.config import settings
import chromadb

def sha256_file(filepath):
    h = hashlib.sha256()
    with open(filepath, "rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()

def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()

def audit():
    print("=" * 80)
    print("CODEMENTOR AI — HISTORICAL DATA INTEGRITY & AUDIT REPORT")
    print("=" * 80)

    # 1. MySQL Inventory
    print("\n[1] MySQL Schema & Records Audit:")
    with engine.connect() as conn:
        tables = [t[0] for t in conn.execute(text("SHOW TABLES")).fetchall()]
        print(f"Total Tables: {len(tables)}")
        
        alem_head = conn.execute(text("SELECT version_num FROM alembic_version")).scalar()
        print(f"Alembic Migration Head: {alem_head}")

        table_counts = {}
        for t in sorted(tables):
            cnt = conn.execute(text(f"SELECT COUNT(*) FROM `{t}`")).scalar()
            table_counts[t] = cnt
            print(f" - {t}: {cnt} rows")

        # Users PK & details
        user_rows = conn.execute(text("SELECT id, email, full_name, is_active, created_at FROM users ORDER BY id")).fetchall()
        print(f"\nUser PK Inventory ({len(user_rows)} users):")
        for u in user_rows:
            print(f"   User ID {u[0]}: {u[1]} ({u[2]}) | Active: {u[3]} | Created: {u[4]}")

        # Projects PK & details
        proj_rows = conn.execute(text("SELECT id, name, user_id, source_type, status, total_files, created_at FROM projects ORDER BY user_id, id")).fetchall()
        print(f"\nProject PK Inventory ({len(proj_rows)} projects):")
        for p in proj_rows:
            print(f"   Project {p[0]}: '{p[1]}' | User: {p[2]} | Type: {p[3]} | Status: {p[4]} | Files: {p[5]}")

        # FK Consistency check
        orphan_projects = conn.execute(text("SELECT id FROM projects WHERE user_id NOT IN (SELECT id FROM users)")).fetchall()
        orphan_files = conn.execute(text("SELECT id FROM repository_files WHERE project_id NOT IN (SELECT id FROM projects)")).fetchall()
        orphan_symbols = conn.execute(text("SELECT id FROM repository_symbols WHERE project_id NOT IN (SELECT id FROM projects)")).fetchall()
        orphan_chunks = conn.execute(text("SELECT id FROM code_chunks WHERE project_id NOT IN (SELECT id FROM projects)")).fetchall()
        print(f"\nForeign Key Consistency Check:")
        print(f" - Orphan Projects: {len(orphan_projects)}")
        print(f" - Orphan Files: {len(orphan_files)}")
        print(f" - Orphan Symbols: {len(orphan_symbols)}")
        print(f" - Orphan Chunks: {len(orphan_chunks)}")

    # 2. ChromaDB Vector Store Audit
    print("\n[2] ChromaDB Vector Collections Audit:")
    c = chromadb.PersistentClient(path=settings.CHROMA_PERSIST_DIR)
    colls = c.list_collections()
    print(f"Total Chroma Collections: {len(colls)}")
    coll_summary = []
    for col in sorted(colls, key=lambda x: x.name):
        cnt = col.count()
        coll_summary.append({"name": col.name, "count": cnt, "metadata": col.metadata})
        print(f" - Collection '{col.name}': {cnt} embeddings | Metadata: {col.metadata}")

    # 3. Repository Vault Disk Inventory & Hashes
    print("\n[3] Repository Vault Disk Inventory (storage/projects):")
    vault_base = settings.STORAGE_PROJECTS_DIR
    vault_files = []
    for root, dirs, files in os.walk(vault_base):
        for f in files:
            full_p = os.path.join(root, f)
            rel_p = os.path.relpath(full_p, vault_base)
            sz = os.path.getsize(full_p)
            h = sha256_file(full_p)
            vault_files.append((rel_p, sz, h))

    print(f"Total Physical Vault Files: {len(vault_files)}")
    for rel_p, sz, h in sorted(vault_files)[:20]:
        print(f" - {rel_p} ({sz} bytes) sha256:{h[:16]}...")
    if len(vault_files) > 20:
        print(f"   ... and {len(vault_files) - 20} more files.")

    # 4. Backup Archives Verification
    print("\n[4] Production Backup Archives Audit (storage/backups):")
    backup_base = os.path.abspath(os.path.join(os.path.dirname(__file__), "../storage/backups"))
    manifest_p = os.path.join(backup_base, "backup_20261117_132755/backup_manifest.json")
    if os.path.exists(manifest_p):
        with open(manifest_p, "r") as mf:
            manifest_data = json.load(mf)
        print(f"Loaded Phase 8.4 Backup Manifest ({manifest_data.get('timestamp')}):")
        for k, v in manifest_data.get("artifacts", {}).items():
            fpath = os.path.join(backup_base, "backup_20261117_132755", v["file"])
            if os.path.exists(fpath):
                disk_sz = os.path.getsize(fpath)
                disk_h = sha256_file(fpath)
                match_sz = disk_sz == v["size_bytes"]
                match_h = disk_h == v["sha256"]
                print(f" - {v['file']}:")
                print(f"     Manifest: size={v['size_bytes']}, sha256={v['sha256'][:16]}...")
                print(f"     On Disk : size={disk_sz}, sha256={disk_h[:16]}... | Verified: {match_sz and match_h}")

    # 5. Compare with Historical Backup Dump
    print("\n[5] Comparison with Historical Phase 8.4 MySQL Dump:")
    dump_path = os.path.join(backup_base, "backup_20261117_132755/mysql_dump_20261117_132755.sql.gz")
    if os.path.exists(dump_path):
        with gzip.open(dump_path, "rt", encoding="utf-8") as gz:
            dump_text = gz.read()
        
        # Check users from dump
        print("Checking users from historical dump against current MySQL:")
        users_in_dump = []
        for line in dump_text.splitlines():
            if line.startswith("INSERT INTO `users`"):
                # Parse values
                for u in user_rows:
                    if f"'{u[1]}'" in line:
                        users_in_dump.append(u[1])
        print(f" - Verified {len(users_in_dump)} / {len(user_rows)} users exist in historical backup dump.")

        # Check projects from dump
        print("Checking projects from historical dump against current MySQL:")
        projs_in_dump = []
        for line in dump_text.splitlines():
            if line.startswith("INSERT INTO `projects`"):
                for p in proj_rows:
                    if f"'{p[0]}'" in line:
                        projs_in_dump.append(p[0])
        print(f" - Verified {len(projs_in_dump)} / {len(proj_rows)} projects exist in historical backup dump.")

    print("\n" + "=" * 80)
    print("HISTORICAL AUDIT COMPLETE")
    print("=" * 80)

if __name__ == "__main__":
    audit()
