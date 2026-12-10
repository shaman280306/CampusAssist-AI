import os
import shutil
from pathlib import Path
from backend.core.config import get_settings
from backend.core.security import sanitize_filename


class PrivateStorageService:
    """
    Private object storage abstraction.
    - Local mode stores files inside `backend/storage/private/{user_id}/{doc_id}/{safe_name}`
      outside any public web root, accessible only via authenticated API or short-lived signed URLs.
    - Designed with clean abstraction for S3 / Cloudflare R2 / Supabase Storage in production.
    """

    def __init__(self):
        self.settings = get_settings()
        self.root = Path(self.settings.PRIVATE_STORAGE_DIR).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _resolve_safe_path(self, storage_key: str) -> Path:
        candidate = (self.root / storage_key).resolve()
        if not str(candidate).startswith(str(self.root)):
            raise ValueError("Unsafe storage path rejected.")
        return candidate

    def store_bytes(self, user_id: str, document_id: str, filename: str, raw_bytes: bytes) -> str:
        safe_name = sanitize_filename(filename)
        storage_key = f"{str(user_id)}/{str(document_id)}/{safe_name}"
        target_path = self._resolve_safe_path(storage_key)
        target_path.parent.mkdir(parents=True, exist_ok=True)
        with open(target_path, "wb") as f:
            f.write(raw_bytes)
        return storage_key

    def get_local_path(self, storage_key: str) -> Path:
        path = self._resolve_safe_path(storage_key)
        if not path.exists():
            raise FileNotFoundError("Stored document object not found.")
        return path

    def read_bytes(self, storage_key: str) -> bytes:
        path = self.get_local_path(storage_key)
        with open(path, "rb") as f:
            return f.read()

    def delete_object(self, storage_key: str) -> bool:
        try:
            path = self._resolve_safe_path(storage_key)
            if path.exists():
                path.unlink()
            parent = path.parent
            if parent.exists() and parent != self.root and not any(parent.iterdir()):
                parent.rmdir()
            return True
        except Exception:
            return False

    def delete_user_directory(self, user_id: str) -> None:
        user_dir = self._resolve_safe_path(str(user_id))
        if user_dir.exists() and user_dir.is_dir():
            shutil.rmtree(user_dir, ignore_errors=True)


storage_service = PrivateStorageService()
