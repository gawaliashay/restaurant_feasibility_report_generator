"""
Registry of available research tools.
"""

from src.tools.tavily_search import tavily_search
from src.tools.google_local import google_local
from src.tools.google_trends import google_trends
from src.tools.rag_search import rag_search


TOOLS = {
    "tavily_search": tavily_search,
    "google_local": google_local,
    "google_trends": google_trends,
    "rag": rag_search,
}