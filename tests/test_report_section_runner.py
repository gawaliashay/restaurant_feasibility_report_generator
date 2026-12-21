"""
Unit tests for ReportSectionRunner.
"""

import os

import pytest
from unittest.mock import patch, MagicMock

from src.workflow.report.report_section_runner import ReportSectionRunner
from src.graph_states.workflow_states import WorkflowState


class TestReportSectionRunner:
    """Test ReportSectionRunner functionality."""

    def test_runner_creates_instance(self):
        """Test that ReportSectionRunner can be instantiated."""
        runner = ReportSectionRunner()
        assert runner is not None
        assert hasattr(runner, "run")

    @patch("src.workflow.report.report_section_runner.config_loader")
    def test_run_unknown_section(self, mock_config):
        """Test running unknown section returns failure."""
        mock_config.get.return_value = {}
        runner = ReportSectionRunner()
        state: WorkflowState = {
            "restaurant_concept": "Test",
            "investment": "₹500,000",
            "target_demographic": "Professionals",
            "special_note": "",
            "society": "",
            "local_area": "",
            "city": "",
            "state": "",
            "country": "",
            "pincode": "",
            "research_results": {},
            "section_reports": {},
            "errors": [],
        }
        result = runner.run("unknown_section", state)
        assert result["status"] == "failed"

    @patch("src.workflow.report.report_section_runner.config_loader")
    def test_run_section_not_enabled(self, mock_config):
        """Test running disabled section returns skipped."""
        mock_config.get.return_value = {
            "test_section": {"enabled": False, "prompt": "test_prompt"}
        }
        runner = ReportSectionRunner()
        state: WorkflowState = {
            "restaurant_concept": "Test",
            "investment": "₹500,000",
            "target_demographic": "Professionals",
            "special_note": "",
            "society": "",
            "local_area": "",
            "city": "",
            "state": "",
            "country": "",
            "pincode": "",
            "research_results": {},
            "section_reports": {},
            "errors": [],
        }
        result = runner.run("test_section", state)
        assert result["status"] == "skipped"

    @patch("src.workflow.report.report_section_runner.config_loader")
    def test_run_section_no_prompt(self, mock_config):
        """Test running section with no prompt returns failure."""
        mock_config.get.return_value = {"test_section": {"enabled": True}}
        runner = ReportSectionRunner()
        state: WorkflowState = {
            "restaurant_concept": "Test",
            "investment": "₹500,000",
            "target_demographic": "Professionals",
            "special_note": "",
            "society": "",
            "local_area": "",
            "city": "",
            "state": "",
            "country": "",
            "pincode": "",
            "research_results": {},
            "section_reports": {},
            "errors": [],
        }
        result = runner.run("test_section", state)
        assert result["status"] == "failed"
        assert "No prompt" in result["error"]

    @patch("src.workflow.report.report_section_runner.config_loader")
    def test_run_section_without_evidence_skips_llm(self, mock_config):
        """A section whose research has no evidence fails without calling the LLM."""
        mock_config.get.return_value = {
            "test_section": {"prompt": "market_report_prompt", "research_section": "market_analysis"}
        }
        runner = ReportSectionRunner()
        runner.llm = MagicMock()
        state: WorkflowState = {
            "restaurant_concept": "Test",
            "investment": "₹500,000",
            "target_demographic": "Professionals",
            "special_note": "",
            "society": "",
            "local_area": "",
            "city": "",
            "state": "",
            "country": "",
            "pincode": "",
            "research_results": {"market_analysis": {"status": "failed", "evidence": []}},
            "section_reports": {},
            "errors": [],
        }
        result = runner.run("test_section", state)
        assert result["status"] == "failed"
        assert result["error"] == "No research evidence"
        runner.llm.invoke.assert_not_called()

    @patch("src.workflow.report.report_section_runner.config_loader")
    def test_summary_section_without_section_reports_skips_llm(self, mock_config):
        """Risk/strategy fail without calling the LLM when no evidence section succeeded."""
        mock_config.get.return_value = {
            "market_report": {"prompt": "market_report_prompt", "research_section": "market_analysis"},
            "risk_assessment": {"prompt": "risk_assessment_prompt", "research_section": None},
        }
        runner = ReportSectionRunner()
        runner.llm = MagicMock()
        state: WorkflowState = {
            "restaurant_concept": "Test",
            "investment": "₹500,000",
            "target_demographic": "Professionals",
            "special_note": "",
            "society": "",
            "local_area": "",
            "city": "",
            "state": "",
            "country": "",
            "pincode": "",
            "research_results": {},
            "section_reports": {"market_report": {"status": "failed", "error": "No research evidence"}},
            "errors": [],
        }
        result = runner.run("risk_assessment", state)
        assert result["status"] == "failed"
        assert result["error"] == "No section reports"
        runner.llm.invoke.assert_not_called()


    @patch("src.workflow.report.report_section_runner.prompts_loader")
    @patch("src.workflow.report.report_section_runner.config_loader")
    def test_build_prompt_single_section(self, mock_config, mock_prompts):
        """Test building prompt for single section."""
        mock_prompts.get_prompt.return_value = "Template: {section_insights}"
        mock_config.get.side_effect = lambda key, default=None: {
            "limits": {
                "max_tool_results_per_section": 10,
                "max_text_per_result": 300,
            },
            "report.sections": {
                "market_report": {"prompt": "market_analysis_prompt"}
            },
        }.get(key, default)

        runner = ReportSectionRunner()
        state: WorkflowState = {
            "restaurant_concept": "Test",
            "investment": "₹500,000",
            "target_demographic": "Professionals",
            "special_note": "",
            "society": "",
            "local_area": "Test Area",
            "city": "Test City",
            "state": "Test State",
            "country": "Test Country",
            "pincode": "",
            "research_results": {
                "market_analysis": {
                    "evidence": [{"content": "Test evidence", "source": "Test"}]
                }
            },
            "section_reports": {},
            "errors": [],
        }
        prompt, sources = runner._build_prompt(
            {
                "prompt": "market_analysis_prompt",
                "research_section": "market_analysis",
            },
            state,
        )
        assert isinstance(prompt, str)
        assert isinstance(sources, list)

    @patch("src.workflow.report.report_section_runner.prompts_loader")
    @patch("src.workflow.report.report_section_runner.config_loader")
    def test_build_prompt_cross_section(self, mock_config, mock_prompts):
        """Strategy reads every section it depends on, in full, including the risk report."""
        mock_prompts.get_prompt.return_value = "Template: {section_insights}"
        mock_config.get.side_effect = lambda key, default=None: {
            "report.sections": {
                "market_report": {"title": "Market", "research_section": "market_analysis"},
                "risk_assessment": {"title": "Risk", "research_section": None},
            },
        }.get(key, default)

        runner = ReportSectionRunner()
        state: WorkflowState = {
            "restaurant_concept": "Test",
            "investment": "₹500,000",
            "target_demographic": "Professionals",
            "special_note": "",
            "society": "",
            "local_area": "Test Area",
            "city": "Test City",
            "state": "Test State",
            "country": "Test Country",
            "pincode": "",
            "research_results": {},
            "section_reports": {
                "market_report": {
                    "status": "success",
                    "report": "Long market text. " * 100 + "Last market fact.",
                    "sources": ["a.com", "b.com"],
                },
                "risk_assessment": {
                    "status": "success",
                    "report": "Low budget risk.",
                    "sources": ["b.com"],
                },
            },
            "errors": [],
        }
        prompt, sources = runner._build_prompt(
            {
                "prompt": "strategic_recommendations_prompt",
                "research_section": None,
                "dependencies": ["market_report", "risk_assessment"],
            },
            state,
        )
        assert "Last market fact." in prompt
        assert "## Risk\nLow budget risk." in prompt
        assert sources == ["a.com", "b.com"]

    def test_format_evidence_empty(self):
        """Test formatting empty evidence."""
        runner = ReportSectionRunner()
        result = runner._format_evidence([])
        assert result == "No evidence available."

    def test_format_evidence_with_items(self):
        """Test formatting evidence items."""
        runner = ReportSectionRunner()
        evidence = [
            {
                "tool": "test_tool",
                "source": "Test Source",
                "title": "Test Title",
                "content": "Test content",
                "extra": {"rating": 4.5},
            }
        ]
        result = runner._format_evidence(evidence)
        assert "Source: Test Source" in result
        assert "Title: Test Title" in result
        assert "Test content" in result

    def test_get_text_from_response(self):
        """Test extracting text from LLM response."""
        runner = ReportSectionRunner()

        # Test with string response
        result = runner._get_text("Test response")
        assert result == "Test response"

        # Test with object containing content
        class MockResponse:
            content = "Test content"

        result = runner._get_text(MockResponse())
        assert result == "Test content"

        # Test with object containing string content
        result = runner._get_text("")
        assert result == ""

