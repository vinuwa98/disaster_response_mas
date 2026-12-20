"""Simulated PEAS Task Environment for 5 Sri Lankan disaster-prone districts.

Implements:
- 5 realistic locations: Ratnapura, Kandy, Badulla, Kalutara, Kegalle
- 3 preset scenarios (including resource shortage + Contract Net reallocation)
- Discrete tick progression & stabilization mechanics
- Manual sensor injection for live viva Q&A
- PEAS Performance Measure calculation
"""

from __future__ import annotations

import random
from typing import Any, Dict, List, Optional

from .ontology import (
    DisasterType,
    PriorityTier,
    ResourceType,
    ResourceUnit,
    SeverityLevel,
    ZoneState,
    ZoneStatus,
)

SCENARIOS: Dict[str, Dict[str, str]] = {
    "preset_1": {
        "key": "preset_1",
        "name": "Preset 1: Southwest Monsoon Floods",
        "short_name": "Southwest Monsoon Floods",
        "description": (
            "Rising rainfall and river levels in Ratnapura (CRITICAL) and "
            "Kalutara (WARNING). Demonstrates symbolic detection, utility "
            "ranking, and boat/medical/relief dispatch."
        ),
    },
    "preset_2": {
        "key": "preset_2",
        "name": "Preset 2: Multi-Hazard Crisis & Resource Shortage",
        "short_name": "Multi-Hazard & Shortage",
        "description": (
            "Limited inventory (2 Boats, 1 Excavator, 2 Medical, 1 Relief). "
            "Tick 1 deploys to Kegalle & Kalutara warnings; Tick 2 strikes "
            "Ratnapura, Badulla & Kandy with P1 crises, triggering Contract Net "
            "reallocation and standby refusal."
        ),
    },
    "preset_3": {
        "key": "preset_3",
        "name": "Preset 3: Escalating Storm Simulation",
        "short_name": "Escalating Storm",
        "description": (
            "Starts calm on Tick 1 and escalates through Warnings (Tick 2) to "
            "severe multi-district Emergencies (Tick 3), then stabilizes under "
            "active agent response."
        ),
    },
}


def derive_weather_metrics(zone: ZoneState) -> None:
    """Compute realistic Sri Lankan weather condition, wind, humidity, and temp."""
    rain = zone.rainfall_mm_hr
    hill_country = zone.zone_id in ("KDY", "BDL")
    base_temp = 22.0 if hill_country else 28.5

    if rain >= 100.0:
        zone.weather_condition = "Extreme Cloudburst"
        zone.wind_kmh = round(58.0 + min(26.0, (rain - 100.0) * 0.55), 1)
        zone.humidity_pct = 98
        zone.temperature_c = round(base_temp - 4.2, 1)
    elif rain >= 75.0:
        zone.weather_condition = "Severe Thunderstorm"
        zone.wind_kmh = round(42.0 + (rain - 75.0) * 0.6, 1)
        zone.humidity_pct = 95
        zone.temperature_c = round(base_temp - 3.2, 1)
    elif rain >= 45.0:
        zone.weather_condition = "Heavy Monsoon Rain"
        zone.wind_kmh = round(28.0 + (rain - 45.0) * 0.45, 1)
        zone.humidity_pct = 89
        zone.temperature_c = round(base_temp - 2.1, 1)
    elif rain >= 20.0:
        zone.weather_condition = "Light Showers"
        zone.wind_kmh = round(17.0 + (rain - 20.0) * 0.35, 1)
        zone.humidity_pct = 80
        zone.temperature_c = round(base_temp - 1.0, 1)
    else:
        zone.weather_condition = "Clear / Partly Cloudy"
        zone.wind_kmh = round(10.0 + rain * 0.25, 1)
        zone.humidity_pct = 68
        zone.temperature_c = round(base_temp, 1)


