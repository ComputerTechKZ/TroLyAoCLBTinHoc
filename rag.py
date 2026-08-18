"""
Module RAG (Retrieval-Augmented Generation) don gian cho du kien noi bo CLB Tin hoc.

Cach hoat dong:
1. Doc tung dong du kien trong knowledge/club_info.txt (moi dong la 1 "chunk").
2. Embed tung dong bang Gemini embedding model, luu cache ra file JSON
   (knowledge/.embeddings_cache.json) de khong phai goi API embedding lai
   moi lan mo chuong trinh - chi embed lai khi noi dung file thay doi.
3. Khi co cau hoi, embed cau hoi roi so sanh cosine similarity voi tat ca
   chunk da luu, tra ve top-k chunk lien quan nhat (kem diem similarity
   de loc bo nhung chunk qua khong lien quan).
"""

import os
import json
import hashlib
import numpy as np
from google import genai
from google.genai import types

KNOWLEDGE_FILE = os.path.join(os.path.dirname(__file__), "knowledge", "club_info.txt")
CACHE_FILE = os.path.join(os.path.dirname(__file__), "knowledge", ".embeddings_cache.json")
EMBEDDING_MODEL = "gemini-embedding-001"

# Nguong similarity toi thieu de coi 1 chunk la "lien quan" - duoi nguong nay
# se khong dua vao ngu canh, tranh nhet du kien khong lien quan lam AI hieu lam.
SIMILARITY_THRESHOLD = 0.5


def _load_chunks():
    """Doc cac dong du kien tu file, bo qua dong trong va dong comment (#)."""
    if not os.path.exists(KNOWLEDGE_FILE):
        return []
    chunks = []
    with open(KNOWLEDGE_FILE, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#"):
                chunks.append(line)
    return chunks


def _hash_chunks(chunks):
    """Tao 1 chu ky (hash) dai dien cho toan bo noi dung, de biet khi nao
    can embed lai (khi user sua file club_info.txt)."""
    joined = "\n".join(chunks)
    return hashlib.sha256(joined.encode("utf-8")).hexdigest()


def _embed_texts(client, texts, task_type):
    """Goi Gemini embedding API cho 1 danh sach text, tra ve list vector (list[float])."""
    result = client.models.embed_content(
        model=EMBEDDING_MODEL,
        contents=texts,
        config=types.EmbedContentConfig(task_type=task_type),
    )
    return [e.values for e in result.embeddings]


def _build_or_load_index(client):
    """Tra ve (chunks, embeddings_matrix). Dung cache neu noi dung file
    khong doi, nguoc lai embed lai va ghi cache moi."""
    chunks = _load_chunks()
    if not chunks:
        return [], None

    current_hash = _hash_chunks(chunks)

    if os.path.exists(CACHE_FILE):
        try:
            with open(CACHE_FILE, "r", encoding="utf-8") as f:
                cache = json.load(f)
            if cache.get("hash") == current_hash:
                return chunks, np.array(cache["embeddings"], dtype=np.float32)
        except (json.JSONDecodeError, KeyError, ValueError):
            pass  # cache hong hoac sai dinh dang -> embed lai tu dau

    # Chua co cache hop le -> embed toan bo va luu lai
    embeddings = _embed_texts(client, chunks, task_type="RETRIEVAL_DOCUMENT")
    with open(CACHE_FILE, "w", encoding="utf-8") as f:
        json.dump({"hash": current_hash, "embeddings": embeddings}, f)
    return chunks, np.array(embeddings, dtype=np.float32)


def retrieve(client, query, top_k=3):
    """Tra ve list cac dong du kien lien quan nhat toi cau hoi (co the rong
    neu khong co dong nao du lien quan, hoac chua co file du kien)."""
    chunks, matrix = _build_or_load_index(client)
    if not chunks or matrix is None:
        return []

    query_vec = np.array(_embed_texts(client, [query], task_type="RETRIEVAL_QUERY")[0], dtype=np.float32)

    # cosine similarity giua query_vec va tung hang cua matrix
    matrix_norm = matrix / (np.linalg.norm(matrix, axis=1, keepdims=True) + 1e-8)
    query_norm = query_vec / (np.linalg.norm(query_vec) + 1e-8)
    scores = matrix_norm @ query_norm

    ranked_idx = np.argsort(scores)[::-1][:top_k]
    results = [chunks[i] for i in ranked_idx if scores[i] >= SIMILARITY_THRESHOLD]
    return results