def _competitive_state(evidence):
    return {
        "restaurant_concept": "multi cuisine restaurant", "investment": "", "target_demographic": "",
        "special_note": "", "society": "", "local_area": "Kothrud", "city": "Pune",
        "state": "Maharashtra", "country": "India", "pincode": "",
        "research_results": {"competitive_analysis": {"evidence": evidence}},
        "section_reports": {}, "errors": [],
    }


def _competitive_config(competitor_table):
    section = {"prompt": "competitive_analysis_prompt", "research_section": "competitive_analysis"}
    if competitor_table:
        section["competitor_table"] = True
    return lambda key, default=None: {
        "report.sections": {"competitive_report": section},
        "limits": {"max_tool_results_per_section": 10},
    }.get(key, default)


SAANDAN = {"tool": "google_local", "title": "Saandan", "content": "Saandan", "extra": {
    "type": "Restaurant", "rating": 4.0, "reviews": 1770,
    "price": "₹400–600", "service_options": "dine-in, takeout"}}


class TestCompetitorTable:
    """The competitor table is built in code; the LLM only writes the commentary."""

    @patch("src.workflow.report.report_section_runner.prompts_loader")
    @patch("src.workflow.report.report_section_runner.config_loader")
    def test_table_is_given_to_llm_and_shown_first(self, mock_config, mock_prompts):
        mock_config.get.side_effect = _competitive_config(competitor_table=True)
        mock_prompts.get_prompt.side_effect = lambda group, name, default="": (
            "Table: {competitor_table}\nInsights: {section_insights}"
            if name == "competitive_analysis_prompt" else default
        )
        runner = ReportSectionRunner()
        runner.llm = MagicMock()
        runner.llm.invoke.return_value = MagicMock(content="## Competitor Landscape\nOne strong rival.")
        amber = {**SAANDAN, "title": "Amber", "content": "Amber", "extra": {**SAANDAN["extra"], "reviews": 19}}

        result = runner.run("competitive_report", _competitive_state([SAANDAN, amber]))

        assert result["status"] == "success"
        assert result["report"].startswith("## Competitor Table\nEstablished competitors")
        assert "| Name | Type | Rating |" in result["report"]
        assert "| Saandan | Restaurant | 4.0 | 1,770 |" in result["report"]
        assert result["report"].endswith("## Competitor Landscape\nOne strong rival.")
        assert "| Saandan |" in runner.llm.invoke.call_args.args[0]  # LLM sees the same table
        assert "Amber" not in runner.llm.invoke.call_args.args[0]  # places outside the table never reach the LLM
        assert result["prompt"] == runner.llm.invoke.call_args.args[0]  # saved prompt = what the LLM received

    @patch("src.workflow.report.report_section_runner.prompts_loader")
    @patch("src.workflow.report.report_section_runner.config_loader")
    def test_sections_without_the_flag_are_unchanged(self, mock_config, mock_prompts):
        mock_config.get.side_effect = _competitive_config(competitor_table=False)
        mock_prompts.get_prompt.side_effect = lambda group, name, default="": (
            "Insights: {section_insights}" if name == "competitive_analysis_prompt" else default
        )
        runner = ReportSectionRunner()
        runner.llm = MagicMock()
        runner.llm.invoke.return_value = MagicMock(content="## Competitor Landscape\nText.")

        result = runner.run("competitive_report", _competitive_state([SAANDAN]))

        assert result["report"] == "## Competitor Landscape\nText."
