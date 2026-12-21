# src/graph_states/workflow_states.py

"""
Workflow state for the restaurant market research pipeline.
"""

import operator
from typing import Annotated, Any, TypedDict


class WorkflowState(TypedDict, total=False):

    # Business Input
    restaurant_concept: str
    investment: str
    target_demographic: str
    special_note: str

    # Location
    local_area: str
    city: str
    state: str
    country: str

    # Research Evidence
    research_results: Annotated[dict[str, Any], operator.or_]

    # Section Reports
    section_reports: Annotated[dict[str, Any], operator.or_]

    # Export Paths
    export_paths: dict[str, Any]
