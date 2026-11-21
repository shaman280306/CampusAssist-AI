import os
import sys
import json
from datetime import datetime
import chromadb

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

DATA_DIR = os.path.join(SCRIPT_DIR, "data")
REGISTRY_PATH = os.path.join(DATA_DIR, "document_registry.json")
CHROMA_DIR = os.path.join(SCRIPT_DIR, "chroma_db")


def ensure_data_dir():
    """Ensure data storage directory exists."""
    os.makedirs(DATA_DIR, exist_ok=True)


def get_chroma_collection():
    """Returns the persistent ChromaDB collection safely."""
    try:
        client = chromadb.PersistentClient(path=CHROMA_DIR)
        return client.get_or_create_collection("langchain")
    except Exception as e:
        print(f"[DocumentManager] Warning: Could not access ChromaDB collection: {e}")
        return None


def load_registry() -> dict:
    """Loads document registry from disk or initializes if absent."""
    ensure_data_dir()
    if os.path.exists(REGISTRY_PATH):
        try:
            with open(REGISTRY_PATH, "r", encoding="utf-8") as f:
                registry = json.load(f)
                return registry
        except Exception as e:
            print(f"[DocumentManager] Error reading registry: {e}")
    return {}


def save_registry(registry: dict):
    """Saves document registry to disk."""
    ensure_data_dir()
    try:
        with open(REGISTRY_PATH, "w", encoding="utf-8") as f:
            json.dump(registry, f, indent=2, ensure_ascii=False)
    except Exception as e:
        print(f"[DocumentManager] Error saving registry: {e}")


def sync_registry_with_chroma() -> dict:
    """
    Syncs the registry with existing ChromaDB contents.
    Ensures previously indexed documents are recognized after restart.
    """
    registry = load_registry()
    col = get_chroma_collection()
    if col is None:
        return registry

    try:
        data = col.get()
        metadatas = data.get("metadatas", [])
        ids = data.get("ids", [])

        # Count chunks and pages per source in ChromaDB
        source_counts = {}
        for m in metadatas:
            if not m:
                continue
            raw_src = m.get("source", "")
            base_src = os.path.basename(raw_src) if raw_src else "Unknown"
            if not base_src:
                continue
            if base_src not in source_counts:
                source_counts[base_src] = {"chunks": 0, "pages": set()}
            source_counts[base_src]["chunks"] += 1
            if "page" in m and m["page"] is not None:
                source_counts[base_src]["pages"].add(m["page"])

        modified = False
        for src, info in source_counts.items():
            if src not in registry:
                registry[src] = {
                    "filename": src,
                    "filesize": 0,
                    "pages": len(info["pages"]) if info["pages"] else 1,
                    "chunks": info["chunks"],
                    "indexed_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "status": "indexed"
                }
                modified = True
            else:
                # Update chunk/page count if missing
                if registry[src].get("chunks", 0) == 0:
                    registry[src]["chunks"] = info["chunks"]
                    registry[src]["pages"] = len(info["pages"]) if info["pages"] else registry[src].get("pages", 1)
                    modified = True

        if modified:
            save_registry(registry)
    except Exception as e:
        print(f"[DocumentManager] Sync warning: {e}")

    return registry


def is_document_indexed(filename: str) -> bool:
    """Checks whether a document is already indexed to prevent duplicates."""
    base_name = os.path.basename(filename)
    registry = load_registry()
    if base_name in registry:
        return True

    # Also check ChromaDB directly
    col = get_chroma_collection()
    if col is not None:
        try:
            res = col.get(where={"source": base_name})
            if res and res.get("ids"):
                return True
        except Exception:
            pass
    return False


def add_document_to_registry(filename: str, filesize: int, page_count: int, chunk_count: int) -> dict:
    """Records an indexed document into the persistent registry."""
    base_name = os.path.basename(filename)
    registry = load_registry()
    entry = {
        "filename": base_name,
        "filesize": filesize,
        "pages": max(1, page_count),
        "chunks": chunk_count,
        "indexed_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "status": "indexed"
    }
    registry[base_name] = entry
    save_registry(registry)
    return entry


def delete_document(filename: str) -> bool:
    """
    Safely removes a document and all of its vectors from ChromaDB
    without affecting other documents or resetting the database.
    """
    base_name = os.path.basename(filename)
    deleted_any = False

    col = get_chroma_collection()
    if col is not None:
        try:
            # Match both exact basename and any metadata containing this source
            res = col.get()
            chunk_ids_to_delete = []
            metadatas = res.get("metadatas", [])
            ids = res.get("ids", [])

            for chunk_id, meta in zip(ids, metadatas):
                if meta:
                    src = meta.get("source", "")
                    if src == base_name or os.path.basename(src) == base_name:
                        chunk_ids_to_delete.append(chunk_id)

            if chunk_ids_to_delete:
                col.delete(ids=chunk_ids_to_delete)
                print(f"[DocumentManager] Deleted {len(chunk_ids_to_delete)} vectors for '{base_name}' from ChromaDB.")
                deleted_any = True
            else:
                print(f"[DocumentManager] No vector chunks found in ChromaDB for '{base_name}'.")
        except Exception as e:
            print(f"[DocumentManager] Error deleting vectors from ChromaDB: {e}")

    # Remove from registry
    registry = load_registry()
    if base_name in registry:
        del registry[base_name]
        save_registry(registry)
        deleted_any = True

    return deleted_any


def get_all_documents() -> list:
    """Returns a list of all registered documents sorted by indexed date."""
    registry = sync_registry_with_chroma()
    docs = list(registry.values())
    docs.sort(key=lambda x: x.get("indexed_at", ""), reverse=True)
    return docs


def get_document_stats() -> dict:
    """Returns aggregate statistics over all indexed documents."""
    docs = get_all_documents()
    total_docs = len(docs)
    total_pages = sum(d.get("pages", 1) for d in docs)
    total_chunks = sum(d.get("chunks", 0) for d in docs)
    total_bytes = sum(d.get("filesize", 0) for d in docs)

    return {
        "total_documents": total_docs,
        "total_pages": total_pages,
        "total_chunks": total_chunks,
        "total_size_bytes": total_bytes
    }
