from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional

from app.schemas.analysis import AnalysisMode, ChatMessage


class AIError(Exception):
    """Base error for AI provider failures."""


class AINotConfiguredError(AIError):
    """Raised when the AI API key or model is missing."""


class AIRateLimitError(AIError):
    """Raised when the AI provider returns a rate limit / quota error."""


class AIResponseValidationError(AIError):
    """Raised when the AI response is empty, invalid JSON, or fails schema validation."""


class AIProviderError(AIError):
    """Raised on network errors, timeouts, or upstream API failures."""


class AIProvider(ABC):
    """Abstract interface allowing additional AI providers to be added later."""

    @property
    @abstractmethod
    def provider_name(self) -> str:
        ...

    @property
    @abstractmethod
    def model_name(self) -> str:
        ...

    @abstractmethod
    def is_configured(self) -> bool:
        ...

    @abstractmethod
    def analyze_code(
        self,
        code: str,
        language: str,
        mode: AnalysisMode,
        filename: str = "untitled",
        description: Optional[str] = None,
        question: Optional[str] = None,
        static_findings: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        ...

    @abstractmethod
    def chat(
        self,
        message: str,
        code: Optional[str] = None,
        language: Optional[str] = None,
        analysis_summary: Optional[str] = None,
        findings: Optional[List[Dict[str, Any]]] = None,
        history: Optional[List[ChatMessage]] = None,
    ) -> str:
        ...
