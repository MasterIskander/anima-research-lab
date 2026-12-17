from enum import StrEnum


class ProgrammeStatus(StrEnum):
    PREPARING = "preparing"
    ACTIVE = "active"
    PAUSED = "paused"
    COMPLETED = "completed"
    ARCHIVED = "archived"


class ProjectStatus(StrEnum):
    DRAFT = "draft"
    ACTIVE = "active"
    PAUSED = "paused"
    COMPLETED = "completed"
    ARCHIVED = "archived"


class QuestionStatus(StrEnum):
    OPEN = "open"
    INVESTIGATING = "investigating"
    ANSWERED = "answered"
    SUSPENDED = "suspended"
    ARCHIVED = "archived"


class QuestionPriority(StrEnum):
    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"


class HypothesisStatus(StrEnum):
    DRAFT = "draft"
    PROPOSED = "proposed"
    UNDER_REVIEW = "under_review"
    ARCHIVED = "archived"


class ClaimStatus(StrEnum):
    PROPOSED = "proposed"
    SUPPORTED = "supported"
    CHALLENGED = "challenged"
    MIXED = "mixed"
    UNRESOLVED = "unresolved"
    REJECTED = "rejected"


class EvidenceType(StrEnum):
    SOURCE_DOCUMENT = "source_document"
    RESEARCH_PAPER = "research_paper"
    DATASET = "dataset"
    EXPERIMENT = "experiment"
    OBSERVATION = "observation"
    MODEL_OUTPUT = "model_output"
    OTHER = "other"


class ClaimEvidenceRelation(StrEnum):
    SUPPORTS = "supports"
    CHALLENGES = "challenges"
    CONTEXTUALIZES = "contextualizes"
