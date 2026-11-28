"""Export declarative Base and all 16 PostgreSQL SQLAlchemy models."""

from app.core.database import Base
from app.models.analysis import (
    Analysis,
    Comparison,
    DocumentationGap,
    ExtractedFeature,
    Recommendation,
    Report,
    SourceDocument,
)
from app.models.invention import Document, Invention
from app.models.m8 import (
    AdminActivityLog,
    LearningBookmark,
    LearningProgress,
    LearningTopic,
    SupportTicket,
    SupportTicketMessage,
)
from app.models.system import (
    AnalysisSourceRun,
    DataSource,
    InventionSearchRun,
    InventionSourceMatch,
    SystemLog,
)
from app.models.user import AuthRateLimitEvent, PasswordResetToken, RefreshToken, User

__all__ = [
    "Base",
    "User",
    "RefreshToken",
    "PasswordResetToken",
    "AuthRateLimitEvent",
    "Invention",
    "Document",
    "Analysis",
    "ExtractedFeature",
    "SourceDocument",
    "Comparison",
    "DocumentationGap",
    "Recommendation",
    "Report",
    "DataSource",
    "AnalysisSourceRun",
    "InventionSearchRun",
    "InventionSourceMatch",
    "SystemLog",
    "AdminActivityLog",
    "LearningTopic",
    "LearningProgress",
    "LearningBookmark",
    "SupportTicket",
    "SupportTicketMessage",
]
