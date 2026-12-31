from __future__ import annotations

from enum import Enum
from typing import Literal, Optional

from pydantic import BaseModel, Field


class RequirementParameter(str, Enum):
    DELIVERABLE_TYPE = "Deliverable / Project type"
    PAGES = "Pages"
    FEATURES = "Features"
    DESIGN_AND_STYLE = "Design and style"
    CONTENT_OWNERSHIP = "Content ownership"
    HOSTING_AND_DEPLOYMENT = "Hosting and deployment"
    DEADLINE = "Deadline"
    BUDGET = "Budget"
    APPROVAL_RESPONSIBILITY = "Approval responsibility"
    DEFINITION_OF_DONE = "Definition of done / Completion criteria"


ALL_PARAMETERS: list[RequirementParameter] = list(RequirementParameter)


class RequirementStatus(str, Enum):
    CONFIRMED = "Confirmed"
    UNCLEAR = "Unclear"
    MISSING = "Missing"


class PriorityLevel(str, Enum):
    HIGH = "High"
    MEDIUM = "Medium"
    LOW = "Low"


class LLMExtractedSubRequirement(BaseModel):
    id: str = ""
    title: str
    description: str = ""
    status: RequirementStatus
    supporting_quote: Optional[str] = None
    supporting_quotes: list[str] = Field(default_factory=list)
    ambiguity_reason: Optional[str] = None


class LLMExtractedRequirement(BaseModel):
    parameter: RequirementParameter
    extracted_requirement: str = ""
    status: RequirementStatus
    supporting_quote: Optional[str] = None
    supporting_quotes: list[str] = Field(default_factory=list)
    ambiguity_reason: Optional[str] = None
    is_relevant: bool = True
    sub_requirements: list[LLMExtractedSubRequirement] = Field(default_factory=list)


class LLMSuggestion(BaseModel):
    title: str
    description: str
    related_parameter: Optional[RequirementParameter] = None
    related_sub_requirement: Optional[str] = None
    reason: str


class LLMExtractionResult(BaseModel):
    project_summary: str
    requirements: list[LLMExtractedRequirement]
    unsupported_suggestions: list[LLMSuggestion] = Field(default_factory=list)
    contradictions: list[str] = Field(default_factory=list)


class EvidenceValidationResult(BaseModel):
    is_valid: bool
    matched_quote: Optional[str] = None
    reason: str


class ValidatedSubRequirement(BaseModel):
    id: str
    title: str
    description: str
    status: RequirementStatus
    supporting_quote: Optional[str] = None
    supporting_quotes: list[str] = Field(default_factory=list)
    evidence_verified: bool
    validation_note: str
    explanation: str


class SubRequirementSummary(BaseModel):
    confirmed: int = 0
    unclear: int = 0
    missing: int = 0


class ValidatedRequirement(BaseModel):
    parameter: RequirementParameter
    extracted_requirement: str
    status: RequirementStatus
    supporting_quote: Optional[str] = None
    supporting_quotes: list[str] = Field(default_factory=list)
    evidence_verified: bool
    validation_note: str
    explanation: str
    is_relevant: bool = True
    sub_requirements: list[ValidatedSubRequirement] = Field(default_factory=list)
    sub_summary: SubRequirementSummary = Field(default_factory=SubRequirementSummary)


class UnsupportedSuggestion(BaseModel):
    title: str
    description: str
    related_parameter: Optional[RequirementParameter] = None
    related_sub_requirement: Optional[str] = None
    reason: str
    label: str = "UNSUPPORTED AI SUGGESTION"


class ClarificationQuestion(BaseModel):
    id: str
    parameter: RequirementParameter
    question: str
    priority: PriorityLevel
    impact_areas: list[str]
    rationale: str


class ProjectBrief(BaseModel):
    project_overview: str
    confirmed_requirements: list[str]
    unclear_decisions: list[str]
    missing_information: list[str]
    questions_for_client: list[str]
    human_review_notice: str


class AnalyseRequest(BaseModel):
    client_request: str
    use_demo: bool = False


class GenerateQuestionsRequest(BaseModel):
    client_request: str = ""
    requirements: list[ValidatedRequirement]
    contradictions: list[str] = Field(default_factory=list)


class AnalyseResponse(BaseModel):
    mode: Literal["llm", "demo"]
    original_request: str
    project_summary: str
    summary_counts: dict[str, int]
    requirements: list[ValidatedRequirement]
    unsupported_suggestions: list[UnsupportedSuggestion]
    contradictions: list[str]
    clarification_questions: list[ClarificationQuestion]
    brief: ProjectBrief
    human_review_notice: str
