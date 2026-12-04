# CodeMentor AI - Ingestion & Repository Limits

MAX_ZIP_UPLOAD_BYTES = 50 * 1024 * 1024       # 50 MB compressed cap
MAX_EXTRACTED_BYTES = 250 * 1024 * 1024      # 250 MB decompressed cap
MAX_FILE_COUNT = 2000                        # Max file count per project
MAX_INDIVIDUAL_FILE_BYTES = 10 * 1024 * 1024 # 10 MB per source file
MAX_COMPRESSION_RATIO = 10.0                 # Max ratio threshold heuristic
GIT_CLONE_TIMEOUT_SECONDS = 30               # Max seconds for shallow clone


class IngestionError(Exception):
    """Base class for repository ingestion and extraction failures."""
    def __init__(self, message: str, code: str = "INGESTION_ERROR"):
        super().__init__(message)
        self.message = message
        self.code = code


class ZipSlipError(IngestionError):
    """Raised when an archive entry attempts path traversal outside target directory."""
    def __init__(self, message: str = "ZIP Slip path traversal attempt detected"):
        super().__init__(message, code="ZIP_SLIP_ATTEMPT")


class ZipBombError(IngestionError):
    """Raised when an archive exceeds byte or ratio thresholds."""
    def __init__(self, message: str = "Decompressed data exceeds safe threshold (ZIP Bomb defense)"):
        super().__init__(message, code="ZIP_BOMB_DETECTED")


class FileLimitExceededError(IngestionError):
    """Raised when file count or individual file size exceeds allowed limits."""
    def __init__(self, message: str):
        super().__init__(message, code="FILE_LIMIT_EXCEEDED")


class InvalidRepositoryUrlError(IngestionError):
    """Raised when a remote repository URL fails validation or SSRF checks."""
    def __init__(self, message: str):
        super().__init__(message, code="INVALID_REPO_URL")


class GitCloneError(IngestionError):
    """Raised when Git shallow clone fails or times out."""
    def __init__(self, message: str):
        super().__init__(message, code="GIT_CLONE_FAILED")


class ProjectAccessDeniedError(Exception):
    """Raised when a user attempts to access or modify another user's project."""
    def __init__(self, message: str = "Access to the requested project is denied."):
        super().__init__(message)
        self.message = message


class FileNotFoundInProjectError(Exception):
    """Raised when a requested relative file does not exist in the project."""
    def __init__(self, message: str = "The requested file does not exist in this project."):
        super().__init__(message)
        self.message = message
