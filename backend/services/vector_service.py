import hashlib
import math
import os
import re
import sys
import chromadb
from backend.core.config import get_settings

# Ensure legacy rag-chatbot modules are importable without modifying them
settings = get_settings()
if settings.LEGACY_RAG_DIR not in sys.path:
    sys.path.insert(0, settings.LEGACY_RAG_DIR)

# Lazy singleton references so server startup is fast and models load once
_EMBEDDINGS_CACHE = None
_RERANKER_CACHE = None

_STOPWORDS = frozenset({
    "a", "an", "and", "are", "as", "at", "be", "by", "do", "does", "for", "from",
    "has", "have", "how", "in", "is", "it", "of", "on", "or", "that", "the",
    "this", "to", "was", "were", "what", "when", "where", "which", "who", "why",
    "will", "with",
})


def _tokenize_terms(text: str) -> list[str]:
    return [t for t in re.findall(r"[a-z0-9]+", (text or "").lower()) if len(t) >= 2 and t not in _STOPWORDS]


class LightweightHashingEmbeddings:
    """Zero-PyTorch 384-dim L2-normalized feature-hashing embeddings for low-RAM production."""

    DIM = 384

    def _embed_one(self, text: str) -> list[float]:
        vec = [0.0] * self.DIM
        tokens = re.findall(r"[a-z0-9]+", (text or "").lower())
        features: list[tuple[str, float]] = []
        for idx, tok in enumerate(tokens):
            weight = 0.35 if tok in _STOPWORDS else 1.0
            features.append((f"w:{tok}", weight))
            if idx + 1 < len(tokens):
                features.append((f"b:{tok}_{tokens[idx + 1]}", 0.8))
            if len(tok) >= 4:
                for start in range(len(tok) - 2):
                    features.append((f"c:{tok[start:start + 3]}", 0.3))
        if not features:
            return vec
        for feat, w in features:
            digest = hashlib.blake2b(feat.encode("utf-8"), digest_size=8).digest()
            bucket = int.from_bytes(digest[:4], "little") % self.DIM
            sign = 1.0 if (digest[4] & 1) == 0 else -1.0
            vec[bucket] += sign * w
        norm = math.sqrt(sum(v * v for v in vec))
        if norm > 0.0:
            vec = [v / norm for v in vec]
        return vec

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._embed_one(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._embed_one(text)


def lightweight_rerank_candidates(query: str, candidates: list[dict]) -> list[dict]:
    """Scores retrieved chunks using lexical overlap + vector similarity without CrossEncoder RAM."""
    q_terms = set(_tokenize_terms(query))
    q_list = _tokenize_terms(query)
    q_bigrams = {f"{q_list[i]}_{q_list[i + 1]}" for i in range(len(q_list) - 1)}

    for c in candidates:
        content = c.get("content", "")
        c_terms = set(_tokenize_terms(content))
        c_list = _tokenize_terms(content)
        c_bigrams = {f"{c_list[i]}_{c_list[i + 1]}" for i in range(len(c_list) - 1)}

        overlap = (len(q_terms & c_terms) / len(q_terms)) if q_terms else 0.0
        bigram_bonus = (0.15 * (len(q_bigrams & c_bigrams) / len(q_bigrams))) if q_bigrams else 0.0
        sim_bonus = 0.25 * max(0.0, float(c.get("vector_similarity", 0.0)) - 0.15) if overlap > 0 else 0.0
        c["rerank_score"] = round(min(1.0, 0.75 * overlap + bigram_bonus + sim_bonus), 4)

    candidates.sort(key=lambda x: (x["rerank_score"], x.get("vector_similarity", 0.0)), reverse=True)
    return candidates


def get_embeddings():
    """Returns lightweight hashing embeddings in low-RAM production, or all-MiniLM-L6-v2 locally."""
    global _EMBEDDINGS_CACHE
    if get_settings().use_lightweight_ml:
        return LightweightHashingEmbeddings()
    if _EMBEDDINGS_CACHE is None:
        from rag_chain import _EMBEDDINGS
        _EMBEDDINGS_CACHE = _EMBEDDINGS
    return _EMBEDDINGS_CACHE


def get_reranker():
    """Returns None in lightweight production mode, or the BGE CrossEncoder singleton locally."""
    global _RERANKER_CACHE
    if get_settings().use_lightweight_ml:
        return None
    if _RERANKER_CACHE is None:
        from rag_chain import _RERANKER
        _RERANKER_CACHE = _RERANKER
    return _RERANKER_CACHE


class TenantVectorService:
    """
    Vector-store abstraction over ChromaDB.
    Uses a dedicated multi-tenant collection `campusassist_tenants` in the existing
    persistent ChromaDB directory so the legacy Streamlit `langchain` collection (191 chunks)
    remains 100% preserved and untouched, while every v2 chunk carries strict
    `owner_id`, `workspace_id`, and `document_id` metadata filters.
    """

    TENANT_COLLECTION = "campusassist_tenants"

    def __init__(self):
        self.chroma_dir = settings.CHROMA_DIR
        os.makedirs(self.chroma_dir, exist_ok=True)
        self._client = chromadb.PersistentClient(path=self.chroma_dir)

    def _get_collection(self):
        return self._client.get_or_create_collection(self.TENANT_COLLECTION)

    def health_check(self) -> dict:
        try:
            col = self._get_collection()
            return {"status": "ok", "provider": "chromadb", "tenant_vectors": col.count()}
        except Exception as exc:
            return {"status": "error", "provider": "chromadb", "error": str(exc)}

    def index_chunks(
        self,
        owner_id: str,
        workspace_id: str,
        document_id: str,
        filename: str,
        chunks: list[dict],
    ) -> list[str]:
        """
        Embeds and indexes chunk dicts (`chunk_index`, `page_number`, `content`)
        with strict tenant metadata.
        """
        if not chunks:
            return []

        col = self._get_collection()
        embeddings_model = get_embeddings()
        texts = [c["content"] for c in chunks]
        vectors = embeddings_model.embed_documents(texts)

        ids = [f"{str(document_id)}_{c['chunk_index']}" for c in chunks]
        metadatas = [
            {
                "owner_id": str(owner_id),
                "workspace_id": str(workspace_id),
                "document_id": str(document_id),
                "source": filename,
                "page": int(c["page_number"]) if c["page_number"] is not None else -1,
                "chunk_index": int(c["chunk_index"]),
            }
            for c in chunks
        ]

        col.upsert(ids=ids, embeddings=vectors, documents=texts, metadatas=metadatas)
        return ids

    def query_user_vectors(
        self,
        owner_id: str,
        query: str,
        workspace_id: str | None = None,
        document_ids: list[str] | None = None,
        top_k: int = 12,
        rerank_top_k: int = 5,
    ) -> list[dict]:
        """
        Strictly tenant-scoped semantic retrieval + CrossEncoder reranking.
        Never returns another user's chunks.
        """
        col = self._get_collection()
        if col.count() == 0:
            return []

        # Build strict Chroma `where` filter enforcing owner_id
        conditions = [{"owner_id": str(owner_id)}]
        if workspace_id:
            conditions.append({"workspace_id": str(workspace_id)})
        if document_ids:
            doc_id_strs = [str(d) for d in document_ids]
            if len(doc_id_strs) == 1:
                conditions.append({"document_id": doc_id_strs[0]})
            else:
                conditions.append({"document_id": {"$in": doc_id_strs}})

        where_filter = conditions[0] if len(conditions) == 1 else {"$and": conditions}

        embeddings_model = get_embeddings()
        query_vec = embeddings_model.embed_query(query)

        # Check matching count first to avoid Chroma n_results > count errors
        existing = col.get(where=where_filter, include=[])
        available = len(existing.get("ids", []))
        if available == 0:
            return []

        n_results = min(top_k, available)
        res = col.query(
            query_embeddings=[query_vec],
            n_results=n_results,
            where=where_filter,
            include=["documents", "metadatas", "distances"],
        )

        docs = res.get("documents", [[]])[0]
        metas = res.get("metadatas", [[]])[0]
        dists = res.get("distances", [[]])[0]

        candidates = []
        for text, meta, dist in zip(docs, metas, dists):
            # Defense in depth: re-verify owner_id in Python even after Chroma filter
            if not meta or meta.get("owner_id") != str(owner_id):
                continue
            raw_page = meta.get("page", -1)
            page_num = (int(raw_page) + 1) if isinstance(raw_page, int) and raw_page >= 0 else None
            similarity = max(0.0, min(1.0, 1.0 - (float(dist) / 2.0)))
            candidates.append(
                {
                    "document_id": meta.get("document_id"),
                    "filename": meta.get("source", "Document.pdf"),
                    "page_number": page_num,
                    "chunk_index": meta.get("chunk_index", 0),
                    "content": text,
                    "vector_similarity": round(similarity, 4),
                }
            )

        if not candidates:
            return []

        # Second-stage reranking: lightweight lexical/cosine scorer in constrained prod, BGE CrossEncoder locally
        reranker = get_reranker()
        if reranker is None:
            candidates = lightweight_rerank_candidates(query, candidates)
            return candidates[:rerank_top_k]

        pairs = [(query, c["content"]) for c in candidates]
        scores = reranker.predict(pairs)
        for c, sc in zip(candidates, scores):
            c["rerank_score"] = round(float(sc), 4)

        candidates.sort(key=lambda x: x["rerank_score"], reverse=True)
        return candidates[:rerank_top_k]

    def delete_document_vectors(self, owner_id: str, document_id: str) -> int:
        """Deletes only the specified user's document vectors from ChromaDB."""
        col = self._get_collection()
        res = col.get(
            where={"$and": [{"owner_id": str(owner_id)}, {"document_id": str(document_id)}]},
            include=[],
        )
        ids = res.get("ids", [])
        if ids:
            col.delete(ids=ids)
        return len(ids)

    def delete_user_vectors(self, owner_id: str) -> int:
        """Deletes all vectors belonging to a user (e.g., on account deletion)."""
        col = self._get_collection()
        res = col.get(where={"owner_id": str(owner_id)}, include=[])
        ids = res.get("ids", [])
        if ids:
            col.delete(ids=ids)
        return len(ids)


vector_service = TenantVectorService()
