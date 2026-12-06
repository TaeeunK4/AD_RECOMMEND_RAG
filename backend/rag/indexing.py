"""색인 만들기와 분류 평가.

- 광고명 색인: 학습용(train) 광고명과 분류 가이드 항목. 평가용(test) 광고는 색인에 없어야 정확도가 공정하다.
  정리한 이름이 같은 광고는 하나만 넣는다. 같은 아이템의 변형이 이웃을 모두 차지하면 투표가 한쪽으로 쏠린다.
- 분석 문서 색인: 학습 결과로 만든 문서 전부.
- 평가: 평가용 광고로 방법별 정확도와 macro F1을 잰다. LLM 키가 없으면 검색 투표만 잰다.
"""

from sklearn.metrics import accuracy_score, classification_report, f1_score

from ads.models import ALL_INDUSTRIES, Ad, ClassifierEval, ReportDoc
from ads.pipeline.reports import classifier_doc
from rag import classifier, guide, llm, store
from rag.embedder import get_embedder
from rag.text import clean_name

MAX_LLM_ZERO = 200                 # LLM 단독 비교는 호출 수가 많아 표본만


def index_ad_names() -> int:
    ads, seen = [], set()
    for a in Ad.objects.filter(split="train").order_by("key").values("key", "name", "industry"):
        cleaned = clean_name(a["name"])
        if cleaned not in seen:
            seen.add(cleaned)
            ads.append(a)
    terms = guide.entries()
    texts = [clean_name(a["name"]) for a in ads] + [t for t, _ in terms]
    ids = [str(a["key"]) for a in ads] + [f"guide-{i}" for i in range(len(terms))]
    metas = ([{"name": a["name"], "industry": a["industry"], "source": "ad"} for a in ads]
             + [{"name": f"분류 가이드: {t}", "industry": ind, "source": "guide"} for t, ind in terms])
    return store.rebuild(store.AD_NAMES, ids, get_embedder().queries(texts), texts, metas)


def index_report_docs() -> int:
    docs = list(ReportDoc.objects.all())
    return store.rebuild(store.REPORT_DOCS, [d.doc_id for d in docs],
                         get_embedder().passages([f"{d.title}. {d.body}" for d in docs]),
                         [d.body for d in docs], [{"title": d.title, "kind": d.kind} for d in docs])


def _score(method: str, names: list[str], truth: list[str], pred: list[str]) -> dict:
    report = classification_report(truth, pred, labels=ALL_INDUSTRIES, output_dict=True, zero_division=0)
    mistakes = [{"name": n, "truth": t, "pred": p} for n, t, p in zip(names, truth, pred) if t != p][:15]
    return {"method": method, "n": len(truth), "accuracy": accuracy_score(truth, pred),
            "macro_f1": f1_score(truth, pred, labels=ALL_INDUSTRIES, average="macro", zero_division=0),
            "per_class": {k: round(report[k]["f1-score"], 3) for k in ALL_INDUSTRIES},
            "mistakes": mistakes}


def evaluate(log=print) -> list[dict]:
    test = list(Ad.objects.filter(split="test").values_list("name", "industry"))
    names, truth = [n for n, _ in test], [t for _, t in test]
    results = [classifier.classify(n, use_llm=False) for n in names]
    evals = [_score("knn", names, truth, [r["industry"] for r in results])]

    if llm.enabled():
        hybrid = [classifier.classify(n, use_llm=True)["industry"] for n in names]
        evals.append(_score("llm_rag", names, truth, hybrid))
        sample = list(zip(names, truth))[:MAX_LLM_ZERO]
        zero = [classifier.classify_zero_shot(n) or "기타" for n, _ in sample]
        evals.append(_score("llm_zero", [n for n, _ in sample], [t for _, t in sample], zero))
    for e in evals:
        log(f"{e['method']}: 정확도 {e['accuracy']:.3f}, macro F1 {e['macro_f1']:.3f} (n={e['n']})")

    ClassifierEval.objects.all().delete()
    ClassifierEval.objects.bulk_create(ClassifierEval(**e) for e in evals)
    ReportDoc.objects.update_or_create(doc_id="classifier", defaults=classifier_doc(evals))
    return evals
