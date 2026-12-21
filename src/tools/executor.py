# src/tools/executor.py

"""
Validate and run a registered research tool.

A tool returns its results or raises an error. run_tool turns both into one standard answer.
"""

from typing import Any

from src.tools.registry import TOOLS
from src.logging_exception.logger import logger


def run_tool(tool_name: str, params: dict[str, Any]) -> dict[str, Any]:
    logger.info("Executing tool", tool=tool_name)

    tool = TOOLS.get(tool_name)
    if tool is None:
        return _failed(tool_name, f"Unknown tool: {tool_name}")

    if error := _validate_params(tool_name, params):
        return _failed(tool_name, error)

    try:
        data = tool(**params)
    except Exception as exc:
        logger.exception("Tool execution failed", tool=tool_name)
        return _failed(tool_name, str(exc))

    logger.info("Tool executed successfully", tool=tool_name)
    return {"tool": tool_name, "status": "success", "data": data, "error": None}


def _failed(tool_name: str, error: str) -> dict[str, Any]:
    return {"tool": tool_name, "status": "failed", "data": [], "error": error}


def _validate_params(tool_name: str, params: dict[str, Any]) -> str | None:
    query = params.get("query")
    if not isinstance(query, str) or not query.strip():
        return "Missing required parameter: 'query'"
    if tool_name == "google_local":
        location = params.get("location")
        if not isinstance(location, str) or not location.strip():
            return "Missing required parameter: 'location'"
    return None
