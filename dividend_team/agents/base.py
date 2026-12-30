"""
Temettu Takimi - Taban Ajan Sinifi
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional

import logging

logger = logging.getLogger(__name__)


class DividendAgentStatus(str, Enum):
    IDLE = "IDLE"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    PENDING_APPROVAL = "PENDING_APPROVAL"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"


@dataclass
class DividendResult:
    agent_name: str
    timestamp: datetime
    status: DividendAgentStatus = DividendAgentStatus.COMPLETED
    data: Dict[str, Any] = field(default_factory=dict)
    summary: str = ""
    confidence: float = 0.0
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


class BaseDividendAgent:
    def __init__(self, name: str, use_mock_data: bool = True):
        self.name = name
        self.use_mock_data = use_mock_data
        self.status = DividendAgentStatus.IDLE
        self.last_result: Optional[DividendResult] = None
        self.history: List[DividendResult] = []
        logger.info("[Temettu Ajan Baslatildi] %s (mock=%s)", self.name, use_mock_data)

    def run(self, context: Optional[Dict[str, Any]] = None) -> DividendResult:
        self.status = DividendAgentStatus.RUNNING
        started_at = datetime.now()
        try:
            result = self._execute(context or {})
            result.status = DividendAgentStatus.COMPLETED
            self.status = DividendAgentStatus.COMPLETED
        except Exception as exc:  # noqa: BLE001
            logger.exception("[Temettu Ajan Hata] %s: %s", self.name, exc)
            result = DividendResult(
                agent_name=self.name,
                timestamp=started_at,
                status=DividendAgentStatus.FAILED,
                error=str(exc),
            )
            self.status = DividendAgentStatus.FAILED

        self.last_result = result
        self.history.append(result)
        return result

    def _execute(self, context: Dict[str, Any]) -> DividendResult:
        raise NotImplementedError

    def get_latest_summary(self) -> str:
        if self.last_result is None:
            return f"{self.name}: henuz calistirilmadi."
        return f"{self.name}: {self.last_result.summary} (guven: {self.last_result.confidence:.2f})"
