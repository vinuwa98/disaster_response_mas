"""Unit, Multi-Agent integration, and FastAPI endpoint tests for EEI6320/EES6320."""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ["DMS_USE_IN_MEMORY_DB"] = "1"

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from fastapi.testclient import TestClient

import app as api_module
from src.agents.monitor_agent import HazardMonitorAgent, evaluate_symbolic_rules
from src.agents.priority_agent import compute_utility_breakdown
from src.config import ADMIN_PASSWORD, ADMIN_USERNAME
from src.coordinator import SimulationCoordinator
from src.database import DatabaseManager
from src.environment import DisasterEnvironment
from src.message_bus import MessageBus
from src.ontology import (
    ONTOLOGY_NAME,
    DisasterType,
    PriorityTier,
    SeverityLevel,
    ZoneState,
)


def _make_zone(
    *,
    zone_id: str = "TST",
    name: str = "TestZone",
    rainfall: float = 10.0,
    river: float = 2.0,
    slope: float = 10.0,
    road_blocked: bool = False,
) -> ZoneState:
    return ZoneState(
        zone_id=zone_id,
        name=name,
        lat=6.9,
        lon=80.5,
        distance_km=100.0,
        risk_profile="Test",
        rainfall_mm_hr=rainfall,
        river_level_m=river,
        slope_instability_pct=slope,
        affected_population=5000,
        vulnerable_population=1000,
        road_blocked=road_blocked,
    )


def _make_coordinator(scenario: str = "preset_1") -> SimulationCoordinator:
    db = DatabaseManager(use_in_memory=True)
    db.initialize()
    return SimulationCoordinator(db, default_scenario=scenario)


def test_symbolic_rules_thresholds_and_deduplication() -> None:
    assert evaluate_symbolic_rules(_make_zone(rainfall=20, river=2.5, slope=20))[:2] == (
        DisasterType.NONE,
        SeverityLevel.NORMAL,
    )
    assert evaluate_symbolic_rules(_make_zone(rainfall=60, river=5.2, slope=10))[:2] == (
        DisasterType.FLOOD,
        SeverityLevel.WARNING,
    )
    assert evaluate_symbolic_rules(_make_zone(rainfall=105, river=7.2, slope=10))[:2] == (
        DisasterType.FLASH_FLOOD,
        SeverityLevel.CRITICAL,
    )
    assert evaluate_symbolic_rules(_make_zone(rainfall=40, river=2.0, slope=78))[:2] == (
        DisasterType.LANDSLIDE,
        SeverityLevel.CRITICAL,
    )
    assert evaluate_symbolic_rules(_make_zone(rainfall=85, river=6.2, slope=62))[:2] == (
        DisasterType.LANDSLIDE,
        SeverityLevel.CRITICAL,
    )
    assert evaluate_symbolic_rules(_make_zone(rainfall=92, river=6.3, slope=15))[:2] == (
        DisasterType.FLOOD,
        SeverityLevel.CRITICAL,
    )

    # Deduplication & escalation test
    bus = MessageBus()
    monitor = HazardMonitorAgent(bus)
    env = DisasterEnvironment("preset_1")
    env.tick = 1
    env.zones["RAT"].rainfall_mm_hr = 60
    env.zones["RAT"].river_level_m = 5.4

    alerts_1 = monitor.run_cycle(env)
    assert len(alerts_1) == 1
    assert alerts_1[0].severity == SeverityLevel.WARNING

    # Unchanged sensors -> duplicate alert suppressed
    env.tick = 2
    alerts_2 = monitor.run_cycle(env)
    assert len(alerts_2) == 0

    # Escalation to CRITICAL -> new alert emitted
    env.tick = 3
    env.zones["RAT"].rainfall_mm_hr = 115
    env.zones["RAT"].river_level_m = 7.9
    alerts_3 = monitor.run_cycle(env)
    assert len(alerts_3) == 1
    assert alerts_3[0].is_escalation is True
    assert alerts_3[0].severity == SeverityLevel.CRITICAL


