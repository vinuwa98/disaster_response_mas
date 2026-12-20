"""Simulation Coordinator orchestrating Environment, 3 Agents, ACL Bus & LocalDB."""

from __future__ import annotations

from typing import Any, Dict, List, Optional
from uuid import uuid4

from .agents import (
    HazardMonitorAgent,
    PriorityAssessmentAgent,
    ResourceCoordinatorAgent,
)
from .database import DatabaseManager
from .environment import SCENARIOS, DisasterEnvironment
from .message_bus import MessageBus
from .ontology import ONTOLOGY_NAME


PEAS_SUMMARY: Dict[str, Any] = {
    "peas": [
        {
            "component": "Performance Measure (P)",
            "description": (
                "Response Rate (%), P1 Critical Coverage (%), Average Utility "
                "Addressed (%), Resource Utilization (%), and Overall Composite Score (%)."
            ),
        },
        {
            "component": "Environment (E)",
            "description": (
                "5 Sri Lankan disaster-prone districts (Ratnapura, Kandy, Badulla, "
                "Kalutara, Kegalle) with rainfall, river levels, slope risk, population, "
                "road blockage, and limited central rescue hub inventory."
            ),
        },
        {
            "component": "Actuators (A)",
            "description": (
                "FIPA-ACL messages (INFORM, CFP, PROPOSE, ACCEPT-PROPOSAL, "
                "REJECT-PROPOSAL, REFUSE), rescue unit dispatches, priority reallocations, "
                "and standby queue placement."
            ),
        },
        {
            "component": "Sensors (S)",
            "description": (
                "Simulated meteorological & geotechnical feeds (rainfall mm/hr, "
                "river water level m, slope instability %), population counts, "
                "road access status, and manual live viva injections."
            ),
        },
    ],
    "environment_properties": [
        {
            "property": "Observability",
            "classification": "Partially Observable",
            "rationale": "Agents rely on discrete district sensor snapshots rather than continuous full-terrain telemetry.",
        },
        {
            "property": "Determinism",
            "classification": "Stochastic / Dynamic",
            "rationale": "Sudden escalations, road blockages, and live manual injections alter hazard states unpredictably.",
        },
        {
            "property": "Episodic vs. Sequential",
            "classification": "Sequential",
            "rationale": "Resource dispatches and reallocations at Tick t directly constrain available inventory at Tick t+1.",
        },
        {
            "property": "Static vs. Dynamic",
            "classification": "Dynamic",
            "rationale": "Environment ticks evolve rainfall/river/slope readings and stabilization while agents coordinate.",
        },
        {
            "property": "Discrete vs. Continuous",
            "classification": "Discrete",
            "rationale": "Simulation advances in discrete time ticks with clearly bounded agent coordination phases.",
        },
        {
            "property": "Agents",
            "classification": "Multi-Agent (Cooperative)",
            "rationale": "3 heterogeneous agents cooperate via FIPA-ACL & Contract Net Protocol under a shared ontology.",
        },
    ],
    "database_tables": [
        {"table": "Users", "purpose": "Salted PBKDF2-SHA256 operator credentials (seeded: Admin@DMS.lk)."},
        {"table": "SimulationRuns", "purpose": "Tracks each scenario execution, tick count, and timestamps."},
        {"table": "ZoneSnapshots", "purpose": "Historical per-tick sensor readings, hazards, utility scores, and ETAs."},
        {"table": "ResourceInventory", "purpose": "Live status, assigned zone, priority, and redeployability of all units."},
        {"table": "ACLMessageLog", "purpose": "Immutable audit trail of every FIPA-ACL message exchanged."},
        {"table": "ReasoningTraces", "purpose": "White-Box XAI logs for all 3 agents (Rules, Utility, Allocations)."},
        {"table": "PerformanceMetrics", "purpose": "Per-tick PEAS performance scores for evaluation & reporting."},
    ],
    "ontology": ONTOLOGY_NAME,
}


