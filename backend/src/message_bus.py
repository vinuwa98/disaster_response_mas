"""FIPA-ACL Message Bus and formal ACLMessage dataclass."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from uuid import uuid4

from .ontology import ONTOLOGY_NAME, Performative


@dataclass
class ACLMessage:
    message_id: str
    timestamp: str
    tick: int
    performative: Performative
    sender: str
    receiver: str
    ontology: str
    conversation_id: str
    content: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "message_id": self.message_id,
            "timestamp": self.timestamp,
            "tick": self.tick,
            "performative": self.performative.value,
            "sender": self.sender,
            "receiver": self.receiver,
            "ontology": self.ontology,
            "conversation_id": self.conversation_id,
            "content": self.content,
        }


class MessageBus:
    """In-memory asynchronous FIPA-ACL message broker with immutable audit log."""

    def __init__(self) -> None:
        self._inboxes: Dict[str, List[ACLMessage]] = {}
        self._history: List[ACLMessage] = []
        self._counter: int = 0

    def register_agent(self, agent_name: str) -> None:
        self._inboxes.setdefault(agent_name, [])

    def send(
        self,
        *,
        tick: int,
        performative: Performative,
        sender: str,
        receiver: str,
        content: Dict[str, Any],
        conversation_id: Optional[str] = None,
        ontology: str = ONTOLOGY_NAME,
    ) -> ACLMessage:
        self._counter += 1
        message = ACLMessage(
            message_id=f"ACL-{self._counter:04d}",
            timestamp=datetime.now(timezone.utc).isoformat(timespec="seconds"),
            tick=tick,
            performative=performative,
            sender=sender,
            receiver=receiver,
            ontology=ontology,
            conversation_id=conversation_id or f"conv-{uuid4().hex[:8]}",
            content=content,
        )
        self._inboxes.setdefault(receiver, []).append(message)
        self._history.append(message)
        return message

    def receive_all(self, agent_name: str) -> List[ACLMessage]:
        inbox = self._inboxes.setdefault(agent_name, [])
        messages = list(inbox)
        inbox.clear()
        return messages

    def get_history(
        self,
        agent: Optional[str] = None,
        performative: Optional[str] = None,
    ) -> List[ACLMessage]:
        results = self._history
        if agent and agent != "ALL":
            results = [
                m for m in results if m.sender == agent or m.receiver == agent
            ]
        if performative and performative != "ALL":
            results = [
                m for m in results if m.performative.value == performative
            ]
        return list(results)

    def get_new_messages_since(self, index: int) -> List[ACLMessage]:
        return list(self._history[index:])

    def total_messages(self) -> int:
        return len(self._history)

    def reset(self) -> None:
        for inbox in self._inboxes.values():
            inbox.clear()
        self._history.clear()
        self._counter = 0
