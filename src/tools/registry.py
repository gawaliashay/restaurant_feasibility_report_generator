"""
Registry of available research tools.
"""

from langsmith import traceable

from src.tools.tavily_search import tavily_search
from src.tools.google_local import google_local
from src.tools.google_trends import google_trends
from src.tools.rag_search import rag_search

# Each tool is traced in LangSmith under its own name: time taken, inputs, output, errors.
trace = traceable(run_type="tool")

TOOLS = {
    "tavily_search": trace(tavily_search),
    "google_local": trace(google_local),
    "google_trends": trace(google_trends),
    "rag": trace(rag_search),
}