def test_utility_scoring_math_and_ranking() -> None:
    high = compute_utility_breakdown(
        zone_id="RAT",
        zone_name="Ratnapura",
        disaster_type=DisasterType.FLASH_FLOOD,
        severity=SeverityLevel.CRITICAL,
        affected_population=8500,
        vulnerable_population=1800,
        road_blocked=True,
        distance_km=101.0,
    )
    # 0.35*100 + 0.30*85 + 0.20*min(100, 72+10) + 0.15*100 = 35 + 25.5 + 16.4 + 15 = 91.9
    assert high.severity_weighted == 35.0
    assert high.population_weighted == 25.5
    assert high.vulnerability_weighted == 16.4
    assert high.isolation_weighted == 15.0
    assert high.total_utility == 91.9
    assert high.priority_tier == PriorityTier.P1_CRITICAL.value

    low = compute_utility_breakdown(
        zone_id="KGL",
        zone_name="Kegalle",
        disaster_type=DisasterType.LANDSLIDE,
        severity=SeverityLevel.WARNING,
        affected_population=2800,
        vulnerable_population=450,
        road_blocked=False,
        distance_km=78.0,
    )
    assert low.total_utility < high.total_utility
    assert low.priority_tier == PriorityTier.P3_MEDIUM.value


def test_fipa_acl_contract_net_flow_preset_1() -> None:
    coord = _make_coordinator("preset_1")
    state = coord.step(1)
    messages = state["acl_messages"]
    assert len(messages) > 0

    # Verify every ACL message uses the shared ontology
    assert all(m["ontology"] == ONTOLOGY_NAME for m in messages)

    # Verify Ratnapura conversation follows exact Contract Net lifecycle
    rat_msgs = [
        m for m in messages if m["conversation_id"].startswith("cnp-rat-")
    ]
    performatives = [m["performative"] for m in rat_msgs]
    assert performatives == [
        "INFORM",
        "CFP",
        "PROPOSE",
        "ACCEPT-PROPOSAL",
        "INFORM",
    ]
    assert rat_msgs[-1]["content"]["type"] == "DISPATCH_CONFIRMED"


def test_preset_2_reallocation_and_refusal() -> None:
    coord = _make_coordinator("preset_2")

    # Tick 1: Kegalle & Kalutara warnings consume EXC-01 and BOAT-01
    state_t1 = coord.step(1)
    zones_t1 = {z["zone_id"]: z for z in state_t1["zones"]}
    assert "EXC-01" in zones_t1["KGL"]["assigned_units"]
    assert "BOAT-01" in zones_t1["KLT"]["assigned_units"]

    # Tick 2: Simultaneous P1 crises in Ratnapura, Badulla & Kandy
    state_t2 = coord.step(1)
    msgs = state_t2["acl_messages"]

    reallocation_proposals = [
        m
        for m in msgs
        if m["performative"] == "PROPOSE"
        and m["content"].get("plan", {}).get("is_reallocation") is True
    ]
    assert len(reallocation_proposals) >= 1
    realloc_plan = reallocation_proposals[0]["content"]["plan"]
    assert "EXC-01" in realloc_plan["proposed_unit_ids"]
    assert realloc_plan["zone_id"] == "BDL"
    assert realloc_plan["reallocated_from"]["EXC-01"]["from_zone_id"] == "KGL"

    refusals = [m for m in msgs if m["performative"] == "REFUSE"]
    assert len(refusals) >= 1
    assert any(r["content"]["zone_id"] == "KDY" for r in refusals)
    assert any(item["zone_id"] == "KDY" for item in state_t2["standby_queue"])

    zones_t2 = {z["zone_id"]: z for z in state_t2["zones"]}
    assert "EXC-01" in zones_t2["BDL"]["assigned_units"]
    assert "EXC-01" not in zones_t2["KGL"]["assigned_units"]


def test_preset_3_escalation_and_stabilization() -> None:
    coord = _make_coordinator("preset_3")

    t1 = coord.step(1)
    assert t1["kpis"]["active_emergencies"] == 0

    t2 = coord.step(1)
    assert t2["kpis"]["active_emergencies"] == 3
    assert t2["kpis"]["p1_count"] == 0

    t3 = coord.step(1)
    assert t3["kpis"]["p1_count"] >= 2

    t5 = coord.step(2)
    statuses = [z["status"] for z in t5["zones"]]
    assert "STABILIZED" in statuses


