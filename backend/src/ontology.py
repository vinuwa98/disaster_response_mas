"""Shared Disaster Response Ontology (disaster-response-ontology-v1).

Provides the formal vocabulary (enums & dataclasses) shared across all three
cooperating agents, the FIPA-ACL message bus, the environment, and the API.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional

ONTOLOGY_NAME = "disaster-response-ontology-v1"


class Performative(str, Enum):
    INFORM = "INFORM"
    CFP = "CFP"
    PROPOSE = "PROPOSE"
    ACCEPT_PROPOSAL = "ACCEPT-PROPOSAL"
    REJECT_PROPOSAL = "REJECT-PROPOSAL"
    REFUSE = "REFUSE"
    REQUEST = "REQUEST"


class DisasterType(str, Enum):
    NONE = "NONE"
    FLOOD = "FLOOD"
    LANDSLIDE = "LANDSLIDE"
    FLASH_FLOOD = "FLASH_FLOOD"


class SeverityLevel(str, Enum):
    NORMAL = "NORMAL"
    WARNING = "WARNING"
    CRITICAL = "CRITICAL"


class PriorityTier(str, Enum):
    P1_CRITICAL = "P1 - Critical"
    P2_HIGH = "P2 - High"
    P3_MEDIUM = "P3 - Medium"


class ResourceType(str, Enum):
    RESCUE_BOAT = "Rescue Boats"
    EXCAVATOR = "Landslide Clearing / Excavator Units"
    MEDICAL_TEAM = "Medical / Ambulance Teams"
    RELIEF_TRUCK = "Relief & Food Supply Trucks"


class ZoneStatus(str, Enum):
    NORMAL = "NORMAL"
    ACTIVE = "ACTIVE"
    RESPONDING = "RESPONDING"
    STABILIZED = "STABILIZED"


def severity_rank(severity: SeverityLevel) -> int:
    return {
        SeverityLevel.NORMAL: 0,
        SeverityLevel.WARNING: 1,
        SeverityLevel.CRITICAL: 2,
    }[severity]


def priority_rank(tier: Optional[PriorityTier]) -> int:
    if tier == PriorityTier.P1_CRITICAL:
        return 3
    if tier == PriorityTier.P2_HIGH:
        return 2
    if tier == PriorityTier.P3_MEDIUM:
        return 1
    return 0


@dataclass
class ZoneState:
    zone_id: str
    name: str
    lat: float
    lon: float
    distance_km: float
    risk_profile: str
    rainfall_mm_hr: float
    river_level_m: float
    slope_instability_pct: float
    affected_population: int
    vulnerable_population: int
    road_blocked: bool = False
    detected_disaster: DisasterType = DisasterType.NONE
    severity: SeverityLevel = SeverityLevel.NORMAL
    status: ZoneStatus = ZoneStatus.NORMAL
    priority_tier: Optional[PriorityTier] = None
    utility_score: float = 0.0
    assigned_units: List[str] = field(default_factory=list)
    estimated_eta_min: Optional[int] = None
    response_ticks_remaining: int = 0
    weather_condition: str = "Partly Cloudy"
    wind_kmh: float = 16.0
    humidity_pct: int = 72
    temperature_c: float = 27.0
    rainfall_delta: float = 0.0
    river_delta: float = 0.0
    slope_delta: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "zone_id": self.zone_id,
            "name": self.name,
            "lat": self.lat,
            "lon": self.lon,
            "distance_km": self.distance_km,
            "risk_profile": self.risk_profile,
            "rainfall_mm_hr": round(self.rainfall_mm_hr, 1),
            "river_level_m": round(self.river_level_m, 2),
            "slope_instability_pct": round(self.slope_instability_pct, 1),
            "affected_population": self.affected_population,
            "vulnerable_population": self.vulnerable_population,
            "road_blocked": self.road_blocked,
            "detected_disaster": self.detected_disaster.value,
            "severity": self.severity.value,
            "status": self.status.value,
            "priority_tier": self.priority_tier.value if self.priority_tier else None,
            "utility_score": round(self.utility_score, 2),
            "assigned_units": list(self.assigned_units),
            "estimated_eta_min": self.estimated_eta_min,
            "response_ticks_remaining": self.response_ticks_remaining,
            "weather_condition": self.weather_condition,
            "wind_kmh": round(self.wind_kmh, 1),
            "humidity_pct": self.humidity_pct,
            "temperature_c": round(self.temperature_c, 1),
            "rainfall_delta": round(self.rainfall_delta, 1),
            "river_delta": round(self.river_delta, 2),
            "slope_delta": round(self.slope_delta, 1),
        }


@dataclass
class EmergencyAlert:
    alert_id: str
    tick: int
    zone_id: str
    zone_name: str
    disaster_type: DisasterType
    severity: SeverityLevel
    previous_severity: SeverityLevel
    is_escalation: bool
    sensor_snapshot: Dict[str, Any]
    rules_fired: List[str]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "alert_id": self.alert_id,
            "tick": self.tick,
            "zone_id": self.zone_id,
            "zone_name": self.zone_name,
            "disaster_type": self.disaster_type.value,
            "severity": self.severity.value,
            "previous_severity": self.previous_severity.value,
            "is_escalation": self.is_escalation,
            "sensor_snapshot": dict(self.sensor_snapshot),
            "rules_fired": list(self.rules_fired),
        }


@dataclass
class UtilityBreakdown:
    zone_id: str
    zone_name: str
    disaster_type: str
    severity_raw: float
    severity_weighted: float
    population_raw: float
    population_weighted: float
    vulnerability_raw: float
    vulnerability_weighted: float
    isolation_raw: float
    isolation_weighted: float
    total_utility: float
    priority_tier: str
    explanation: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class ResourceUnit:
    unit_id: str
    resource_type: ResourceType
    status: str = "AVAILABLE"  # "AVAILABLE" | "DEPLOYED"
    assigned_zone_id: Optional[str] = None
    assigned_zone_name: Optional[str] = None
    assigned_zone_priority: Optional[PriorityTier] = None
    eta_min: Optional[int] = None
    is_redeployable: bool = True

    def to_dict(self) -> Dict[str, Any]:
        return {
            "unit_id": self.unit_id,
            "resource_type": self.resource_type.value,
            "status": self.status,
            "assigned_zone_id": self.assigned_zone_id,
            "assigned_zone_name": self.assigned_zone_name,
            "assigned_zone_priority": (
                self.assigned_zone_priority.value
                if self.assigned_zone_priority
                else None
            ),
            "eta_min": self.eta_min,
            "is_redeployable": self.is_redeployable,
        }


@dataclass
class AllocationPlan:
    proposal_id: str
    conversation_id: str
    zone_id: str
    zone_name: str
    proposed_unit_ids: List[str]
    proposed_resource_types: List[str]
    reallocated_from: Dict[str, str]
    is_reallocation: bool
    eta_min: int
    reasoning: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "proposal_id": self.proposal_id,
            "conversation_id": self.conversation_id,
            "zone_id": self.zone_id,
            "zone_name": self.zone_name,
            "proposed_unit_ids": list(self.proposed_unit_ids),
            "proposed_resource_types": list(self.proposed_resource_types),
            "reallocated_from": dict(self.reallocated_from),
            "is_reallocation": self.is_reallocation,
            "eta_min": self.eta_min,
            "reasoning": self.reasoning,
        }
