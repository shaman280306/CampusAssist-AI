"""
Backup & Restore Utility for CampusAssist AI.
Creates timestamped zip archives of relational DB, private document storage, and ChromaDB.
"""
import os
import sys
import zipfile
from datetime import datetime, timezone

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def create_backup(output_dir: str | None = None) -> str:
    target_dir = output_dir or os.path.join(BASE_DIR, "backups")
    os.makedirs(target_dir, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    archive_path = os.path.join(target_dir, f"campusassist_backup_{stamp}.zip")

    include_dirs = [
        os.path.join(BASE_DIR, "backend", "data"),
        os.path.join(BASE_DIR, "backend", "storage"),
        os.path.join(BASE_DIR, "rag-chatbot", "chroma_db"),
    ]

    with zipfile.ZipFile(archive_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for folder in include_dirs:
            if not os.path.exists(folder):
                continue
            for root, _, files in os.walk(folder):
                for file in files:
                    if file.startswith(".jwt_secret"):
                        continue
                    full_path = os.path.join(root, file)
                    rel_path = os.path.relpath(full_path, BASE_DIR)
                    zf.write(full_path, rel_path)

    return archive_path


def restore_backup(archive_path: str, restore_root: str | None = None) -> int:
    root = os.path.abspath(restore_root or BASE_DIR)
    count = 0
    with zipfile.ZipFile(archive_path, "r") as zf:
        for member in zf.namelist():
            dest = os.path.abspath(os.path.join(root, member))
            if not dest.startswith(root):
                raise ValueError(f"Unsafe zip member path blocked: {member}")
            zf.extract(member, root)
            count += 1
    return count


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "restore":
        restored = restore_backup(sys.argv[2])
        print(f"Restored {restored} files from {sys.argv[2]}")
    else:
        path = create_backup()
        print(f"Backup created at: {path}")