def test_manual_sensor_injection() -> None:
    coord = _make_coordinator("preset_3")
    state = coord.inject_manual_event(
        zone_id="BDL",
        rainfall_mm_hr=110.0,
        river_level_m=4.0,
        slope_instability_pct=88.0,
        road_blocked=True,
    )
    bdl = next(z for z in state["zones"] if z["zone_id"] == "BDL")
    assert bdl["detected_disaster"] == "LANDSLIDE"
    assert bdl["severity"] == "CRITICAL"
    assert bdl["priority_tier"] == "P1 - Critical"
    assert len(bdl["assigned_units"]) >= 1


def test_peas_performance_metrics_bounds() -> None:
    coord = _make_coordinator("preset_2")
    for _ in range(3):
        state = coord.step(1)
        kpis = state["kpis"]
        for key in (
            "response_rate_pct",
            "p1_coverage_pct",
            "avg_utility_addressed",
            "resource_utilization_pct",
            "overall_performance_score",
        ):
            assert 0.0 <= kpis[key] <= 100.0


def test_fastapi_auth_and_endpoints() -> None:
    with TestClient(api_module.app) as client:
        # Public health check
        health = client.get("/api/health")
        assert health.status_code == 200
        assert health.json()["status"] == "ok"

        # Protected routes reject unauthenticated access
        assert client.get("/api/state").status_code == 401

        # Wrong password rejected
        bad = client.post(
            "/api/auth/login",
            json={"username": ADMIN_USERNAME, "password": "wrong-password"},
        )
        assert bad.status_code == 401

        # Valid admin login
        ok = client.post(
            "/api/auth/login",
            json={"username": ADMIN_USERNAME, "password": ADMIN_PASSWORD},
        )
        assert ok.status_code == 200
        token = ok.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        assert client.get("/api/auth/me", headers=headers).status_code == 200
        assert client.get("/api/scenarios", headers=headers).status_code == 200
        assert client.get("/api/state", headers=headers).status_code == 200

        reset = client.post(
            "/api/simulation/reset",
            json={"scenario_key": "preset_2"},
            headers=headers,
        )
        assert reset.status_code == 200
        assert reset.json()["scenario_key"] == "preset_2"

        stepped = client.post(
            "/api/simulation/step",
            json={"steps": 2},
            headers=headers,
        )
        assert stepped.status_code == 200
        assert stepped.json()["tick"] == 2

        injected = client.post(
            "/api/simulation/inject",
            json={
                "zone_id": "KLT",
                "rainfall_mm_hr": 120.0,
                "river_level_m": 8.0,
                "slope_instability_pct": 15.0,
                "road_blocked": True,
            },
            headers=headers,
        )
        assert injected.status_code == 200

        msgs = client.get(
            "/api/messages?performative=PROPOSE", headers=headers
        )
        assert msgs.status_code == 200
        assert msgs.json()["count"] >= 1

        runs = client.get("/api/runs", headers=headers)
        assert runs.status_code == 200
        assert len(runs.json()["runs"]) >= 1

        live = client.post(
            "/api/simulation/live-tick",
            json={"intensity": "SEVERE"},
            headers=headers,
        )
        assert live.status_code == 200
        assert len(live.json()["live_events"]) >= 1


def test_live_weather_realtime_tick() -> None:
    coord = _make_coordinator("preset_1")
    before_tick = coord.environment.tick
    state = coord.live_tick("SEVERE")
    assert state["tick"] == before_tick + 1
    assert len(state["live_events"]) >= 1
    for zone in state["zones"]:
        assert zone["weather_condition"]
        assert zone["wind_kmh"] > 0
        assert 50 <= zone["humidity_pct"] <= 100
        assert 10.0 <= zone["temperature_c"] <= 40.0
        assert "rainfall_delta" in zone
        assert "river_delta" in zone
        assert "slope_delta" in zone

