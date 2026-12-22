# evals/eval_retrieval.py

"""
Check RAG retrieval against questions with known answers (evals/retrieval_golden_set.yaml). No LLM.

Standard metrics:
- Recall@K: of all facts the questions need, how many are in the first K chunks?
- MRR@K: how high is the first correct chunk? Mean of 1/rank, so 1.0 = always first.
Custom metric:
- Score gap: do questions with an answer score higher than questions without one?
App checks (this project only):
- Does the fact survive the text cut (limits.max_text_per_result)?
- Does the fact reach the compliance prompt through the searches in configs.yaml?

Cost: one embedding call per question, far below one US cent.

Usage:
    python -m evals.eval_retrieval
"""

import json
import sys
from statistics import mean
from typing import Any

import yaml

from evals.common import newest_file
from src.configuration.config_loader import config_loader
from src.rag.vector_store import VectorStore, get_vector_store
from src.workflow.research.evidence_processor import EvidenceProcessor

QUESTIONS_FILE = "evals/retrieval_golden_set.yaml"
DOCUMENTS = {"Legal": "handbook", "Maharashtra": "maharashtra", "Food_Safety": "act"}  # start of file name -> short name
COMPARE_K = (2, 4, 6, 8)


def chunk_id(metadata: dict[str, Any]) -> str:
    """Build the short chunk name used in retrieval_golden_set.yaml.

    Example: chunk 112 of the Food Safety Act PDF becomes "act-112".
    """
    name = metadata["document_name"]
    short = next(short for start, short in DOCUMENTS.items() if name.startswith(start))
    return f"{short}-{metadata['chunk_index']}"


def clean(text: str) -> str:
    """Lowercase the text and turn line breaks into spaces, so phrases can be compared."""
    return " ".join(text.split()).lower()


def check_labels(questions: list[dict], store: VectorStore) -> None:
    """Check that every proof phrase is still in its labelled chunk in Qdrant.

    Chunk numbers can change when documents are ingested again. The script stops
    and lists the wrong labels, because scores from wrong labels mean nothing.
    """
    points, _ = store.client.scroll(store.collection_name, limit=10_000)
    stored = {chunk_id(point.payload["metadata"]): clean(point.payload["page_content"]) for point in points}
    wrong = [
        f"question {question['id']}: '{phrase}' is not in {chunk}"
        for question in questions for fact in question["facts"] for chunk, phrase in fact.items()
        if clean(phrase) not in stored.get(chunk, "")
    ]
    if wrong:
        sys.exit("Fix the labels first:\n" + "\n".join(wrong))


def search(store: VectorStore, question: str) -> list[dict]:
    """Return the 8 best chunks for a question, highest score first.

    The minimum score is switched off here, so questions without an answer also
    get a score. main() applies the app's minimum score afterwards.
    """
    chunks = store.search(question, top_k=max(COMPARE_K), score_threshold=-1.0)
    return [{**chunk, "id": chunk_id(chunk["metadata"])} for chunk in chunks]


def facts_found(facts: list[dict], chunks: list[dict]) -> list[dict]:
    """Return the facts that the search found. Used for Recall.

    A fact can be stated in several chunks; finding any one of them is enough.
    """
    ids = {chunk["id"] for chunk in chunks}
    return [fact for fact in facts if ids & fact.keys()]


def reciprocal_rank(facts: list[dict], chunks: list[dict]) -> float:
    """Score how high the first correct chunk is. Used for MRR.

    1st place = 1.0, 2nd = 0.5, 4th = 0.25, not found = 0.0.
    """
    for rank, chunk in enumerate(chunks, start=1):
        if facts_found(facts, [chunk]):
            return 1 / rank
    return 0.0


def survives_cut(fact: dict, chunks: list[dict]) -> bool:
    """Check if a found fact is still readable after the app shortens the chunk.

    Runs the app's own EvidenceProcessor, so the test always uses the real limit.
    """
    items = EvidenceProcessor().process("rag", "", [chunk for chunk in chunks if chunk["id"] in fact])
    return any(clean(phrase) in clean(item["content"]) for item in items for phrase in fact.values())


