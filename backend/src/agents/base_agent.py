"""Abstract base class for all cooperating agents in the MAS."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional

from ..message_bus import ACLMessage, MessageBus
from ..ontology import Performative


class BaseAgent(ABC):
    """Defines the standard perceive-decide-act lifecycle and ACL helpers."""

    def __init__(
        self,
        name: str,
        role: str,
        agent_type: str,
        bus: MessageBus,
    ) -> None:
        self.name = name
        self.role = role
        self.agent_type = agent_type
        self.bus = bus
        self.bus.register_agent(name)
        self.reasoning_log: List[Dict[str, Any]] = []

    def send_message(
        self,
        *,
        tick: int,
        performative: Performative,
        receiver: str,
        content: Dict[str, Any],
        conversation_id: Optional[str] = None,
    ) -> ACLMessage:
        return self.bus.send(
            tick=tick,
            performative=performative,
            sender=self.name,
            receiver=receiver,
            content=content,
            conversation_id=conversation_id,
        )

    def receive_messages(self) -> List[ACLMessage]:
        return self.bus.receive_all(self.name)

    def record_reasoning(
        self,
        *,
        tick: int,
        trace_type: str,
        summary: str,
        zone_id: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        self.reasoning_log.append(
            {
                "tick": tick,
                "agent_name": self.name,
                "trace_type": trace_type,
                "zone_id": zone_id,
                "summary": summary,
                "details": details or {},
            }
        )

    def reset_logs(self) -> None:
        self.reasoning_log.clear()

    @abstractmethod
    def perceive(self, context: Any) -> Any:
        """Perceive environment state or incoming ACL messages."""

    @abstractmethod
    def decide(self, percepts: Any) -> Any:
        """Apply symbolic, utility, or goal-based reasoning."""

    @abstractmethod
    def act(self, decisions: Any) -> Any:
        """Send ACL messages and/or execute actions."""
