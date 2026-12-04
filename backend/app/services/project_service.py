import os
import shutil
import uuid
from typing import List, Optional, Dict, Any, BinaryIO, Tuple
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.logging import logger
from app.models.project import Project
from app.models.repository_file import RepositoryFile
from app.security.limits import (
    MAX_ZIP_UPLOAD_BYTES,
    IngestionError,
    ProjectAccessDeniedError,
    FileNotFoundInProjectError,
)
from app.security.path_guard import safe_join, validate_relative_path, ensure_clean_directory
from app.repository.zip_handler import safe_extract_zip, validate_zip_magic_bytes, _purge_os_metadata_from_dir, unwrap_single_root_directory
from app.repository.github_handler import clone_public_repo, validate_github_url
from app.repository.file_scanner import (
    scan_repository,
    ScannedFileInfo,
    LANGUAGE_MAP,
    BINARY_EXTENSIONS,
    is_os_metadata,
    is_appledouble_file,
    is_binary_content,
)


SUPPORTED_IMAGE_EXTENSIONS = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
    ".webp": "image/webp",
}
MAX_IMAGE_FILE_BYTES = 15 * 1024 * 1024  # 15 MB cap


def validate_image_magic_bytes(file_path: str, expected_ext: str) -> Tuple[bool, str]:
    """
    Validates raster image magic bytes against the declared file extension.
    Returns (is_valid, mime_type).
    """
    try:
        with open(file_path, "rb") as f:
            header = f.read(16)
    except Exception:
        return False, ""

    ext = expected_ext.lower()
    if ext == ".png" and header.startswith(b"\x89PNG\r\n\x1a\n"):
        return True, "image/png"
    if ext in (".jpg", ".jpeg") and header.startswith(b"\xff\xd8\xff"):
        return True, "image/jpeg"
    if ext == ".gif" and (header.startswith(b"GIF87a") or header.startswith(b"GIF89a")):
        return True, "image/gif"
    if ext == ".webp" and len(header) >= 12 and header[:4] == b"RIFF" and header[8:12] == b"WEBP":
        return True, "image/webp"

    return False, ""


