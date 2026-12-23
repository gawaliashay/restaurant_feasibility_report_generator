# evals/eval_retrieval.py

"""
Grade RAG retrieval with an LLM judge (DeepEval) on questions with known answers
(evals/retrieval_golden_set.yaml).

- Contextual Precision: are the chunks that hold the answer ranked at the top?
- Contextual Recall: do the retrieved chunks contain every expected fact?
- Contextual Relevancy: how much of the retrieved text is about the question? A score only, not
  pass/fail: 4 large chunks per question keep it low by design.

Only questions with an answer are graded, because the metrics need an expected answer.
Chunks come from the app's own Retriever, so top_k and the minimum score come from configs.yaml.

Paid: a few judge calls per question, about $0.50 per run with gpt-4o.

Usage:
    python -m evals.eval_retrieval
"""

import os

import yaml

os.environ.setdefault("DEEPEVAL_TELEMETRY_OPT_OUT", "YES")  # send no usage data to DeepEval

from deepeval import evaluate
from deepeval.metrics import ContextualPrecisionMetric, ContextualRecallMetric, ContextualRelevancyMetric
from deepeval.models import OpenAIModel
from deepeval.test_case import LLMTestCase

from src.rag.retriever import get_retriever  # also loads OPENAI_API_KEY from .env

QUESTIONS_FILE = "evals/retrieval_golden_set.yaml"
JUDGE_MODEL = OpenAIModel(model="gpt-4o", generation_kwargs={"max_tokens": 4096})  # same judge as eval_generation
THRESHOLD = 0.7
RELEVANCY_THRESHOLD = 0.0  # score only, so it never decides pass/fail


def expected_answer(facts: list[dict]) -> str:
    """Join one proof phrase per fact into the answer the chunks should contain."""
    return ". ".join(next(iter(fact.values())) for fact in facts)


def main() -> None:
    """Retrieve chunks for every answerable question and grade them with DeepEval."""
    with open(QUESTIONS_FILE, encoding="utf-8") as f:
        questions = yaml.safe_load(f)
    retriever = get_retriever()

    test_cases = [
        LLMTestCase(
            input=question["question"],
            expected_output=expected_answer(question["facts"]),
            retrieval_context=[chunk.text for chunk in retriever.retrieve(question["question"])],
        )
        for question in questions if question["facts"]
    ]
    metrics = [
        ContextualPrecisionMetric(threshold=THRESHOLD, model=JUDGE_MODEL),
        ContextualRecallMetric(threshold=THRESHOLD, model=JUDGE_MODEL),
        ContextualRelevancyMetric(threshold=RELEVANCY_THRESHOLD, model=JUDGE_MODEL),
    ]
    evaluate(test_cases, metrics)


if __name__ == "__main__":
    main()
