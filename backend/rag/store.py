"""Chroma 벡터 저장소. 컬렉션 두 개: 광고명(분류 근거), 분석 문서(Q&A 근거)."""

from django.conf import settings

AD_NAMES = "ad_names"
REPORT_DOCS = "report_docs"
_client = None


def client():
    global _client
    if _client is None:
        import chromadb
        _client = chromadb.PersistentClient(path=str(settings.CHROMA_DIR))
    return _client


def reset_client(new=None) -> None:
    global _client
    _client = new


def rebuild(name: str, ids: list[str], embeddings: list[list[float]], documents: list[str],
            metadatas: list[dict]) -> int:
    """컬렉션을 지우고 새로 채운다 (코사인 거리)."""
    c = client()
    if name in [col.name for col in c.list_collections()]:
        c.delete_collection(name)
    col = c.create_collection(name, metadata={"hnsw:space": "cosine"})
    for i in range(0, len(ids), 500):
        col.add(ids=ids[i:i + 500], embeddings=embeddings[i:i + 500],
                documents=documents[i:i + 500], metadatas=metadatas[i:i + 500])
    return col.count()


def search(name: str, embedding: list[float], k: int) -> list[dict]:
    """[{id, document, metadata, similarity}] 가까운 순."""
    try:
        col = client().get_collection(name)
    except Exception:
        return []
    res = col.query(query_embeddings=[embedding], n_results=min(k, col.count()))
    return [{"id": i, "document": d, "metadata": m, "similarity": round(1 - dist, 4)}
            for i, d, m, dist in zip(res["ids"][0], res["documents"][0], res["metadatas"][0], res["distances"][0])]


def count(name: str) -> int:
    try:
        return client().get_collection(name).count()
    except Exception:
        return 0