def _base_zones() -> Dict[str, ZoneState]:
    zones = {
        "RAT": ZoneState(
            zone_id="RAT",
            name="Ratnapura",
            lat=6.6828,
            lon=80.3992,
            distance_km=101.0,
            risk_profile="High Flood / Moderate Landslide",
            rainfall_mm_hr=22.0,
            river_level_m=2.8,
            slope_instability_pct=18.0,
            affected_population=8500,
            vulnerable_population=1800,
            road_blocked=False,
        ),
        "KDY": ZoneState(
            zone_id="KDY",
            name="Kandy",
            lat=7.2906,
            lon=80.6337,
            distance_km=115.0,
            risk_profile="High Landslide / Moderate Flood",
            rainfall_mm_hr=18.0,
            river_level_m=2.4,
            slope_instability_pct=20.0,
            affected_population=5200,
            vulnerable_population=1350,
            road_blocked=False,
        ),
        "BDL": ZoneState(
            zone_id="BDL",
            name="Badulla",
            lat=6.9934,
            lon=81.0550,
            distance_km=220.0,
            risk_profile="Very High Landslide / Mountain Road Blockage",
            rainfall_mm_hr=15.0,
            river_level_m=2.1,
            slope_instability_pct=22.0,
            affected_population=6400,
            vulnerable_population=1650,
            road_blocked=False,
        ),
        "KLT": ZoneState(
            zone_id="KLT",
            name="Kalutara",
            lat=6.5854,
            lon=79.9607,
            distance_km=45.0,
            risk_profile="High River Flood (Kalu Ganga)",
            rainfall_mm_hr=20.0,
            river_level_m=2.9,
            slope_instability_pct=10.0,
            affected_population=6200,
            vulnerable_population=1200,
            road_blocked=False,
        ),
        "KGL": ZoneState(
            zone_id="KGL",
            name="Kegalle",
            lat=7.2513,
            lon=80.3464,
            distance_km=78.0,
            risk_profile="High Landslide / Flash Flood",
            rainfall_mm_hr=16.0,
            river_level_m=2.3,
            slope_instability_pct=19.0,
            affected_population=4100,
            vulnerable_population=850,
            road_blocked=False,
        ),
    }
    for zone in zones.values():
        derive_weather_metrics(zone)
    return zones


def _standard_resources() -> List[ResourceUnit]:
    return [
        ResourceUnit("BOAT-01", ResourceType.RESCUE_BOAT),
        ResourceUnit("BOAT-02", ResourceType.RESCUE_BOAT),
        ResourceUnit("BOAT-03", ResourceType.RESCUE_BOAT),
        ResourceUnit("EXC-01", ResourceType.EXCAVATOR),
        ResourceUnit("EXC-02", ResourceType.EXCAVATOR),
        ResourceUnit("MED-01", ResourceType.MEDICAL_TEAM),
        ResourceUnit("MED-02", ResourceType.MEDICAL_TEAM),
        ResourceUnit("MED-03", ResourceType.MEDICAL_TEAM),
        ResourceUnit("REL-01", ResourceType.RELIEF_TRUCK),
        ResourceUnit("REL-02", ResourceType.RELIEF_TRUCK),
    ]


def _shortage_resources() -> List[ResourceUnit]:
    return [
        ResourceUnit("BOAT-01", ResourceType.RESCUE_BOAT),
        ResourceUnit("BOAT-02", ResourceType.RESCUE_BOAT),
        ResourceUnit("EXC-01", ResourceType.EXCAVATOR),
        ResourceUnit("MED-01", ResourceType.MEDICAL_TEAM),
        ResourceUnit("MED-02", ResourceType.MEDICAL_TEAM),
        ResourceUnit("REL-01", ResourceType.RELIEF_TRUCK),
    ]