class ProjectService:
    @staticmethod
    def get_user_project_dir(user_id: int, project_id: str) -> str:
        """Returns the absolute source directory path for a user's project vault."""
        return os.path.abspath(
            os.path.join(settings.STORAGE_PROJECTS_DIR, f"user_{user_id}", str(project_id), "source")
        )

    @classmethod
    def create_project_record(
        cls,
        db: Session,
        user_id: int,
        name: str,
        source_type: str,
        repo_url: Optional[str] = None,
        default_branch: Optional[str] = "main",
        description: Optional[str] = None,
    ) -> Project:
        """Initializes and persists a pending project record in MySQL."""
        project_id = str(uuid.uuid4())
        source_dir = cls.get_user_project_dir(user_id, project_id)

        project = Project(
            id=project_id,
            user_id=user_id,
            name=name.strip()[:150],
            description=description.strip() if description else None,
            source_type=source_type,
            repo_url=repo_url,
            local_path=source_dir,
            default_branch=default_branch,
            status="PENDING",
            status_stage="Initializing repository workspace",
            progress_percentage=5,
        )
        db.add(project)
        db.commit()
        db.refresh(project)
        return project

    @classmethod
    def get_project_by_id(cls, db: Session, project_id: str, user_id: int) -> Project:
        """Retrieves a project enforcing strict tenant ownership isolation."""
        project = db.query(Project).filter(
            Project.id == project_id,
            Project.user_id == user_id,
        ).first()

        if not project:
            raise ProjectAccessDeniedError(f"Project '{project_id}' does not exist or access is unauthorized.")
        return project

    @classmethod
    def list_user_projects(cls, db: Session, user_id: int) -> List[Project]:
        """Lists all projects owned by the authenticated developer ordered by update time."""
        return (
            db.query(Project)
            .filter(Project.user_id == user_id)
            .order_by(Project.updated_at.desc())
            .all()
        )

    @classmethod
    def delete_project(cls, db: Session, project_id: str, user_id: int) -> bool:
        """
        Deletes a project record, its file catalog (via CASCADE), and purges its
        storage vault directory from disk.
        """
        project = cls.get_project_by_id(db, project_id, user_id)

        # Remove ChromaDB collection if indexed
        try:
            from app.indexing.chroma_service import ChromaService
            ChromaService().delete_project_collection(project_id)
        except Exception as e:
            logger.warning(f"Could not purge ChromaDB collection for project {project_id}: {str(e)}")

        # Remove disk directory
        parent_dir = os.path.dirname(project.local_path)
        if os.path.exists(parent_dir):
            try:
                shutil.rmtree(parent_dir, ignore_errors=True)
            except Exception as e:
                logger.warning(f"Could not remove project disk folder {parent_dir}: {str(e)}")

        db.delete(project)
        db.commit()
        return True

    @classmethod
    def rescan_project_files(cls, db: Session, project_id: str, user_id: int) -> Tuple[List[ScannedFileInfo], Dict[str, Any]]:
        """
        Safely purges any OS metadata from disk, unwraps root wrapper folders if present,
        rescans the file tree, and synchronizes the MySQL repository_files catalog.
        """
        project = cls.get_project_by_id(db, project_id, user_id)
        source_dir = project.local_path

        if not os.path.exists(source_dir):
            raise FileNotFoundInProjectError(f"Project source folder '{source_dir}' does not exist.")

        # Purge OS metadata files from disk
        _purge_os_metadata_from_dir(source_dir)
        # Unwrap single root wrapper directory if present
        unwrap_single_root_directory(source_dir)

        # Rescan disk repository with strict filtering
        scanned_files, summary = scan_repository(source_dir)

        # Synchronize repository_files in MySQL
        db.query(RepositoryFile).filter(RepositoryFile.project_id == project.id).delete()
        for sfile in scanned_files:
            repo_file = RepositoryFile(
                project_id=project.id,
                file_path=sfile.relative_path,
                file_name=sfile.file_name,
                file_extension=sfile.extension,
                language=sfile.language,
                file_size_bytes=sfile.size_bytes,
                line_count=sfile.line_count,
                sha256_hash=sfile.sha256_hash,
                is_indexed=False,
            )
            db.add(repo_file)

        project.total_files = summary["total_files"]
        project.total_lines = summary["total_lines"]
        db.commit()

        return scanned_files, summary

    @classmethod
    def process_zip_import(cls, db: Session, project_id: str, user_id: int, zip_file_stream: BinaryIO) -> None:
        """Executes the safe extraction, scanning, and indexing pipeline for an uploaded ZIP."""
        project = cls.get_project_by_id(db, project_id, user_id)
        source_dir = project.local_path

        try:
            # Stage 1: Validation & Extraction
            project.status = "EXTRACTING"
            project.status_stage = "Validating archive, filtering metadata, and extracting source"
            project.progress_percentage = 20
            db.commit()

            if not validate_zip_magic_bytes(zip_file_stream):
                raise IngestionError("The uploaded file is not a valid ZIP archive.")

            safe_extract_zip(zip_file_stream, source_dir)

            # Stage 2: Scanning & Cataloging
            project.status = "SCANNING"
            project.status_stage = "Scanning source code and cataloging repository files"
            project.progress_percentage = 50
            db.commit()

            scanned_files, summary = scan_repository(source_dir)

            # Stage 3: Register File Catalog in MySQL
            project.status_stage = "Saving clean file catalog to database"
            project.progress_percentage = 70
            db.commit()

            db.query(RepositoryFile).filter(RepositoryFile.project_id == project.id).delete()

            for sfile in scanned_files:
                repo_file = RepositoryFile(
                    project_id=project.id,
                    file_path=sfile.relative_path,
                    file_name=sfile.file_name,
                    file_extension=sfile.extension,
                    language=sfile.language,
                    file_size_bytes=sfile.size_bytes,
                    line_count=sfile.line_count,
                    sha256_hash=sfile.sha256_hash,
                    is_indexed=False,
                )
                db.add(repo_file)

            project.total_files = summary["total_files"]
            project.total_lines = summary["total_lines"]
            db.commit()

            # Stage 4: Automatic Code Indexing
            project.status_stage = "Extracting AST syntax trees and generating vector embeddings"
            project.progress_percentage = 85
            db.commit()

            try:
                from app.indexing.indexing_service import IndexingService
                indexing_service = IndexingService(db)
                job = indexing_service.create_indexing_job(project, user_id)
                indexing_res = indexing_service.run_indexing_pipeline(
                    project_id=project.id,
                    user_id=user_id,
                    job_id=job.id,
                    is_rebuild=False,
                )
                if indexing_res.get("status") == "COMPLETED":
                    project.status = "READY"
                    project.status_stage = "Repository ingestion and code indexing completed successfully"
                else:
                    project.status = "READY"
                    project.status_stage = "Repository ingested; indexing pending"
            except Exception as idx_err:
                logger.warning(f"Automatic indexing after ZIP import failed for project {project_id}: {idx_err}")
                project.status = "READY"
                project.status_stage = "Repository ingestion completed; indexing can be triggered manually"

            project.progress_percentage = 100
            project.error_message = None
            db.commit()

        except Exception as e:
            logger.error(f"ZIP ingestion failed for project {project_id}: {str(e)}", exc_info=True)
            project.status = "FAILED"
            project.status_stage = "Ingestion failed"
            project.error_message = str(e)
            db.commit()
            if os.path.exists(source_dir):
                shutil.rmtree(source_dir, ignore_errors=True)

    @classmethod
    def process_github_import(cls, db: Session, project_id: str, user_id: int, repo_url: str, branch: Optional[str] = None) -> None:
        """Executes the shallow clone, scanning, and indexing pipeline for a public GitHub repo."""
        project = cls.get_project_by_id(db, project_id, user_id)
        source_dir = project.local_path

        try:
            # Stage 1: Shallow Clone
            project.status = "CLONING"
            project.status_stage = "Executing safe Git shallow clone"
            project.progress_percentage = 20
            db.commit()

            clone_meta = clone_public_repo(repo_url, source_dir, branch=branch)
            project.commit_hash = clone_meta.get("commit_hash")
            project.default_branch = clone_meta.get("branch") or "main"
            db.commit()

            # Stage 2: Scanning
            project.status = "SCANNING"
            project.status_stage = "Scanning repository and filtering sensitive files"
            project.progress_percentage = 50
            db.commit()

            scanned_files, summary = scan_repository(source_dir)

            # Stage 3: Register File Catalog in MySQL
            project.status_stage = "Saving file metadata to database"
            project.progress_percentage = 70
            db.commit()

            db.query(RepositoryFile).filter(RepositoryFile.project_id == project.id).delete()

            for sfile in scanned_files:
                repo_file = RepositoryFile(
                    project_id=project.id,
                    file_path=sfile.relative_path,
                    file_name=sfile.file_name,
                    file_extension=sfile.extension,
                    language=sfile.language,
                    file_size_bytes=sfile.size_bytes,
                    line_count=sfile.line_count,
                    sha256_hash=sfile.sha256_hash,
                    is_indexed=False,
                )
                db.add(repo_file)

            project.total_files = summary["total_files"]
            project.total_lines = summary["total_lines"]
            db.commit()

            # Stage 4: Automatic Code Indexing
            project.status_stage = "Extracting AST syntax trees and generating vector embeddings"
            project.progress_percentage = 85
            db.commit()

            try:
                from app.indexing.indexing_service import IndexingService
                indexing_service = IndexingService(db)
                job = indexing_service.create_indexing_job(project, user_id)
                indexing_res = indexing_service.run_indexing_pipeline(
                    project_id=project.id,
                    user_id=user_id,
                    job_id=job.id,
                    is_rebuild=False,
                )
                if indexing_res.get("status") == "COMPLETED":
                    project.status = "READY"
                    project.status_stage = "Repository ingestion and code indexing completed successfully"
                else:
                    project.status = "READY"
                    project.status_stage = "Repository ingested; indexing pending"
            except Exception as idx_err:
                logger.warning(f"Automatic indexing after GitHub import failed for project {project_id}: {idx_err}")
                project.status = "READY"
                project.status_stage = "Repository ingestion completed; indexing can be triggered manually"

            project.progress_percentage = 100
            project.error_message = None
            db.commit()

        except Exception as e:
            logger.error(f"GitHub ingestion failed for project {project_id}: {str(e)}", exc_info=True)
            project.status = "FAILED"
            project.status_stage = "Ingestion failed"
            project.error_message = str(e)
            db.commit()
            if os.path.exists(source_dir):
                shutil.rmtree(source_dir, ignore_errors=True)

    @classmethod
    def get_file_tree(cls, db: Session, project_id: str, user_id: int) -> Dict[str, Any]:
        """Constructs a hierarchical file tree from registered files in the project."""
        project = cls.get_project_by_id(db, project_id, user_id)
        files = (
            db.query(RepositoryFile)
            .filter(RepositoryFile.project_id == project.id)
            .order_by(RepositoryFile.file_path.asc())
            .all()
        )

        root: Dict[str, Any] = {
            "name": project.name,
            "path": "",
            "type": "directory",
            "children": {},
        }

        for f in files:
            parts = f.file_path.split("/")
            curr = root
            accumulated_path = ""
            for i, part in enumerate(parts):
                accumulated_path = f"{accumulated_path}/{part}" if accumulated_path else part
                is_file = (i == len(parts) - 1)

                if is_file:
                    curr["children"][part] = {
                        "name": part,
                        "path": f.file_path,
                        "type": "file",
                        "language": f.language,
                        "size_bytes": f.file_size_bytes,
                        "line_count": f.line_count,
                    }
                else:
                    if part not in curr["children"]:
                        curr["children"][part] = {
                            "name": part,
                            "path": accumulated_path,
                            "type": "directory",
                            "children": {},
                        }
                    curr = curr["children"][part]

        def format_node(node: Dict[str, Any]) -> Dict[str, Any]:
            if node["type"] == "directory":
                children_list = list(node["children"].values())
                children_list.sort(key=lambda x: (0 if x["type"] == "directory" else 1, x["name"].lower()))
                return {
                    "name": node["name"],
                    "path": node["path"],
                    "type": "directory",
                    "children": [format_node(c) for c in children_list],
                }
            return node

        return format_node(root)

    @classmethod
    def read_file_content(cls, db: Session, project_id: str, user_id: int, relative_path: str) -> Dict[str, Any]:
        """
        Safely reads the content of an individual file within the project vault.
        Enforces relative path validation, rejects OS metadata/AppleDouble files,
        and cleanly reports binary assets without sending corrupt bytes to Monaco.
        """
        project = cls.get_project_by_id(db, project_id, user_id)
        clean_rel_path = validate_relative_path(relative_path)
        target_path = safe_join(project.local_path, clean_rel_path)

        if not os.path.exists(target_path) or not os.path.isfile(target_path):
            raise FileNotFoundInProjectError(f"File '{clean_rel_path}' does not exist in project '{project.id}'.")

        # Exclude OS metadata and AppleDouble files
        fname = os.path.basename(clean_rel_path)
        if is_os_metadata(fname, clean_rel_path) or is_appledouble_file(target_path):
            raise IngestionError(f"File '{clean_rel_path}' is an operating system metadata file and cannot be viewed as source code.")

        stat = os.stat(target_path)
        if stat.st_size > 10 * 1024 * 1024:
            raise IngestionError(f"File '{clean_rel_path}' exceeds the 10 MB maximum viewer threshold.")

        ext = os.path.splitext(clean_rel_path)[1].lower()

        # Handle binary files gracefully
        if ext in BINARY_EXTENSIONS or is_binary_content(target_path):
            return {
                "file_path": clean_rel_path,
                "file_name": fname,
                "language": "Binary",
                "size_bytes": stat.st_size,
                "total_lines": 0,
                "content": "[Binary file or unsupported encoding. Binary files cannot be displayed in the code viewer.]",
                "is_binary": True,
            }

        language = LANGUAGE_MAP.get(ext, "Plain Text" if fname.startswith(".") else "Unknown")

        try:
            with open(target_path, "r", encoding="utf-8", errors="replace") as f:
                content = f.read()
        except Exception as e:
            raise IngestionError(f"Could not read file content: {str(e)}")

        line_count = max(content.count("\n") + (1 if content and not content.endswith("\n") else 0), 1)

        return {
            "file_path": clean_rel_path,
            "file_name": fname,
            "language": language,
            "size_bytes": stat.st_size,
            "total_lines": line_count,
            "content": content,
            "is_binary": False,
        }

    @classmethod
    def get_raw_image_file(
        cls, db: Session, project_id: str, user_id: int, relative_path: str
    ) -> Tuple[str, str, int]:
        """
        Safely resolves, validates, and authorizes raw raster image assets for preview.
        Enforces:
        - Authenticated project ownership check
        - Strict relative path traversal rejection (validate_relative_path + safe_join)
        - Symlink escape rejection
        - Explicit raster format restriction (PNG, JPEG, GIF, WebP)
        - SVG policy rejection to prevent XSS
        - Physical file existence and non-directory check
        - 15 MB max file size cap
        - True binary file signature (magic bytes) validation
        Returns: (target_path, mime_type, file_size_bytes)
        """
        project = cls.get_project_by_id(db, project_id, user_id)
        clean_rel_path = validate_relative_path(relative_path)
        ext = os.path.splitext(clean_rel_path)[1].lower()

        if ext == ".svg":
            raise IngestionError(
                "SVG format is not supported for raw inline preview due to security policy. Supported formats: PNG, JPEG, GIF, WebP."
            )

        if ext not in SUPPORTED_IMAGE_EXTENSIONS:
            raise IngestionError(
                f"Unsupported file format for raw image preview: '{ext}'. This endpoint only serves verified raster image assets (PNG, JPEG, GIF, WebP)."
            )

        target_path = safe_join(project.local_path, clean_rel_path)

        if os.path.islink(target_path):
            raise IngestionError(f"File '{clean_rel_path}' is a symbolic link and cannot be accessed.")

        if not os.path.exists(target_path) or not os.path.isfile(target_path):
            raise FileNotFoundInProjectError(f"File '{clean_rel_path}' does not exist in project '{project.id}'.")

        stat = os.stat(target_path)
        if stat.st_size > MAX_IMAGE_FILE_BYTES:
            raise IngestionError(f"Image '{clean_rel_path}' exceeds the 15 MB maximum size threshold.")

        is_valid, mime_type = validate_image_magic_bytes(target_path, ext)
        if not is_valid:
            raise IngestionError(f"Invalid file signature: '{clean_rel_path}' does not match expected {ext} image format.")

        return target_path, mime_type, stat.st_size
