"""Agent 2 — PriorityAssessmentAgent (Utility-Based Reasoning Agent + CNP Initiator).

Receives FIPA-ACL INFORM alerts from HazardMonitorAgent, calculates a transparent
weighted Utility Score (0-100) with White-Box Explainability Trace, ranks active
emergencies into Priority Tiers (P1/P2/P3), initiates Contract Net Protocol via
CFP messages, and evaluates PROPOSE messages to reply ACCEPT/REJECT-PROPOSAL.
"""

from __future__ import annotations

from typing import Any, Dict, List, Tuple

from ..environment import DisasterEnvironment
from ..message_bus import ACLMessage, MessageBus
from ..ontology import (
    DisasterType,
    Performative,
    PriorityTier,
    ResourceType,
    SeverityLevel,
    UtilityBreakdown,
    priority_rank,
)
from .base_agent import BaseAgent


def compute_utility_breakdown(
    *,
    zone_id: str,
    zone_name: str,
    disaster_type: DisasterType,
    severity: SeverityLevel,
    affected_population: int,
    vulnerable_population: int,
    road_blocked: bool,
    distance_km: float,
) -> UtilityBreakdown:
    """Transparent 4-criterion weighted utility function (35% / 30% / 20% / 15%)."""
    severity_raw = {
        SeverityLevel.CRITICAL: 100.0,
        SeverityLevel.WARNING: 55.0,
        SeverityLevel.NORMAL: 0.0,
    }[severity]
    severity_weighted = round(0.35 * severity_raw, 2)

    population_raw = round(min(100.0, (affected_population / 10000.0) * 100.0), 2)
    population_weighted = round(0.30 * population_raw, 2)

    rapid_onset_bonus = (
        10.0
        if disaster_type in (DisasterType.FLASH_FLOOD, DisasterType.LANDSLIDE)
        else 0.0
    )
    vulnerability_raw = round(
        min(100.0, (vulnerable_population / 2500.0) * 100.0 + rapid_onset_bonus), 2
    )
    vulnerability_weighted = round(0.20 * vulnerability_raw, 2)

    isolation_raw = (
        100.0 if road_blocked else round(min(40.0, distance_km / 6.0), 2)
    )
    isolation_weighted = round(0.15 * isolation_raw, 2)

    total = round(
        severity_weighted
        + population_weighted
        + vulnerability_weighted
        + isolation_weighted,
        2,
    )

    if total >= 72.0:
        tier = PriorityTier.P1_CRITICAL
    elif total >= 45.0:
        tier = PriorityTier.P2_HIGH
    else:
        tier = PriorityTier.P3_MEDIUM

    road_note = "Road blocked (full isolation=100)" if road_blocked else f"Road open (distance factor={isolation_raw})"
    explanation = (
        f"Utility = 0.35×{severity_raw:.0f} ({severity_weighted:.2f}) "
        f"+ 0.30×{population_raw:.1f} ({population_weighted:.2f}) "
        f"+ 0.20×{vulnerability_raw:.1f} ({vulnerability_weighted:.2f}) "
        f"+ 0.15×{isolation_raw:.1f} ({isolation_weighted:.2f}) "
        f"= {total:.2f}/100 -> {tier.value}. {road_note}."
    )

    return UtilityBreakdown(
        zone_id=zone_id,
        zone_name=zone_name,
        disaster_type=disaster_type.value,
        severity_raw=severity_raw,
        severity_weighted=severity_weighted,
        population_raw=population_raw,
        population_weighted=population_weighted,
        vulnerability_raw=vulnerability_raw,
        vulnerability_weighted=vulnerability_weighted,
        isolation_raw=isolation_raw,
        isolation_weighted=isolation_weighted,
        total_utility=total,
        priority_tier=tier.value,
        explanation=explanation,
    )


def determine_required_resources(
    disaster_type: DisasterType,
    severity: SeverityLevel,
    affected_population: int,
) -> List[ResourceType]:
    """Map disaster type, severity, and population to required rescue units."""
    required: List[ResourceType] = []
    if disaster_type in (DisasterType.FLOOD, DisasterType.FLASH_FLOOD):
        required.append(ResourceType.RESCUE_BOAT)
    elif disaster_type == DisasterType.LANDSLIDE:
        required.append(ResourceType.EXCAVATOR)

    if severity == SeverityLevel.CRITICAL:
        required.append(ResourceType.MEDICAL_TEAM)
    if affected_population >= 6000:
        required.append(ResourceType.RELIEF_TRUCK)
    return required