class SimulationCoordinator:
    """Runs discrete ticks and persists state/audit logs to SQL Server LocalDB."""

    def __init__(self, db: DatabaseManager, default_scenario: str = "preset_1") -> None:
        self.db = db
        self.bus = MessageBus()
        self.environment = DisasterEnvironment(default_scenario)
        self.monitor_agent = HazardMonitorAgent(self.bus)
        self.priority_agent = PriorityAssessmentAgent(self.bus)
        self.resource_agent = ResourceCoordinatorAgent(self.bus)

        self.run_id: str = ""
        self._persisted_msg_idx: int = 0
        self._persisted_trace_counts: Dict[str, int] = {}
        self.live_events: List[Dict[str, Any]] = []

        self.reset_scenario(default_scenario)

    def _add_live_event(
        self, category: str, message: str, zone_id: Optional[str] = None
    ) -> None:
        self.live_events.append(
            {
                "tick": self.environment.tick,
                "category": category,
                "zone_id": zone_id,
                "message": message,
            }
        )
        if len(self.live_events) > 30:
            self.live_events = self.live_events[-30:]

    def reset_scenario(self, scenario_key: str) -> Dict[str, Any]:
        if scenario_key not in SCENARIOS:
            raise ValueError(f"Unknown scenario: {scenario_key}")

        self.bus.reset()
        resources = self.environment.reset(scenario_key)
        self.monitor_agent.reset_state()
        self.priority_agent.reset_state()
        self.resource_agent.load_resources(resources)
        self.live_events.clear()

        self.run_id = f"RUN-{uuid4().hex[:8].upper()}"
        self._persisted_msg_idx = 0
        self._persisted_trace_counts = {
            self.monitor_agent.name: 0,
            self.priority_agent.name: 0,
            self.resource_agent.name: 0,
        }

        self.db.create_run(
            self.run_id, scenario_key, self.environment.scenario_name
        )
        self._add_live_event(
            "WEATHER",
            f"Loaded {self.environment.scenario_name} — monitoring 5 districts.",
        )
        self._persist_current_tick()
        return self.get_state()

    def _run_agent_pipeline(self, force_zone_id: Optional[str] = None) -> None:
        # Phase 1: Agent 1 perceives sensors, applies symbolic rules, sends INFORM
        self.monitor_agent.run_cycle(self.environment, force_zone_id=force_zone_id)

        # Phase 2: Agent 2 scores utility (XAI), ranks, and sends CFP
        self.priority_agent.process_alerts_and_issue_cfps(self.environment)

        # Phase 3: Agent 3 matches resources / plans reallocation, sends PROPOSE or REFUSE
        self.resource_agent.process_cfps(self.environment)

        # Phase 4: Agent 2 evaluates proposals, sends ACCEPT-PROPOSAL or REJECT-PROPOSAL
        self.priority_agent.evaluate_proposals(self.environment)

        # Phase 5: Agent 3 executes dispatch/reallocation and sends INFORM (Dispatch Confirmed)
        self.resource_agent.execute_decisions(self.environment)

        # Phase 6: Agent 2 records final confirmation
        self.priority_agent.record_confirmations(self.environment)

    def _persist_current_tick(self) -> None:
        tick = self.environment.tick
        zones = self.environment.get_zones_list()
        resources = self.resource_agent.get_resources_list()
        metrics = self.environment.compute_performance_metrics(
            self.resource_agent.resources, self.bus.total_messages()
        )

        # Collect only new ACL messages since last persistence
        new_msgs = [
            m.to_dict()
            for m in self.bus.get_new_messages_since(self._persisted_msg_idx)
        ]
        self._persisted_msg_idx += len(new_msgs)

        # Collect only new reasoning traces since last persistence
        new_traces: List[Dict[str, Any]] = []
        for agent in (self.monitor_agent, self.priority_agent, self.resource_agent):
            prev = self._persisted_trace_counts.get(agent.name, 0)
            slice_traces = agent.reasoning_log[prev:]
            new_traces.extend(slice_traces)
            self._persisted_trace_counts[agent.name] = len(agent.reasoning_log)

        self.db.update_run_tick(self.run_id, tick, status="ACTIVE")
        self.db.save_zone_snapshots(self.run_id, tick, zones)
        self.db.save_resource_inventory(self.run_id, tick, resources)
        self.db.save_acl_messages(self.run_id, new_msgs)
        self.db.save_reasoning_traces(self.run_id, new_traces)
        self.db.save_performance_metrics(self.run_id, tick, metrics)

    def _capture_new_events(self, start_msg_idx: int) -> None:
        new_msgs = self.bus.get_new_messages_since(start_msg_idx)
        for m in new_msgs:
            c = m.content
            if m.performative.value == "INFORM" and c.get("alert"):
                a = c["alert"]
                self._add_live_event(
                    "ALERT",
                    f"Agent 1 detected {a['disaster_type']} ({a['severity']}) in {a['zone_name']}",
                    a["zone_id"],
                )
            elif m.performative.value == "PROPOSE" and c.get("plan", {}).get("is_reallocation"):
                p = c["plan"]
                self._add_live_event(
                    "REALLOCATION",
                    f"Reallocation proposed for {p['zone_name']}: {', '.join(p['proposed_unit_ids'])}",
                    p["zone_id"],
                )
            elif m.performative.value == "INFORM" and c.get("type") == "DISPATCH_CONFIRMED":
                self._add_live_event(
                    "DISPATCH",
                    f"Dispatched {', '.join(c['dispatched_units'])} to {c['zone_name']} (ETA {c['eta_min']}m)",
                    c["zone_id"],
                )
            elif m.performative.value == "REFUSE":
                self._add_live_event(
                    "REFUSE",
                    f"Standby queue: {c['zone_name']} refused (resources exhausted)",
                    c["zone_id"],
                )

    def step(self, steps: int = 1) -> Dict[str, Any]:
        safe_steps = max(1, min(10, int(steps)))
        for _ in range(safe_steps):
            msg_idx = self.bus.total_messages()
            self.environment.advance_tick(self.resource_agent.resources)
            self._run_agent_pipeline()
            self._capture_new_events(msg_idx)
            self._persist_current_tick()
        return self.get_state()

    def live_tick(self, intensity: str = "DYNAMIC") -> Dict[str, Any]:
        msg_idx = self.bus.total_messages()
        outcome = self.environment.advance_live_weather_tick(
            self.resource_agent.resources, intensity=intensity
        )
        for hl in outcome["weather_highlights"]:
            self._add_live_event("WEATHER", hl["message"], hl["zone_id"])
        for zname in outcome["stabilized_zones"]:
            self._add_live_event(
                "STABILIZED", f"{zname} stabilized — rescue units returned to hub."
            )

        # If units were freed while zones are waiting in standby, re-trigger top standby zone
        force_zone_id: Optional[str] = None
        if outcome["freed_units"] and self.resource_agent.standby_queue:
            top_waiting = sorted(
                self.resource_agent.standby_queue,
                key=lambda x: float(x.get("utility_score", 0.0)),
                reverse=True,
            )[0]
            force_zone_id = top_waiting["zone_id"]

        self._run_agent_pipeline(force_zone_id=force_zone_id)
        self._capture_new_events(msg_idx)
        self._persist_current_tick()
        return self.get_state()

    def inject_manual_event(
        self,
        *,
        zone_id: str,
        rainfall_mm_hr: float,
        river_level_m: float,
        slope_instability_pct: float,
        road_blocked: bool,
        affected_population: Optional[int] = None,
    ) -> Dict[str, Any]:
        msg_idx = self.bus.total_messages()
        self.environment.inject_sensor_event(
            zone_id=zone_id,
            rainfall_mm_hr=rainfall_mm_hr,
            river_level_m=river_level_m,
            slope_instability_pct=slope_instability_pct,
            road_blocked=road_blocked,
            affected_population=affected_population,
        )
        self._add_live_event(
            "WEATHER",
            f"Manual sensor override on {self.environment.zones[zone_id].name}: Rain {rainfall_mm_hr:.0f} mm/h, River {river_level_m:.1f} m, Slope {slope_instability_pct:.0f}%",
            zone_id,
        )
        self._run_agent_pipeline(force_zone_id=zone_id)
        self._capture_new_events(msg_idx)
        self._persist_current_tick()
        return self.get_state()

    def get_state(self) -> Dict[str, Any]:
        metrics = self.environment.compute_performance_metrics(
            self.resource_agent.resources, self.bus.total_messages()
        )
        available_count = sum(
            1 for u in self.resource_agent.resources if u.status == "AVAILABLE"
        )
        deployed_count = sum(
            1 for u in self.resource_agent.resources if u.status == "DEPLOYED"
        )

        # Latest utility breakdowns sorted descending
        utility_list = sorted(
            [b.to_dict() for b in self.priority_agent.latest_breakdowns.values()],
            key=lambda x: x["total_utility"],
            reverse=True,
        )

        return {
            "run_id": self.run_id,
            "scenario_key": self.environment.scenario_key,
            "scenario_name": self.environment.scenario_name,
            "tick": self.environment.tick,
            "scenarios": list(SCENARIOS.values()),
            "zones": self.environment.get_zones_list(),
            "resources": self.resource_agent.get_resources_list(),
            "inventory_summary": self.resource_agent.get_inventory_summary(),
            "standby_queue": list(self.resource_agent.standby_queue),
            "kpis": {
                **metrics,
                "available_resources": available_count,
                "deployed_resources": deployed_count,
                "total_resources": len(self.resource_agent.resources),
            },
            "acl_messages": [m.to_dict() for m in self.bus.get_history()],
            "xai": {
                "monitor_traces": list(reversed(self.monitor_agent.reasoning_log)),
                "priority_traces": list(reversed(self.priority_agent.reasoning_log)),
                "resource_traces": list(reversed(self.resource_agent.reasoning_log)),
                "utility_breakdowns": utility_list,
            },
            "peas_summary": PEAS_SUMMARY,
            "live_events": list(reversed(self.live_events))[:20],
            "db_status": self.db.get_health_status(),
        }