class DisasterEnvironment:
    """Discrete-step PEAS simulation environment across 5 Sri Lankan districts."""

    def __init__(self, scenario_key: str = "preset_1") -> None:
        self.scenario_key: str = scenario_key
        self.scenario_name: str = SCENARIOS[scenario_key]["name"]
        self.tick: int = 0
        self.zones: Dict[str, ZoneState] = {}
        self.initial_resources: List[ResourceUnit] = []
        self.reset(scenario_key)

    def reset(self, scenario_key: Optional[str] = None) -> List[ResourceUnit]:
        if scenario_key:
            if scenario_key not in SCENARIOS:
                raise ValueError(f"Unknown scenario key: {scenario_key}")
            self.scenario_key = scenario_key
        self.scenario_name = SCENARIOS[self.scenario_key]["name"]
        self.tick = 0
        self.zones = _base_zones()
        if self.scenario_key == "preset_2":
            self.initial_resources = _shortage_resources()
        else:
            self.initial_resources = _standard_resources()
        return self.initial_resources

    def _apply_sensors(
        self,
        zone_id: str,
        *,
        rainfall: float,
        river: float,
        slope: float,
        road_blocked: bool,
        affected_pop: Optional[int] = None,
        vulnerable_pop: Optional[int] = None,
    ) -> None:
        zone = self.zones[zone_id]
        old_rain = zone.rainfall_mm_hr
        old_river = zone.river_level_m
        old_slope = zone.slope_instability_pct

        zone.rainfall_mm_hr = float(rainfall)
        zone.river_level_m = float(river)
        zone.slope_instability_pct = float(slope)
        zone.rainfall_delta = round(zone.rainfall_mm_hr - old_rain, 1)
        zone.river_delta = round(zone.river_level_m - old_river, 2)
        zone.slope_delta = round(zone.slope_instability_pct - old_slope, 1)
        zone.road_blocked = bool(road_blocked)
        if affected_pop is not None:
            zone.affected_population = int(affected_pop)
        if vulnerable_pop is not None:
            zone.vulnerable_population = int(vulnerable_pop)
        derive_weather_metrics(zone)

    def advance_tick(self, resources: List[ResourceUnit]) -> List[str]:
        """Advance environment by 1 discrete tick and return any freed unit IDs."""
        self.tick += 1
        freed_units: List[str] = []

        # Apply scenario dynamics for the current tick
        if self.scenario_key == "preset_1":
            if self.tick == 1:
                self._apply_sensors(
                    "RAT", rainfall=108, river=7.8, slope=25, road_blocked=False
                )
                self._apply_sensors(
                    "KLT", rainfall=68, river=5.8, slope=15, road_blocked=False
                )
            elif self.tick == 2:
                self._apply_sensors(
                    "KLT", rainfall=74, river=6.2, slope=18, road_blocked=False
                )
                self._apply_sensors(
                    "KGL", rainfall=42, river=3.6, slope=30, road_blocked=False
                )
            else:
                self._ease_all_sensors(factor=0.72)

        elif self.scenario_key == "preset_2":
            if self.tick == 1:
                # Initial lower-priority warnings consume scarce Excavator & Boat
                self._apply_sensors(
                    "KGL",
                    rainfall=42,
                    river=3.4,
                    slope=52,
                    road_blocked=False,
                    affected_pop=2800,
                    vulnerable_pop=450,
                )
                self._apply_sensors(
                    "KLT",
                    rainfall=62,
                    river=5.6,
                    slope=15,
                    road_blocked=False,
                    affected_pop=3200,
                    vulnerable_pop=500,
                )
            elif self.tick == 2:
                # Simultaneous P1 crises force reallocation & standby refusal
                self._apply_sensors(
                    "RAT",
                    rainfall=125,
                    river=8.2,
                    slope=35,
                    road_blocked=True,
                    affected_pop=8500,
                    vulnerable_pop=1800,
                )
                self._apply_sensors(
                    "BDL",
                    rainfall=95,
                    river=4.2,
                    slope=88,
                    road_blocked=True,
                    affected_pop=6400,
                    vulnerable_pop=1650,
                )
                self._apply_sensors(
                    "KDY",
                    rainfall=88,
                    river=4.5,
                    slope=82,
                    road_blocked=True,
                    affected_pop=5200,
                    vulnerable_pop=1350,
                )
            else:
                self._ease_all_sensors(factor=0.76)

        elif self.scenario_key == "preset_3":
            if self.tick == 1:
                # Calm initial tick
                self._apply_sensors(
                    "RAT", rainfall=30, river=3.4, slope=20, road_blocked=False
                )
                self._apply_sensors(
                    "KLT", rainfall=26, river=3.2, slope=12, road_blocked=False
                )
            elif self.tick == 2:
                # Storm begins: multiple warnings
                self._apply_sensors(
                    "RAT", rainfall=68, river=5.7, slope=28, road_blocked=False
                )
                self._apply_sensors(
                    "KLT", rainfall=64, river=5.3, slope=16, road_blocked=False
                )
                self._apply_sensors(
                    "KDY", rainfall=50, river=3.6, slope=53, road_blocked=False
                )
            elif self.tick == 3:
                # Peak storm: critical escalations
                self._apply_sensors(
                    "RAT", rainfall=118, river=8.1, slope=38, road_blocked=True
                )
                self._apply_sensors(
                    "BDL", rainfall=92, river=4.1, slope=84, road_blocked=True
                )
                self._apply_sensors(
                    "KDY", rainfall=86, river=4.2, slope=78, road_blocked=True
                )
            else:
                self._ease_all_sensors(factor=0.72)

        # Progress stabilization on responding zones (skip tick 2 of preset 2
        # so Tick 1's units are still deployed and eligible for preemption!)
        skip_release = self.scenario_key == "preset_2" and self.tick == 2
        if not skip_release:
            for zone in self.zones.values():
                if zone.status == ZoneStatus.RESPONDING and zone.response_ticks_remaining > 0:
                    zone.response_ticks_remaining -= 1
                    if zone.response_ticks_remaining == 0 and self.tick >= 3:
                        zone.status = ZoneStatus.STABILIZED
                        zone.severity = SeverityLevel.NORMAL
                        zone.detected_disaster = DisasterType.NONE
                        zone.road_blocked = False
                        zone.rainfall_mm_hr = min(zone.rainfall_mm_hr, 28.0)
                        zone.river_level_m = min(zone.river_level_m, 3.3)
                        zone.slope_instability_pct = min(zone.slope_instability_pct, 25.0)
                        freed_units.extend(zone.assigned_units)
                        zone.assigned_units.clear()
                        zone.estimated_eta_min = None

        # Mark freed units back to AVAILABLE
        if freed_units:
            freed_set = set(freed_units)
            for unit in resources:
                if unit.unit_id in freed_set:
                    unit.status = "AVAILABLE"
                    unit.assigned_zone_id = None
                    unit.assigned_zone_name = None
                    unit.assigned_zone_priority = None
                    unit.eta_min = None

        return freed_units

    def _ease_all_sensors(self, factor: float) -> None:
        for zone in self.zones.values():
            if zone.status == ZoneStatus.RESPONDING:
                old_rain = zone.rainfall_mm_hr
                old_river = zone.river_level_m
                old_slope = zone.slope_instability_pct
                zone.rainfall_mm_hr = max(18.0, round(zone.rainfall_mm_hr * factor, 1))
                zone.river_level_m = max(2.6, round(zone.river_level_m * (factor + 0.08), 2))
                zone.slope_instability_pct = max(
                    20.0, round(zone.slope_instability_pct * factor, 1)
                )
                zone.rainfall_delta = round(zone.rainfall_mm_hr - old_rain, 1)
                zone.river_delta = round(zone.river_level_m - old_river, 2)
                zone.slope_delta = round(zone.slope_instability_pct - old_slope, 1)
                derive_weather_metrics(zone)

    def advance_live_weather_tick(
        self, resources: List[ResourceUnit], intensity: str = "DYNAMIC"
    ) -> Dict[str, Any]:
        """Advance real-time dynamic weather simulation by 1 tick."""
        self.tick += 1
        mode = (intensity or "DYNAMIC").upper()
        freed_units: List[str] = []
        stabilized_zones: List[str] = []
        weather_highlights: List[Dict[str, Any]] = []

        zone_ids = list(self.zones.keys())
        flood_prone = {"RAT", "KLT"}
        landslide_prone = {"BDL", "KDY", "KGL"}

        # Pick 1-2 storm-cell focus districts per live tick when not calm
        surge_targets: set[str] = set()
        if mode == "SEVERE":
            surge_targets = set(random.sample(zone_ids, k=2))
        elif mode == "MONSOON":
            surge_targets = set(random.sample(["RAT", "KLT", "KGL", "KDY"], k=2))
        elif mode == "DYNAMIC":
            surge_targets = set(random.sample(zone_ids, k=1))

        for zid, zone in self.zones.items():
            old_rain = zone.rainfall_mm_hr
            old_river = zone.river_level_m
            old_slope = zone.slope_instability_pct

            if mode == "CALM":
                rain = max(12.0, old_rain - random.uniform(10.0, 22.0))
                river = max(2.1, old_river - random.uniform(0.5, 1.1))
                slope = max(14.0, old_slope - random.uniform(6.0, 14.0))
                blocked = False if (rain < 70 and slope < 55) else zone.road_blocked
            elif zid in surge_targets:
                if mode == "SEVERE":
                    rain_boost = random.uniform(22.0, 42.0)
                    river_boost = random.uniform(0.9, 1.9) if zid in flood_prone else random.uniform(0.3, 0.8)
                    slope_boost = random.uniform(18.0, 32.0) if zid in landslide_prone else random.uniform(4.0, 10.0)
                elif mode == "MONSOON":
                    rain_boost = random.uniform(14.0, 28.0)
                    river_boost = random.uniform(0.6, 1.4) if zid in flood_prone else random.uniform(0.2, 0.6)
                    slope_boost = random.uniform(10.0, 20.0) if zid in landslide_prone else random.uniform(3.0, 8.0)
                else:
                    rain_boost = random.uniform(12.0, 30.0)
                    river_boost = random.uniform(0.5, 1.5) if zid in flood_prone else random.uniform(0.2, 0.7)
                    slope_boost = random.uniform(12.0, 24.0) if zid in landslide_prone else random.uniform(2.0, 8.0)

                rain = min(145.0, old_rain + rain_boost)
                river = min(10.2, old_river + river_boost)
                slope = min(96.0, old_slope + slope_boost)
                blocked = (
                    True
                    if (slope >= 70.0 or (zid in flood_prone and river >= 7.6))
                    else zone.road_blocked
                )
            elif zone.status == ZoneStatus.RESPONDING:
                # Active rescue teams gradually mitigate hazard pressure
                rain = max(14.0, old_rain - random.uniform(8.0, 18.0))
                river = max(2.2, old_river - random.uniform(0.4, 0.9))
                slope = max(16.0, old_slope - random.uniform(6.0, 13.0))
                blocked = False if (rain < 80 and slope < 65) else zone.road_blocked
            else:
                rain = min(135.0, max(10.0, old_rain + random.uniform(-9.0, 7.5)))
                river = min(9.5, max(2.0, old_river + random.uniform(-0.4, 0.35)))
                slope = min(90.0, max(12.0, old_slope + random.uniform(-6.0, 5.5)))
                blocked = zone.road_blocked if (rain >= 80 or slope >= 65) else False

            zone.rainfall_mm_hr = round(rain, 1)
            zone.river_level_m = round(river, 2)
            zone.slope_instability_pct = round(slope, 1)
            zone.rainfall_delta = round(zone.rainfall_mm_hr - old_rain, 1)
            zone.river_delta = round(zone.river_level_m - old_river, 2)
            zone.slope_delta = round(zone.slope_instability_pct - old_slope, 1)
            zone.road_blocked = blocked
            derive_weather_metrics(zone)

            if zid in surge_targets:
                weather_highlights.append(
                    {
                        "zone_id": zid,
                        "message": (
                            f"{zone.name}: {zone.weather_condition} moving in "
                            f"(Rain {zone.rainfall_mm_hr:.0f} mm/h, "
                            f"Wind {zone.wind_kmh:.0f} km/h)"
                        ),
                    }
                )

        # Progress stabilization on responding zones
        for zone in self.zones.values():
            if zone.status == ZoneStatus.RESPONDING and zone.response_ticks_remaining > 0:
                zone.response_ticks_remaining -= 1
                if zone.response_ticks_remaining == 0 and zone.zone_id not in surge_targets:
                    zone.status = ZoneStatus.STABILIZED
                    zone.severity = SeverityLevel.NORMAL
                    zone.detected_disaster = DisasterType.NONE
                    zone.road_blocked = False
                    zone.rainfall_mm_hr = min(zone.rainfall_mm_hr, 26.0)
                    zone.river_level_m = min(zone.river_level_m, 3.2)
                    zone.slope_instability_pct = min(zone.slope_instability_pct, 24.0)
                    derive_weather_metrics(zone)
                    stabilized_zones.append(zone.name)
                    freed_units.extend(zone.assigned_units)
                    zone.assigned_units.clear()
                    zone.estimated_eta_min = None

        if freed_units:
            freed_set = set(freed_units)
            for unit in resources:
                if unit.unit_id in freed_set:
                    unit.status = "AVAILABLE"
                    unit.assigned_zone_id = None
                    unit.assigned_zone_name = None
                    unit.assigned_zone_priority = None
                    unit.eta_min = None

        return {
            "freed_units": freed_units,
            "stabilized_zones": stabilized_zones,
            "weather_highlights": weather_highlights,
        }

    def inject_sensor_event(
        self,
        *,
        zone_id: str,
        rainfall_mm_hr: float,
        river_level_m: float,
        slope_instability_pct: float,
        road_blocked: bool,
        affected_population: Optional[int] = None,
    ) -> ZoneState:
        if zone_id not in self.zones:
            raise ValueError(f"Unknown zone_id: {zone_id}")
        self.tick += 1
        self._apply_sensors(
            zone_id,
            rainfall=rainfall_mm_hr,
            river=river_level_m,
            slope=slope_instability_pct,
            road_blocked=road_blocked,
            affected_pop=affected_population,
        )
        zone = self.zones[zone_id]
        if zone.status == ZoneStatus.STABILIZED:
            zone.status = ZoneStatus.NORMAL
        return zone

    def compute_performance_metrics(
        self, resources: List[ResourceUnit], total_acl_messages: int
    ) -> Dict[str, Any]:
        active_zones = [
            z
            for z in self.zones.values()
            if z.severity in (SeverityLevel.WARNING, SeverityLevel.CRITICAL)
            and z.status != ZoneStatus.STABILIZED
        ]
        responding_zones = [z for z in active_zones if len(z.assigned_units) > 0]
        p1_zones = [
            z for z in active_zones if z.priority_tier == PriorityTier.P1_CRITICAL
        ]
        p1_covered = [z for z in p1_zones if len(z.assigned_units) > 0]

        if active_zones:
            response_rate = (len(responding_zones) / len(active_zones)) * 100.0
            total_utility = sum(z.utility_score for z in active_zones)
            addressed_utility = sum(z.utility_score for z in responding_zones)
            avg_utility_addressed = (
                (addressed_utility / total_utility) * 100.0 if total_utility > 0 else 100.0
            )
        else:
            response_rate = 100.0
            avg_utility_addressed = 100.0

        p1_coverage = (
            (len(p1_covered) / len(p1_zones)) * 100.0 if p1_zones else 100.0
        )

        deployed_count = sum(1 for r in resources if r.status == "DEPLOYED")
        total_resources = len(resources)
        utilization = (
            (deployed_count / total_resources) * 100.0 if total_resources else 0.0
        )

        overall_score = (
            0.40 * p1_coverage
            + 0.35 * response_rate
            + 0.25 * avg_utility_addressed
        )

        return {
            "active_emergencies": len(active_zones),
            "p1_count": len(p1_zones),
            "response_rate_pct": round(min(100.0, max(0.0, response_rate)), 1),
            "p1_coverage_pct": round(min(100.0, max(0.0, p1_coverage)), 1),
            "avg_utility_addressed": round(
                min(100.0, max(0.0, avg_utility_addressed)), 1
            ),
            "resource_utilization_pct": round(min(100.0, max(0.0, utilization)), 1),
            "overall_performance_score": round(
                min(100.0, max(0.0, overall_score)), 1
            ),
            "total_acl_messages": total_acl_messages,
        }

    def get_zones_list(self) -> List[Dict[str, Any]]:
        return [z.to_dict() for z in self.zones.values()]
