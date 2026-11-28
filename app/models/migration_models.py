from pydantic import BaseModel, Field
from enum import StrEnum
from typing import List

from app.schemas.migration import Severity, ValidationIssue

class MigrationStatus(StrEnum):
    COMPLETED="completed"
    COMPLETED_WITH_ISSUES="completed with issues"

class KnowledgeCategory(StrEnum):
    """Knowledge base documents. Each value is the file stem of a document."""

    FUNCTIONS = "oracle_functions"
    DATA_TYPES = "data_type_mapping"
    EXCEPTIONS = "exception_handling"
    CURSORS = "cursor_migration"
    PROCEDURES = "procedure_migration"
    BEST_PRACTICES = "migration_best_practices"

class DetectedConstruct(BaseModel):
    name: str
    category: KnowledgeCategory
    description: str
    occurrences: int
    postgres_incompatible: bool
    needs_manual_review: bool=True

class ValidationReport(BaseModel):
    checks_performed: list[str] = Field(default_factory=list)
    issues: list[ValidationIssue] = Field(default_factory=list)

    @property
    def errors(self) -> list[ValidationIssue]:
        return [i for i in self.issues if i.severity is Severity.ERROR]

    @computed_field  # type: ignore[prop-decorator]
    @property
    def passed(self) -> bool:
        return not self.errors


class Transformation(BaseModel):
    original: str
    replacement: str
    explanation: str

class KnowledgeReference(BaseModel):
    source: str
    section: str
    content: str
    score: float


class MigrationRequest(BaseModel):
    sql_query:str

class MigrationResponse(BaseModel):
    status:MigrationStatus
    oracle_query:str
    postgres_query:str
    detected_constructs:List[DetectedConstruct]
    transformations: list[Transformation]
    knowledge_references: list[KnowledgeReference]
    validation: ValidationReport
    manual_review_required: bool
    warnings: list[str]
    suggested_tests: list[str]
    attempts: int
    
    
    