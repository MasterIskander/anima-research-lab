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