def reaches_prompt(fact: dict, evidence: list[dict]) -> bool:
    """Check if a fact is in the evidence saved for the compliance prompt.

    That evidence comes from the app's own searches in configs.yaml, not from
    the test questions.
    """
    return any(clean(fact.get(chunk_id(item["extra"]), "\0")) in clean(item["content"]) for item in evidence)


def main() -> None:
    """Check the labels, search every question, then print the misses and all scores."""
    with open(QUESTIONS_FILE, encoding="utf-8") as f:
        questions = yaml.safe_load(f)
    top_k = config_loader.get("rag_retrieval.top_k")
    threshold = config_loader.get("rag_retrieval.score_threshold")
    store = get_vector_store()
    check_labels(questions, store)

    print(f"RAG CHECK (no LLM) - app settings: top {top_k}, minimum score {threshold}\n")
    for question in questions:
        question["results"] = search(store, question["question"])
        question["kept"] = [chunk for chunk in question["results"] if chunk["score"] >= threshold]
    answerable = [question for question in questions if question["facts"]]
    unanswerable = [question for question in questions if not question["facts"]]

    for question in answerable:
        found = facts_found(question["facts"], question["kept"][:top_k])
        status = "OK  " if len(found) == len(question["facts"]) else "MISS"
        print(f"{status} {question['id']:>2}. {question['question']}  ({len(found)} of {len(question['facts'])} facts)")
        for fact in question["facts"]:
            if fact not in found:
                got = ", ".join(chunk["id"] for chunk in question["kept"][:top_k])
                print(f"         needed: {' or '.join(fact)}   got: {got or 'nothing'}")

    total = sum(len(question["facts"]) for question in answerable)
    print("\nSTANDARD METRICS")
    for k in sorted({*COMPARE_K, top_k}):
        found = sum(len(facts_found(question["facts"], question["kept"][:k])) for question in answerable)
        print(f"  Recall@{k}: {found / total:.2f}  ({found} of {total} facts){'   <- app setting' if k == top_k else ''}")
    mrr = mean(reciprocal_rank(question["facts"], question["kept"][:top_k]) for question in answerable)
    print(f"  MRR@{top_k}:    {mrr:.2f}")

    with_answer = [question["results"][0]["score"] for question in answerable]
    without_answer = [question["results"][0]["score"] for question in unanswerable]
    print("\nCUSTOM METRIC - best score per question")
    print(f"  With an answer:    average {mean(with_answer):.2f}, lowest {min(with_answer):.2f}")
    print(f"  Without an answer: average {mean(without_answer):.2f}, highest {max(without_answer):.2f}")
    print(f"  Score gap: {mean(with_answer) - mean(without_answer):.2f}")
    print(f"  Wrongly dropped by the minimum score: {sum(s < threshold for s in with_answer)} of {len(with_answer)}")
    print(f"  Wrongly kept (no answer exists):      {sum(s >= threshold for s in without_answer)} of {len(without_answer)}")

    survived = sum(
        survives_cut(fact, question["kept"][:top_k])
        for question in answerable for fact in facts_found(question["facts"], question["kept"][:top_k])
    )
    found = sum(len(facts_found(question["facts"], question["kept"][:top_k])) for question in answerable)
    path = newest_file("processed_evidence", "research_results_*.json")
    with open(path, encoding="utf-8") as f:
        evidence = json.load(f)["results"]["compliance_requirements"]["evidence"]
    evidence = evidence[: config_loader.get("limits.max_tool_results_per_section")]
    reached = sum(reaches_prompt(fact, evidence) for question in answerable for fact in question["facts"])
    print("\nAPP CHECKS")
    print(f"  Facts found that survive the {config_loader.get('limits.max_text_per_result')}-character cut: {survived} of {found}")
    print(f"  Facts that reached the compliance prompt: {reached} of {total}  ({path})")


if __name__ == "__main__":
    main()
