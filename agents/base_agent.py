"""
Borsa Analizci Ajan Ordusu - Taban Ajan Sınıfı

Tüm özel ajanlar bu sınıfı miras alır. Her ajan:
- kendi görevini yürütür (run)
- bir AnalysisResult döndürür
- Chief Agent tarafından denetlenir
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional

import logging

logger = logging.getLogger(__name__)


class AgentStatus(str, Enum):
    IDLE = "IDLE"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


@dataclass
class AnalysisResult:
    """Bir ajanın analiz sonucu."""

    agent_name: str
    timestamp: datetime
    status: AgentStatus = AgentStatus.COMPLETED
    data: Dict[str, Any] = field(default_factory=dict)
    summary: str = ""
    confidence: float = 0.0  # 0.0 - 1.0
    error: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "agent_name": self.agent_name,
            "timestamp": self.timestamp.isoformat(),
            "status": self.status.value,
            "data": self.data,
            "summary": self.summary,
            "confidence": self.confidence,
            "error": self.error,
            "metadata": self.metadata,
        }


class BaseAgent:
    """Tüm analiz ajanlarının türediği taban sınıf."""

    def __init__(self, name: str, use_mock_data: bool = True):
        self.name = name
        self.use_mock_data = use_mock_data
        self.status = AgentStatus.IDLE
        self.last_result: Optional[AnalysisResult] = None
        self.history: List[AnalysisResult] = []
        logger.info("[Ajan Baslatildi] %s (mock_data=%s)", self.name, use_mock_data)

    def run(self, context: Optional[Dict[str, Any]] = None) -> AnalysisResult:
        """
        Ajanin ana is akisi. Alt siniflar bu metodu override eder.
        context: Chief Agent'den veya diger ajandan gelen bilgi.
        """
        self.status = AgentStatus.RUNNING
        started_at = datetime.now()
        try:
            result = self._execute(context)
            result.status = AgentStatus.COMPLETED
            self.status = AgentStatus.COMPLETED
        except Exception as exc:  # noqa: BLE001
            logger.exception("[Ajan Hatasi] %s: %s", self.name, exc)
            result = AnalysisResult(
                agent_name=self.name,
                timestamp=started_at,
                status=AgentStatus.FAILED,
                error=str(exc),
            )
            self.status = AgentStatus.FAILED

        self.last_result = result
        self.history.append(result)
        logger.info("[Ajan Tamamlandi] %s -> %s", self.name, result.summary)
        return result

    def _execute(self, context: Optional[Dict[str, Any]] = None) -> AnalysisResult:
        """Alt siniflar bu metodu gerceklestirir."""
        raise NotImplementedError(f"{self.name}._execute() uygulanmamis")

    def get_latest_summary(self) -> str:
        if self.last_result is None:
            return f"{self.name}: henuz calistirilmadi."
        return (
            f"{self.name}: {self.last_result.summary} "
            f"(guven: {self.last_result.confidence:.2f})"
        )
