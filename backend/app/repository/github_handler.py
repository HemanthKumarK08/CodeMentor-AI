import os
import re
import shutil
import subprocess
import tempfile
from typing import Dict, Any, Optional
from urllib.parse import urlparse

from app.security.limits import (
    GIT_CLONE_TIMEOUT_SECONDS,
    MAX_EXTRACTED_BYTES,
    MAX_FILE_COUNT,
    InvalidRepositoryUrlError,
    GitCloneError,
    FileLimitExceededError,
)
from app.security.path_guard import ensure_clean_directory

# Strict regex matching public GitHub repository URLs: https://github.com/{owner}/{repo}
GITHUB_URL_REGEX = re.compile(
    r"^https:\/\/(?:www\.)?github\.com\/([A-Za-z0-9_.-]+)\/([A-Za-z0-9_.-]+?)(?:\.git)?\/?$"
)


def validate_github_url(url: str) -> Dict[str, str]:
    """
    Validates that a URL is an authentic, public HTTPS GitHub repository URL.
    Blocks SSRF, loopbacks, private IPs, credentials, query parameters, and alternative protocols.
    """
    if not url or not isinstance(url, str):
        raise InvalidRepositoryUrlError("Repository URL must be a non-empty string.")

    url = url.strip()

    # Reject credentials in URL (e.g. https://user:pass@github.com/...)
    if "@" in url:
        raise InvalidRepositoryUrlError("Repository URLs containing embedded user credentials are not allowed.")

    try:
        parsed = urlparse(url)
    except Exception as e:
        raise InvalidRepositoryUrlError(f"Malformed URL: {str(e)}")

    # Protocol must be strictly HTTPS
    if parsed.scheme.lower() != "https":
        raise InvalidRepositoryUrlError(f"Unsupported protocol '{parsed.scheme}'. Only HTTPS is permitted.")

    # Hostname must be strictly github.com
    hostname = (parsed.hostname or "").lower()
    if hostname not in ("github.com", "www.github.com"):
        raise InvalidRepositoryUrlError(f"Invalid host '{hostname}'. Only public repositories on github.com are supported.")

    # Reject query parameters and fragments
    if parsed.query or parsed.fragment:
        raise InvalidRepositoryUrlError("Repository URLs must not contain query parameters or fragments.")

    # Reject port numbers (e.g. github.com:8080)
    if parsed.port and parsed.port != 443:
        raise InvalidRepositoryUrlError("Non-standard ports are prohibited.")

    # Validate against regex and extract owner and repository
    match = GITHUB_URL_REGEX.match(url)
    if not match:
        raise InvalidRepositoryUrlError(
            "Invalid GitHub repository URL format. Expected: https://github.com/owner/repository"
        )

    owner, repo = match.groups()
    clean_url = f"https://github.com/{owner}/{repo}.git"

    return {
        "owner": owner,
        "repo": repo,
        "clean_url": clean_url,
        "project_name": repo,
    }


def clone_public_repo(
    repo_url: str,
    final_destination: str,
    branch: Optional[str] = None,
    timeout_seconds: int = GIT_CLONE_TIMEOUT_SECONDS,
) -> Dict[str, Any]:
    """
    Safely shallow-clones a public GitHub repository into final_destination.
    Restricts Git protocols to HTTPS, disables hooks and submodules, captures
    commit metadata, and removes .git state before registering the files.
    """
    validated = validate_github_url(repo_url)
    clean_url = validated["clean_url"]

    temp_dir = tempfile.mkdtemp(prefix="codementor_git_")

    try:
        cmd = [
            "git",
            "clone",
            "--depth", "1",
            "--single-branch",
            "-c", "core.hooksPath=/dev/null",      # Prohibit hook execution
            "-c", "submodule.recurse=false",        # Prohibit recursive submodules
        ]

        if branch:
            cmd.extend(["--branch", branch])

        cmd.extend([clean_url, temp_dir])

        # Enforce secure environment variables: no interactive prompt, https only
        env = {
            **os.environ,
            "GIT_TERMINAL_PROMPT": "0",
            "GIT_ALLOW_PROTOCOL": "https",
        }

        try:
            result = subprocess.run(
                cmd,
                env=env,
                capture_output=True,
                text=True,
                timeout=timeout_seconds,
                check=False,
            )
        except subprocess.TimeoutExpired:
            raise GitCloneError(
                f"Repository clone timed out after {timeout_seconds} seconds. Repository may be too large or network is throttled."
            )

        if result.returncode != 0:
            err_msg = result.stderr.strip()
            # Sanitize error to avoid leaking system paths
            if "Authentication failed" in err_msg or "could not read Username" in err_msg or "Repository not found" in err_msg:
                raise GitCloneError(
                    "Could not access public GitHub repository. Please verify that the repository exists and is public."
                )
            raise GitCloneError(f"Git clone failed: {err_msg[:200]}")

        # Extract commit hash
        commit_hash = None
        try:
            rev_res = subprocess.run(
                ["git", "rev-parse", "HEAD"],
                cwd=temp_dir,
                capture_output=True,
                text=True,
                timeout=5,
            )
            if rev_res.returncode == 0:
                commit_hash = rev_res.stdout.strip()
        except Exception:
            pass

        # Extract branch name if not provided
        detected_branch = branch
        if not detected_branch:
            try:
                branch_res = subprocess.run(
                    ["git", "rev-parse", "--abbrev-ref", "HEAD"],
                    cwd=temp_dir,
                    capture_output=True,
                    text=True,
                    timeout=5,
                )
                if branch_res.returncode == 0:
                    detected_branch = branch_res.stdout.strip()
            except Exception:
                detected_branch = "main"

        # Remove .git folder immediately to prevent storing Git internals
        git_dir = os.path.join(temp_dir, ".git")
        if os.path.exists(git_dir):
            shutil.rmtree(git_dir, ignore_errors=True)

        # Validate total size and file count
        total_size = 0
        file_count = 0
        for root, dirs, files in os.walk(temp_dir):
            file_count += len(files)
            for f in files:
                try:
                    total_size += os.path.getsize(os.path.join(root, f))
                except OSError:
                    pass

        if total_size > MAX_EXTRACTED_BYTES:
            raise GitCloneError(
                f"Repository content size ({total_size // (1024*1024)} MB) exceeds maximum allowed limit of {MAX_EXTRACTED_BYTES // (1024*1024)} MB."
            )

        if file_count > MAX_FILE_COUNT:
            raise FileLimitExceededError(
                f"Repository contains {file_count} files, exceeding limit of {MAX_FILE_COUNT} files."
            )

        # Move to final destination
        ensure_clean_directory(final_destination)
        for item in os.listdir(temp_dir):
            src_item = os.path.join(temp_dir, item)
            dst_item = os.path.join(final_destination, item)
            shutil.move(src_item, dst_item)

        return {
            "commit_hash": commit_hash,
            "branch": detected_branch or "main",
            "destination": final_destination,
            "project_name": validated["project_name"],
            "repo_url": clean_url,
        }

    finally:
        # Guarantee cleanup of staging clone directory
        if os.path.exists(temp_dir):
            shutil.rmtree(temp_dir, ignore_errors=True)
