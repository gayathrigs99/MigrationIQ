"""Workflow nodes. Each node reads the state and returns a partial state update."""

from __future__ import annotations

import logging
from typing import Literal

from agent.state import MigrationState
from agent.tools import MigrationToolkit
from schemas.migration import (
    AnalysisResult,
    ConversionResult,
    MigrationResult,
    MigrationStatus,
    ValidationReport,
)
from services.sql_converter import ConversionRequest, CorrectionContext

ANALYZE = "analyze"
RETRIEVE = "retrieve"
CONVERT = "convert"
VALIDATE = "validate"
REPORT = "build_report"
logger = logging.getLogger(__name__)


class MigrationNodes:
    def __init__(self, toolkit: MigrationToolkit, max_correction_attempts: int) -> None:
        self._toolkit = toolkit
        self._max_corrections = max_correction_attempts

    def analyze(self, state: MigrationState) -> MigrationState:
        logger.info("LangGraph node=%s: analyzing Oracle SQL", ANALYZE)
        analysis = self._toolkit.analyzer.analyze(state["source_sql"])
        logger.info(
            "LangGraph node=%s: found %d constructs; procedural=%s",
            ANALYZE,
            len(analysis.constructs),
            analysis.is_procedural,
        )
        return {"analysis": analysis}

    def retrieve(self, state: MigrationState) -> MigrationState:
        logger.info(
            "LangGraph node=%s: retrieving context for %d constructs",
            RETRIEVE,
            len(state["analysis"].constructs),
        )
        references = self._toolkit.rag.retrieve_for_constructs(
            state["analysis"].constructs
        )
        logger.info(
            "LangGraph node=%s: retrieved %d references", RETRIEVE, len(references)
        )
        return {"references": references}

    def convert(self, state: MigrationState) -> MigrationState:
        attempt = state.get("attempts", 0) + 1
        logger.info("LangGraph node=%s: conversion attempt %d", CONVERT, attempt)
        request = ConversionRequest(
            source_sql=state["source_sql"],
            constructs=state["analysis"].constructs,
            references=state["references"],
            correction=_build_correction(state),
        )
        conversion = self._toolkit.converter.convert(request)
        logger.info(
            "LangGraph node=%s: produced %d transformations and %d uncertain conversions",
            CONVERT,
            len(conversion.transformations),
            len(conversion.uncertain_conversions),
        )
        return {"conversion": conversion, "attempts": attempt}

    def validate(self, state: MigrationState) -> MigrationState:
        report = self._toolkit.validator.validate(state["conversion"].converted_sql)
        logger.info(
            "LangGraph node=%s: passed=%s, issues=%d, errors=%d",
            VALIDATE,
            report.passed,
            len(report.issues),
            len(report.errors),
        )
        return {"validation": report}

    def route_after_validation(
        self, state: MigrationState
    ) -> Literal["convert", "build_report"]:
        corrections_used = state["attempts"] - 1
        if state["validation"].passed or corrections_used >= self._max_corrections:
            logger.info("LangGraph edge: %s -> %s", VALIDATE, REPORT)
            return REPORT
        logger.info("LangGraph edge: %s -> %s for correction", VALIDATE, CONVERT)
        return CONVERT

    def build_report(self, state: MigrationState) -> MigrationState:
        analysis, conversion, validation = (
            state["analysis"],
            state["conversion"],
            state["validation"],
        )
        result = MigrationResult(
            status=(
                MigrationStatus.COMPLETED
                if validation.passed
                else MigrationStatus.COMPLETED_WITH_ISSUES
            ),
            original_sql=state["source_sql"],
            converted_sql=conversion.converted_sql,
            detected_constructs=analysis.constructs,
            transformations=conversion.transformations,
            knowledge_references=state["references"],
            validation=validation,
            manual_review_required=_requires_manual_review(
                analysis, conversion, validation
            ),
            warnings=_collect_warnings(analysis, conversion),
            suggested_tests=conversion.suggested_tests,
            attempts=state["attempts"],
        )
        logger.info(
            "LangGraph node=%s: status=%s, attempts=%d, manual_review=%s",
            REPORT,
            result.status,
            result.attempts,
            result.manual_review_required,
        )
        return {"result": result}


def _build_correction(state: MigrationState) -> CorrectionContext | None:
    validation, conversion = state.get("validation"), state.get("conversion")
    if validation is None or conversion is None:
        return None
    return CorrectionContext(
        previous_sql=conversion.converted_sql, issues=validation.errors
    )


def _requires_manual_review(
    analysis: AnalysisResult, conversion: ConversionResult, validation: ValidationReport
) -> bool:
    return (
        not validation.passed
        or bool(conversion.uncertain_conversions)
        or any(construct.needs_manual_review for construct in analysis.constructs)
    )


def _collect_warnings(
    analysis: AnalysisResult, conversion: ConversionResult
) -> list[str]:
    warnings = list(conversion.uncertain_conversions)
    if analysis.parser_error:
        warnings.append(
            f"Source SQL could not be parsed by SQLGlot: {analysis.parser_error}"
        )
    return warnings
