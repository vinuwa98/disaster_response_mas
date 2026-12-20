"""Agent 1 — HazardMonitorAgent (Model-Based Reflex / Perception Agent).

Perceives simulated sensor readings from the 5 Sri Lankan zones, maintains
internal state (previous hazard & severity per zone) to suppress duplicate
alerts and detect escalations, applies forward-chaining symbolic IF-THEN rules,
and sends FIPA-ACL INFORM messages to PriorityAssessmentAgent.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple
from uuid import uuid4

from ..environment import DisasterEnvironment
from ..message_bus import MessageBus
from ..ontology import (
    DisasterType,
    EmergencyAlert,
    Performative,
    SeverityLevel,
    ZoneState,
    ZoneStatus,
    severity_rank,
)
from .base_agent import BaseAgent


RULE_DESCRIPTIONS = {
    "R1_CRITICAL_FLASH_FLOOD": "IF rainfall >= 100 mm/hr AND river_level >= 7.0 m THEN FLASH_FLOOD (CRITICAL)",
    "R2_CRITICAL_LANDSLIDE": "IF slope_instability >= 75% OR (slope_instability >= 60% AND rainfall >= 80 mm/hr) THEN LANDSLIDE (CRITICAL)",
    "R3_CRITICAL_FLOOD": "IF river_level >= 7.5 m OR (rainfall >= 90 mm/hr AND river_level >= 6.0 m) THEN FLOOD (CRITICAL)",
    "R4_WARNING_LANDSLIDE": "IF slope_instability >= 45% THEN LANDSLIDE (WARNING)",
    "R5_WARNING_FLOOD": "IF river_level >= 5.0 m OR rainfall >= 55 mm/hr THEN FLOOD (WARNING)",
    "R6_NORMAL": "ELSE NONE (NORMAL)",
}


def evaluate_symbolic_rules(
    zone: ZoneState,
) -> Tuple[DisasterType, SeverityLevel, List[str]]:
    """Forward-chaining symbolic IF-THEN rule engine for hazard detection."""
    rain = zone.rainfall_mm_hr
    river = zone.river_level_m
    slope = zone.slope_instability_pct

    matched_rules: List[str] = []

    is_r1 = rain >= 100.0 and river >= 7.0
    is_r2 = slope >= 75.0 or (slope >= 60.0 and rain >= 80.0)
    is_r3 = river >= 7.5 or (rain >= 90.0 and river >= 6.0)
    is_r4 = slope >= 45.0
    is_r5 = river >= 5.0 or rain >= 55.0

    if is_r1:
        matched_rules.append("R1_CRITICAL_FLASH_FLOOD")
    if is_r2:
        matched_rules.append("R2_CRITICAL_LANDSLIDE")
    if is_r3:
        matched_rules.append("R3_CRITICAL_FLOOD")

    # Conflict resolution between simultaneous critical rules
    if is_r1 or is_r2 or is_r3:
        if is_r1 and is_r2:
            if river >= 7.5:
                return DisasterType.FLASH_FLOOD, SeverityLevel.CRITICAL, matched_rules
            if slope >= 80.0:
                return DisasterType.LANDSLIDE, SeverityLevel.CRITICAL, matched_rules
            return DisasterType.FLASH_FLOOD, SeverityLevel.CRITICAL, matched_rules
        if is_r1:
            return DisasterType.FLASH_FLOOD, SeverityLevel.CRITICAL, matched_rules
        if is_r2:
            return DisasterType.LANDSLIDE, SeverityLevel.CRITICAL, matched_rules
        return DisasterType.FLOOD, SeverityLevel.CRITICAL, matched_rules

    if is_r4:
        matched_rules.append("R4_WARNING_LANDSLIDE")
    if is_r5:
        matched_rules.append("R5_WARNING_FLOOD")

    if is_r4 and is_r5:
        if slope >= 50.0:
            return DisasterType.LANDSLIDE, SeverityLevel.WARNING, matched_rules
        return DisasterType.FLOOD, SeverityLevel.WARNING, matched_rules
    if is_r4:
        return DisasterType.LANDSLIDE, SeverityLevel.WARNING, matched_rules
    if is_r5:
        return DisasterType.FLOOD, SeverityLevel.WARNING, matched_rules

    return DisasterType.NONE, SeverityLevel.NORMAL, ["R6_NORMAL"]


class HazardMonitorAgent(BaseAgent):
    """Model-based reflex perception agent using symbolic IF-THEN rules."""

    def __init__(self, bus: MessageBus) -> None:
        super().__init__(
            name="HazardMonitorAgent",
            role="Model-Based Reflex / Perception Agent",
            agent_type="Symbolic AI (Forward-Chaining IF-THEN Rules)",
            bus=bus,
        )
        # Internal world model: remembers previous (disaster_type, severity) per zone
        self.previous_zone_state: Dict[str, Tuple[DisasterType, SeverityLevel]] = {}

    def reset_state(self) -> None:
        self.previous_zone_state.clear()
        self.reset_logs()

    def perceive(self, environment: DisasterEnvironment) -> Dict[str, Any]:
        return {
            "tick": environment.tick,
            "zones": list(environment.zones.values()),
        }

    def decide(
        self,
        percepts: Dict[str, Any],
        force_zone_id: Optional[str] = None,
    ) -> List[EmergencyAlert]:
        tick = percepts["tick"]
        zones: List[ZoneState] = percepts["zones"]
        alerts: List[EmergencyAlert] = []

        for zone in zones:
            disaster, severity, rules_fired = evaluate_symbolic_rules(zone)
            prev_disaster, prev_severity = self.previous_zone_state.get(
                zone.zone_id, (DisasterType.NONE, SeverityLevel.NORMAL)
            )

            # Update zone's perceived classification
            zone.detected_disaster = disaster
            zone.severity = severity
            if severity == SeverityLevel.NORMAL:
                if zone.status == ZoneStatus.ACTIVE:
                    zone.status = ZoneStatus.NORMAL
            elif zone.status == ZoneStatus.NORMAL or zone.status == ZoneStatus.STABILIZED:
                zone.status = ZoneStatus.ACTIVE

            is_emergency = severity in (SeverityLevel.WARNING, SeverityLevel.CRITICAL)
            is_escalation = severity_rank(severity) > severity_rank(prev_severity)
            disaster_changed = disaster != prev_disaster
            is_forced = force_zone_id is not None and zone.zone_id == force_zone_id
            already_alerted = (
                disaster == prev_disaster and severity == prev_severity
            )

            rule_texts = [RULE_DESCRIPTIONS[r] for r in rules_fired]

            if is_emergency and (is_escalation or disaster_changed or is_forced or not already_alerted):
                alert = EmergencyAlert(
                    alert_id=f"ALT-{tick}-{zone.zone_id}-{uuid4().hex[:4].upper()}",
                    tick=tick,
                    zone_id=zone.zone_id,
                    zone_name=zone.name,
                    disaster_type=disaster,
                    severity=severity,
                    previous_severity=prev_severity,
                    is_escalation=is_escalation,
                    sensor_snapshot={
                        "rainfall_mm_hr": zone.rainfall_mm_hr,
                        "river_level_m": zone.river_level_m,
                        "slope_instability_pct": zone.slope_instability_pct,
                        "affected_population": zone.affected_population,
                        "vulnerable_population": zone.vulnerable_population,
                        "road_blocked": zone.road_blocked,
                        "distance_km": zone.distance_km,
                    },
                    rules_fired=rules_fired,
                )
                alerts.append(alert)
                tag = "ESCALATION" if is_escalation and prev_severity != SeverityLevel.NORMAL else "NEW ALERT"
                if is_forced:
                    tag = "MANUAL INJECTION"
                self.record_reasoning(
                    tick=tick,
                    trace_type="SYMBOLIC_RULE",
                    zone_id=zone.zone_id,
                    summary=(
                        f"[{tag}] {zone.name}: {', '.join(rules_fired)} -> "
                        f"{disaster.value} ({severity.value})"
                    ),
                    details={
                        "rules_fired": rules_fired,
                        "rule_expressions": rule_texts,
                        "previous_severity": prev_severity.value,
                        "new_severity": severity.value,
                        "disaster_type": disaster.value,
                        "sensor_snapshot": alert.sensor_snapshot,
                        "action": "SENT_ACL_INFORM",
                    },
                )
            elif is_emergency and already_alerted:
                self.record_reasoning(
                    tick=tick,
                    trace_type="SYMBOLIC_RULE",
                    zone_id=zone.zone_id,
                    summary=(
                        f"[DUPLICATE SUPPRESSED] {zone.name}: remains "
                        f"{disaster.value} ({severity.value}) — no duplicate INFORM sent"
                    ),
                    details={
                        "rules_fired": rules_fired,
                        "rule_expressions": rule_texts,
                        "previous_severity": prev_severity.value,
                        "new_severity": severity.value,
                        "disaster_type": disaster.value,
                        "action": "SUPPRESSED_DUPLICATE",
                    },
                )
            elif prev_severity != SeverityLevel.NORMAL and severity == SeverityLevel.NORMAL:
                self.record_reasoning(
                    tick=tick,
                    trace_type="SYMBOLIC_RULE",
                    zone_id=zone.zone_id,
                    summary=(
                        f"[CLEARED] {zone.name}: conditions returned to NORMAL "
                        f"(R6_NORMAL)"
                    ),
                    details={
                        "rules_fired": rules_fired,
                        "rule_expressions": rule_texts,
                        "previous_severity": prev_severity.value,
                        "new_severity": severity.value,
                        "action": "STATUS_CLEARED",
                    },
                )

            self.previous_zone_state[zone.zone_id] = (disaster, severity)

        return alerts

    def act(self, alerts: List[EmergencyAlert]) -> int:
        for alert in alerts:
            self.send_message(
                tick=alert.tick,
                performative=Performative.INFORM,
                receiver="PriorityAssessmentAgent",
                conversation_id=f"cnp-{alert.zone_id.lower()}-t{alert.tick}-{uuid4().hex[:4]}",
                content={
                    "type": "EMERGENCY_ALERT",
                    "alert": alert.to_dict(),
                },
            )
        return len(alerts)

    def run_cycle(
        self,
        environment: DisasterEnvironment,
        force_zone_id: Optional[str] = None,
    ) -> List[EmergencyAlert]:
        percepts = self.perceive(environment)
        alerts = self.decide(percepts, force_zone_id=force_zone_id)
        self.act(alerts)
        return alerts
