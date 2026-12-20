"""Agent 3 — ResourceCoordinatorAgent (Goal-Based Planning & Negotiation Agent).

Manages the limited rescue resource inventory, responds to FIPA-ACL CFP messages
with PROPOSE (normal allocation or Reallocation Plan from P3/P2 to P1) or REFUSE
(standby queue), executes confirmed dispatches upon ACCEPT-PROPOSAL, updates the
environment state, and sends final INFORM (Dispatch Confirmed).
"""

from __future__ import annotations

from typing import Any, Dict, List, Set
from uuid import uuid4

from ..environment import DisasterEnvironment
from ..message_bus import MessageBus
from ..ontology import (
    AllocationPlan,
    Performative,
    PriorityTier,
    ResourceType,
    ResourceUnit,
    ZoneStatus,
    priority_rank,
)
from .base_agent import BaseAgent


class ResourceCoordinatorAgent(BaseAgent):
    """Goal-based planning and Contract Net negotiation agent."""

    def __init__(self, bus: MessageBus) -> None:
        super().__init__(
            name="ResourceCoordinatorAgent",
            role="Goal-Based Planning & Negotiation Agent (CNP Participant)",
            agent_type="Constraint Matching + Priority Reallocation",
            bus=bus,
        )
        self.resources: List[ResourceUnit] = []
        self.standby_queue: List[Dict[str, Any]] = []
        self._pending_plans: Dict[str, AllocationPlan] = {}
        self._tentatively_reserved: Set[str] = set()

    def load_resources(self, resources: List[ResourceUnit]) -> None:
        self.resources = resources
        self.standby_queue.clear()
        self._pending_plans.clear()
        self._tentatively_reserved.clear()
        self.reset_logs()

    def perceive(self, _context: Any = None):
        return self.receive_messages()

    def decide(self, percepts: Any) -> Any:
        return percepts

    def act(self, decisions: Any) -> Any:
        return decisions

    @staticmethod
    def calculate_eta_min(distance_km: float, road_blocked: bool) -> int:
        base_minutes = int(round((distance_km / 60.0) * 60.0))
        delay = 35 if road_blocked else 0
        return max(15, base_minutes + delay)

    def _find_available_unit(
        self, resource_type: ResourceType, already_picked: Set[str]
    ) -> ResourceUnit | None:
        for unit in self.resources:
            if (
                unit.resource_type == resource_type
                and unit.status == "AVAILABLE"
                and unit.unit_id not in self._tentatively_reserved
                and unit.unit_id not in already_picked
            ):
                return unit
        return None

    def _find_redeployable_unit(
        self,
        resource_type: ResourceType,
        requesting_zone_id: str,
        already_picked: Set[str],
    ) -> ResourceUnit | None:
        # Prefer preempting from P3 - Medium first, then P2 - High
        candidates = [
            u
            for u in self.resources
            if u.resource_type == resource_type
            and u.status == "DEPLOYED"
            and u.is_redeployable
            and u.assigned_zone_id != requesting_zone_id
            and u.unit_id not in self._tentatively_reserved
            and u.unit_id not in already_picked
            and priority_rank(u.assigned_zone_priority) in (1, 2)
        ]
        candidates.sort(key=lambda u: priority_rank(u.assigned_zone_priority))
        return candidates[0] if candidates else None

    def process_cfps(self, environment: DisasterEnvironment) -> None:
        """Respond to incoming CFP messages with PROPOSE or REFUSE."""
        tick = environment.tick
        self._tentatively_reserved.clear()
        messages = self.perceive()

        # Process CFPs in descending utility order to ensure fair priority access
        cfps = [m for m in messages if m.performative == Performative.CFP]
        cfps.sort(
            key=lambda m: float(m.content.get("utility_score", 0.0)), reverse=True
        )

        for msg in cfps:
            zone_id = msg.content["zone_id"]
            zone_name = msg.content["zone_name"]
            req_tier = PriorityTier(msg.content["priority_tier"])
            required_types = [
                ResourceType(r) for r in msg.content.get("required_resources", [])
            ]
            road_blocked = bool(msg.content.get("road_blocked", False))
            distance_km = float(msg.content.get("distance_km", 60.0))
            eta_min = self.calculate_eta_min(distance_km, road_blocked)

            picked_units: List[ResourceUnit] = []
            picked_ids: Set[str] = set()
            reallocated_from: Dict[str, Any] = {}
            missing_types: List[str] = []

            for rtype in required_types:
                # Skip if the zone already holds a unit of this exact type
                already_has = any(
                    u.assigned_zone_id == zone_id
                    and u.resource_type == rtype
                    and u.status == "DEPLOYED"
                    for u in self.resources
                )
                if already_has:
                    continue

                unit = self._find_available_unit(rtype, picked_ids)
                if unit:
                    picked_units.append(unit)
                    picked_ids.add(unit.unit_id)
                elif req_tier == PriorityTier.P1_CRITICAL:
                    redeploy_unit = self._find_redeployable_unit(
                        rtype, zone_id, picked_ids
                    )
                    if redeploy_unit:
                        picked_units.append(redeploy_unit)
                        picked_ids.add(redeploy_unit.unit_id)
                        reallocated_from[redeploy_unit.unit_id] = {
                            "from_zone_id": redeploy_unit.assigned_zone_id,
                            "from_zone_name": redeploy_unit.assigned_zone_name,
                            "previous_priority": (
                                redeploy_unit.assigned_zone_priority.value
                                if redeploy_unit.assigned_zone_priority
                                else None
                            ),
                            "resource_type": redeploy_unit.resource_type.value,
                        }
                    else:
                        missing_types.append(rtype.value)
                else:
                    missing_types.append(rtype.value)

            if picked_units:
                self._tentatively_reserved.update(picked_ids)
                is_reallocation = len(reallocated_from) > 0
                proposal_id = f"PROP-{tick}-{zone_id}-{uuid4().hex[:4].upper()}"

                parts = [
                    f"Matched {len(picked_units)} unit(s) ({', '.join(u.unit_id for u in picked_units)}) for {zone_name} ({req_tier.value}).",
                    f"ETA: {eta_min} min (distance {distance_km:.0f} km"
                    + (", +35 min road-blockage delay)." if road_blocked else ", roads open)."),
                ]
                if is_reallocation:
                    realloc_desc = "; ".join(
                        f"redeploy {uid} from {info['from_zone_name']} ({info['previous_priority']})"
                        for uid, info in reallocated_from.items()
                    )
                    parts.append(f"REALLOCATION PLAN: {realloc_desc}.")
                if missing_types:
                    parts.append(
                        f"Shortage note — unavailable types: {', '.join(missing_types)}."
                    )

                plan = AllocationPlan(
                    proposal_id=proposal_id,
                    conversation_id=msg.conversation_id,
                    zone_id=zone_id,
                    zone_name=zone_name,
                    proposed_unit_ids=[u.unit_id for u in picked_units],
                    proposed_resource_types=[u.resource_type.value for u in picked_units],
                    reallocated_from=reallocated_from,
                    is_reallocation=is_reallocation,
                    eta_min=eta_min,
                    reasoning=" ".join(parts),
                )
                self._pending_plans[proposal_id] = plan

                self.send_message(
                    tick=tick,
                    performative=Performative.PROPOSE,
                    receiver="PriorityAssessmentAgent",
                    conversation_id=msg.conversation_id,
                    content={
                        "type": "ALLOCATION_PROPOSAL",
                        "plan": plan.to_dict(),
                    },
                )
            else:
                reason = (
                    f"Resource exhaustion: no available or redeployable units for "
                    f"{', '.join(missing_types or [r.value for r in required_types])}. "
                    f"All matching units are deployed to equal or higher priority zones. "
                    f"Added {zone_name} to standby queue."
                )
                # Avoid duplicate standby entries for same zone
                self.standby_queue = [
                    item for item in self.standby_queue if item["zone_id"] != zone_id
                ]
                self.standby_queue.append(
                    {
                        "zone_id": zone_id,
                        "zone_name": zone_name,
                        "priority_tier": req_tier.value,
                        "utility_score": msg.content.get("utility_score", 0.0),
                        "missing_resources": missing_types
                        or [r.value for r in required_types],
                        "queued_tick": tick,
                    }
                )
                self.record_reasoning(
                    tick=tick,
                    trace_type="ALLOCATION_DECISION",
                    zone_id=zone_id,
                    summary=f"[REFUSED / STANDBY] {zone_name} ({req_tier.value}): {reason}",
                    details={
                        "decision": "REFUSE",
                        "missing_resources": missing_types,
                        "priority_tier": req_tier.value,
                        "reason": reason,
                    },
                )
                self.send_message(
                    tick=tick,
                    performative=Performative.REFUSE,
                    receiver="PriorityAssessmentAgent",
                    conversation_id=msg.conversation_id,
                    content={
                        "type": "ALLOCATION_REFUSED",
                        "zone_id": zone_id,
                        "zone_name": zone_name,
                        "priority_tier": req_tier.value,
                        "missing_resources": missing_types,
                        "reason": reason,
                    },
                )

    def execute_decisions(self, environment: DisasterEnvironment) -> None:
        """Commit ACCEPT-PROPOSAL dispatches/reallocations and release rejections."""
        tick = environment.tick
        messages = self.perceive()
        unit_map = {u.unit_id: u for u in self.resources}

        for msg in messages:
            if msg.performative == Performative.ACCEPT_PROPOSAL:
                proposal_id = msg.content.get("proposal_id")
                plan = self._pending_plans.pop(proposal_id, None)
                if not plan:
                    continue
                target_zone = environment.zones[plan.zone_id]
                target_priority = PriorityTier(msg.content["priority_tier"])

                for uid in plan.proposed_unit_ids:
                    unit = unit_map[uid]
                    # If reallocated, detach cleanly from lower-priority source zone
                    if uid in plan.reallocated_from:
                        old_zone_id = plan.reallocated_from[uid]["from_zone_id"]
                        if old_zone_id and old_zone_id in environment.zones:
                            old_zone = environment.zones[old_zone_id]
                            if uid in old_zone.assigned_units:
                                old_zone.assigned_units.remove(uid)
                            if not old_zone.assigned_units:
                                old_zone.status = ZoneStatus.ACTIVE
                                old_zone.estimated_eta_min = None

                    unit.status = "DEPLOYED"
                    unit.assigned_zone_id = target_zone.zone_id
                    unit.assigned_zone_name = target_zone.name
                    unit.assigned_zone_priority = target_priority
                    unit.eta_min = plan.eta_min

                    if uid not in target_zone.assigned_units:
                        target_zone.assigned_units.append(uid)

                target_zone.status = ZoneStatus.RESPONDING
                target_zone.estimated_eta_min = plan.eta_min
                target_zone.response_ticks_remaining = max(
                    target_zone.response_ticks_remaining, 2
                )

                # Remove from standby queue if previously waiting
                self.standby_queue = [
                    item
                    for item in self.standby_queue
                    if item["zone_id"] != target_zone.zone_id
                ]

                tag = "REALLOCATED & DISPATCHED" if plan.is_reallocation else "DISPATCHED"
                self.record_reasoning(
                    tick=tick,
                    trace_type="ALLOCATION_DECISION",
                    zone_id=target_zone.zone_id,
                    summary=(
                        f"[{tag}] {target_zone.name} ({target_priority.value}): "
                        f"{', '.join(plan.proposed_unit_ids)} | ETA {plan.eta_min} min"
                    ),
                    details={
                        "decision": "DISPATCH_CONFIRMED",
                        "is_reallocation": plan.is_reallocation,
                        "unit_ids": plan.proposed_unit_ids,
                        "reallocated_from": plan.reallocated_from,
                        "eta_min": plan.eta_min,
                        "reasoning": plan.reasoning,
                    },
                )

                self.send_message(
                    tick=tick,
                    performative=Performative.INFORM,
                    receiver="PriorityAssessmentAgent",
                    conversation_id=msg.conversation_id,
                    content={
                        "type": "DISPATCH_CONFIRMED",
                        "proposal_id": plan.proposal_id,
                        "zone_id": target_zone.zone_id,
                        "zone_name": target_zone.name,
                        "dispatched_units": plan.proposed_unit_ids,
                        "is_reallocation": plan.is_reallocation,
                        "reallocated_from": plan.reallocated_from,
                        "eta_min": plan.eta_min,
                        "status": "CONFIRMED",
                    },
                )

            elif msg.performative == Performative.REJECT_PROPOSAL:
                proposal_id = msg.content.get("proposal_id")
                plan = self._pending_plans.pop(proposal_id, None)
                self.record_reasoning(
                    tick=tick,
                    trace_type="ALLOCATION_DECISION",
                    zone_id=msg.content.get("zone_id"),
                    summary=(
                        f"[PROPOSAL REJECTED] {msg.content.get('zone_name')}: "
                        f"{msg.content.get('reason')}"
                    ),
                    details={
                        "decision": "REJECTED",
                        "proposal_id": proposal_id,
                        "reason": msg.content.get("reason"),
                        "units_released": plan.proposed_unit_ids if plan else [],
                    },
                )

        self._tentatively_reserved.clear()

    def get_resources_list(self) -> List[Dict[str, Any]]:
        return [u.to_dict() for u in self.resources]

    def get_inventory_summary(self) -> List[Dict[str, Any]]:
        summary: List[Dict[str, Any]] = []
        for rtype in ResourceType:
            units = [u for u in self.resources if u.resource_type == rtype]
            available = sum(1 for u in units if u.status == "AVAILABLE")
            deployed = sum(1 for u in units if u.status == "DEPLOYED")
            summary.append(
                {
                    "resource_type": rtype.value,
                    "total": len(units),
                    "available": available,
                    "deployed": deployed,
                    "units": [u.to_dict() for u in units],
                }
            )
        return summary
