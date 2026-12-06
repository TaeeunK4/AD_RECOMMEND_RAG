import pytest
from rest_framework.test import APIClient

from ads.models import ClassifierEval
from rag import classifier

pytestmark = pytest.mark.django_db


@pytest.fixture
def api():
    return APIClient()


def test_classify_uses_neighbors_as_evidence():
    res = classifier.classify("[정답입력] 블록 퍼즐 게임 맞추기", use_llm=False)
    assert res["cleaned"] == "블록 퍼즐 게임"
    assert res["industry"] == "게임" and res["method"] == "knn"
    assert len(res["neighbors"]) == classifier.K and 0 < res["confidence"] <= 1


def test_evaluation_recorded_without_llm():
    evals = list(ClassifierEval.objects.values_list("method", flat=True))
    assert evals == ["knn"]                                   # 키가 없으면 검색 투표만


def test_meta_and_recommend_api(api):
    meta = api.get("/api/meta").json()
    assert meta["ready"] and meta["llm_enabled"] is False
    res = api.post("/api/recommend", {"industry": "게임", "os_type": "IOS", "start_quarter": "1Q", "goal": "eff"},
                   format="json")
    assert res.status_code == 200 and res.json()["goal"] == "eff"


def test_invalid_input_has_common_error_shape(api):
    res = api.post("/api/recommend", {"industry": "우주"}, format="json")
    assert res.status_code == 400 and "error" in res.json()


def test_ask_without_llm_returns_documents_or_says_not_found(api):
    res = api.post("/api/ask", {"question": "재참여 유형은 왜 추천에 안 쓰나요?"}, format="json").json()
    assert res["method"] in ("retrieval", "none")
    assert "answer" in res


def test_insights_api(api):
    body = api.get("/api/insights").json()
    assert body["tests"] and body["clusters"] and body["classifier"]


def test_name_index_has_unique_names_and_guide_entries():
    from rag import guide, store
    docs = store.client().get_collection(store.AD_NAMES).get(include=["documents", "metadatas"])
    ad_texts = [d for d, m in zip(docs["documents"], docs["metadatas"]) if m["source"] == "ad"]
    assert len(ad_texts) == len(set(ad_texts))                # 같은 아이템 변형은 하나만
    assert sum(m["source"] == "guide" for m in docs["metadatas"]) == len(guide.entries())


def test_test_ads_never_in_index():
    from ads.models import Ad
    from rag import store
    ids = set(store.client().get_collection(store.AD_NAMES).get()["ids"])
    test_keys = {str(k) for k in Ad.objects.filter(split="test").values_list("key", flat=True)}
    assert not ids & test_keys
