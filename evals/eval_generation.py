# evals/eval_generation.py

"""
Grade each report section with an LLM judge (DeepEval). Risk and strategy are graded
against their prompt too, which holds the section reports they were written from.

- Faithfulness (DeepEval default): does any claim contradict the prompt the writer LLM received?
- Groundedness (G-Eval): is every claim actually stated in that prompt? Stricter than Faithfulness.
- Answer relevancy: does the section answer its task?

Paid: a few judge calls per section. Needs a report JSON saved with section prompts.

Usage:
    python -m evals.eval_generation                  # newest report
    python -m evals.eval_generation REPORT.json
"""

import json
import os
import sys

os.environ.setdefault("DEEPEVAL_TELEMETRY_OPT_OUT", "YES")  # send no usage data to DeepEval
os.environ.setdefault("DEEPEVAL_PER_ATTEMPT_TIMEOUT_SECONDS_OVERRIDE", "300")  # long prompts need slow judge calls

from deepeval import evaluate
from deepeval.evaluate import ErrorConfig
from deepeval.metrics import AnswerRelevancyMetric, FaithfulnessMetric, GEval
from deepeval.models import OpenAIModel
from deepeval.test_case import LLMTestCase, SingleTurnParams

from evals.common import newest_file
from src.configuration.config_loader import config_loader  # also loads OPENAI_API_KEY from .env

# Stronger than the writer (gpt-4o-mini), so it does not grade its own work. The token cap stops
# a looping answer early and cheaply instead of running to 32k tokens.
# gpt-4.1 looped on DeepEval's verdict step (endless tabs), gpt-4o did not.
JUDGE_MODEL = OpenAIModel(model="gpt-4o", generation_kwargs={"max_tokens": 4096})
THRESHOLD = 0.8


def groundedness() -> GEval:
    """Strict check: every claim must be stated in the full prompt the writer received."""
    return GEval(
        name="Groundedness",
        evaluation_steps=[
            "List the factual claims in the actual output: numbers, names, dates and market facts.",
            "Check each claim against the retrieval context: the full prompt the writer received, "
            "including the owner's inputs and the data.",
            "A claim is supported only if the context states it. A claim that changes what a number "
            "means is unsupported.",
            "Give a high score only if nearly all claims are supported, and name each unsupported claim.",
        ],
        evaluation_params=[SingleTurnParams.ACTUAL_OUTPUT, SingleTurnParams.RETRIEVAL_CONTEXT],
        threshold=THRESHOLD,
        model=JUDGE_MODEL,
    )


def main(path: str) -> None:
    with open(path, encoding="utf-8") as f:
        saved = json.load(f)
    if "sections" not in saved:
        sys.exit(f"{path} has no saved sections (made before section prompts were saved).")

    print(f"SECTION CHECK (AI judge: {JUDGE_MODEL.get_model_name()}, pass mark {THRESHOLD})")
    print(f"Report checked: {path}\n")
    sections = saved["sections"]
    test_cases = [
        LLMTestCase(
            input=f"{config['title']} for a {saved['concept']} in {saved['location']}",
            actual_output=sections[name]["report"],
            retrieval_context=[sections[name]["prompt"]],
        )
        for name, config in config_loader.get("report.sections", {}).items()
        if sections.get(name, {}).get("status") == "success"
    ]
    metrics = [
        # long prompts made the judge list facts past its 4,096-token cap (ERROR); 50 is plenty for a section
        FaithfulnessMetric(threshold=THRESHOLD, model=JUDGE_MODEL, truths_extraction_limit=50),
        groundedness(),
        AnswerRelevancyMetric(threshold=THRESHOLD, model=JUDGE_MODEL),
    ]
    # A judge error (such as an answer cut off at max_tokens) marks that one metric as failed instead of stopping the run
    evaluate(test_cases, metrics, error_config=ErrorConfig(ignore_errors=True))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else newest_file("reports", "report_*.json"))