class PriorityAssessmentAgent(BaseAgent):
    """Utility-based reasoning agent and Contract Net Protocol initiator."""

    def __init__(self, bus: MessageBus) -> None:
        super().__init__(
            name="PriorityAssessmentAgent",
            role="Utility-Based Reasoning Agent (CNP Initiator)",
            agent_type="Multi-Criteria Utility + White-Box XAI",
            bus=bus,
        )
        self.latest_breakdowns: Dict[str, UtilityBreakdown] = {}
        self.pending_cfp_tiers: Dict[str, PriorityTier] = {}
        self.confirmed_dispatches: List[Dict[str, Any]] = []

    def reset_state(self) -> None:
        self.latest_breakdowns.clear()
        self.pending_cfp_tiers.clear()
        self.confirmed_dispatches.clear()
        self.reset_logs()

    def perceive(self, _context: Any = None) -> List[ACLMessage]:
        return self.receive_messages()

    def decide(self, percepts: Any) -> Any:
        return percepts

    def act(self, decisions: Any) -> Any:
        return decisions

    def process_alerts_and_issue_cfps(
        self, environment: DisasterEnvironment
    ) -> List[UtilityBreakdown]:
        """Consume INFORM alerts, compute utilities, rank, and emit CFPs."""
        tick = environment.tick
        messages = self.perceive()
        scored_requests: List[Tuple[UtilityBreakdown, Dict[str, Any], str]] = []

        for msg in messages:
            if msg.performative != Performative.INFORM:
                continue
            alert = msg.content.get("alert")
            if not alert:
                continue

            disaster_type = DisasterType(alert["disaster_type"])
            severity = SeverityLevel(alert["severity"])
            snap = alert["sensor_snapshot"]

            breakdown = compute_utility_breakdown(
                zone_id=alert["zone_id"],
                zone_name=alert["zone_name"],
                disaster_type=disaster_type,
                severity=severity,
                affected_population=int(snap["affected_population"]),
                vulnerable_population=int(snap["vulnerable_population"]),
                road_blocked=bool(snap["road_blocked"]),
                distance_km=float(snap["distance_km"]),
            )

            # Update environment zone priority & utility score
            zone = environment.zones[alert["zone_id"]]
            zone.utility_score = breakdown.total_utility
            zone.priority_tier = PriorityTier(breakdown.priority_tier)

            self.latest_breakdowns[zone.zone_id] = breakdown
            scored_requests.append((breakdown, alert, msg.conversation_id))

        # Sort descending by utility score so highest-priority zone negotiates first
        scored_requests.sort(key=lambda item: item[0].total_utility, reverse=True)

        ranked_breakdowns: List[UtilityBreakdown] = []
        for idx, (breakdown, alert, conv_id) in enumerate(scored_requests):
            ranked_breakdowns.append(breakdown)
            comparative_note = ""
            if idx == 0 and len(scored_requests) > 1:
                runner_up = scored_requests[1][0]
                comparative_note = (
                    f" Ranked #1 above {runner_up.zone_name} "
                    f"({breakdown.total_utility:.2f} vs {runner_up.total_utility:.2f})."
                )
            elif idx > 0:
                leader = scored_requests[0][0]
                comparative_note = (
                    f" Ranked #{idx + 1} behind {leader.zone_name} "
                    f"({breakdown.total_utility:.2f} vs {leader.total_utility:.2f})."
                )

            self.record_reasoning(
                tick=tick,
                trace_type="UTILITY_SCORE",
                zone_id=breakdown.zone_id,
                summary=(
                    f"{breakdown.zone_name}: Utility {breakdown.total_utility:.2f}/100 "
                    f"-> {breakdown.priority_tier}.{comparative_note}"
                ),
                details={
                    **breakdown.to_dict(),
                    "rank_in_tick": idx + 1,
                    "comparative_note": comparative_note.strip(),
                    "rules_fired": alert.get("rules_fired", []),
                },
            )

            required = determine_required_resources(
                DisasterType(alert["disaster_type"]),
                SeverityLevel(alert["severity"]),
                int(alert["sensor_snapshot"]["affected_population"]),
            )
            tier = PriorityTier(breakdown.priority_tier)
            self.pending_cfp_tiers[conv_id] = tier

            self.send_message(
                tick=tick,
                performative=Performative.CFP,
                receiver="ResourceCoordinatorAgent",
                conversation_id=conv_id,
                content={
                    "type": "RESOURCE_REQUEST",
                    "zone_id": breakdown.zone_id,
                    "zone_name": breakdown.zone_name,
                    "disaster_type": alert["disaster_type"],
                    "severity": alert["severity"],
                    "priority_tier": tier.value,
                    "utility_score": breakdown.total_utility,
                    "road_blocked": bool(alert["sensor_snapshot"]["road_blocked"]),
                    "distance_km": float(alert["sensor_snapshot"]["distance_km"]),
                    "required_resources": [r.value for r in required],
                },
            )

        return ranked_breakdowns

    def evaluate_proposals(self, environment: DisasterEnvironment) -> None:
        """Evaluate PROPOSE and REFUSE messages from ResourceCoordinatorAgent."""
        tick = environment.tick
        messages = self.perceive()
        for msg in messages:
            if msg.performative == Performative.PROPOSE:
                plan = msg.content.get("plan", {})
                proposed_ids = plan.get("proposed_unit_ids", [])
                zone_id = plan.get("zone_id")
                zone_name = plan.get("zone_name")
                requesting_tier = self.pending_cfp_tiers.get(
                    msg.conversation_id, PriorityTier.P3_MEDIUM
                )
                is_valid = len(proposed_ids) > 0
                rejection_reason = ""

                # Validate reallocation only preempts strictly lower-priority zones
                reallocated_from = plan.get("reallocated_from", {})
                if is_valid and reallocated_from:
                    for unit_id, old_info in reallocated_from.items():
                        old_tier_str = old_info.get("previous_priority")
                        old_tier = PriorityTier(old_tier_str) if old_tier_str else None
                        if priority_rank(requesting_tier) <= priority_rank(old_tier):
                            is_valid = False
                            rejection_reason = (
                                f"Reallocation of {unit_id} denied: target priority "
                                f"({requesting_tier.value}) does not exceed source priority "
                                f"({old_tier_str})."
                            )
                            break

                if is_valid:
                    self.send_message(
                        tick=tick,
                        performative=Performative.ACCEPT_PROPOSAL,
                        receiver="ResourceCoordinatorAgent",
                        conversation_id=msg.conversation_id,
                        content={
                            "type": "ACCEPT_ALLOCATION",
                            "proposal_id": plan.get("proposal_id"),
                            "zone_id": zone_id,
                            "zone_name": zone_name,
                            "accepted_unit_ids": proposed_ids,
                            "priority_tier": requesting_tier.value,
                            "is_reallocation": plan.get("is_reallocation", False),
                            "reason": (
                                "Proposal satisfies priority constraints and resource match"
                                + (
                                    " (approved reallocation from lower-priority zone)."
                                    if plan.get("is_reallocation")
                                    else "."
                                )
                            ),
                        },
                    )
                else:
                    self.send_message(
                        tick=tick,
                        performative=Performative.REJECT_PROPOSAL,
                        receiver="ResourceCoordinatorAgent",
                        conversation_id=msg.conversation_id,
                        content={
                            "type": "REJECT_ALLOCATION",
                            "proposal_id": plan.get("proposal_id"),
                            "zone_id": zone_id,
                            "zone_name": zone_name,
                            "reason": rejection_reason or "No viable units proposed.",
                        },
                    )

            elif msg.performative == Performative.REFUSE:
                self.record_reasoning(
                    tick=tick,
                    trace_type="UTILITY_SCORE",
                    zone_id=msg.content.get("zone_id"),
                    summary=(
                        f"[STANDBY ACKNOWLEDGED] {msg.content.get('zone_name')}: "
                        f"ResourceCoordinatorAgent refused CFP due to resource exhaustion."
                    ),
                    details=msg.content,
                )

    def record_confirmations(self, environment: DisasterEnvironment) -> None:
        """Consume final INFORM (Dispatch Confirmed) messages."""
        messages = self.perceive()
        for msg in messages:
            if (
                msg.performative == Performative.INFORM
                and msg.content.get("type") == "DISPATCH_CONFIRMED"
            ):
                self.confirmed_dispatches.append(
                    {"tick": environment.tick, **msg.content}
                )
