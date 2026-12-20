# Report & Viva Notes — Project 2: Intelligent Disaster Response & Emergency Coordination System

**Course:** EEI6320 / EES6320 – Intelligent Systems and Agent Technology (OUSL)  
**Student Registration No:** `622515242`  
**Use:** Concise structured blueprint for your max 5-page LearnOUSL Mini Project Report.

---

## 1. Problem Statement & Real-World Motivation
Sri Lanka faces recurring monsoon floods, flash floods, and hill-country landslides across districts such as **Ratnapura, Kalutara, Kandy, Badulla, and Kegalle**. During simultaneous multi-hazard events, Disaster Management Centre (DMC) coordinators must decide rapidly which district deserves scarce boats, excavators, ambulances, and relief trucks first—especially when roads are blocked and initial low-priority deployments exhaust hub capacity. This prototype models a **3-agent cooperative Multi-Agent System (MAS)** with transparent **White-Box Explainable AI (XAI)**, **FIPA-ACL messaging**, **Contract Net Protocol negotiation**, and persistent **SQL Server LocalDB** auditing.

---

## 2. PEAS Specification & Environment Classification

| PEAS Element | Specification in This Prototype |
|---|---|
| **Performance Measure (P)** | Response Rate (%), P1 Critical Coverage (%), Average Utility Addressed (%), Resource Utilization (%), Composite Overall Performance Score (%) |
| **Environment (E)** | 5 Sri Lankan districts (Ratnapura, Kandy, Badulla, Kalutara, Kegalle) with rainfall, river level, slope instability, population, road access, and constrained rescue hub inventory |
| **Actuators (A)** | FIPA-ACL messages (`INFORM`, `CFP`, `PROPOSE`, `ACCEPT-PROPOSAL`, `REJECT-PROPOSAL`, `REFUSE`), unit dispatch, priority reallocation, standby queueing |
| **Sensors (S)** | Simulated meteorological/geotechnical streams (`rainfall_mm_hr`, `river_level_m`, `slope_instability_pct`, `road_blocked`, population metrics) and live manual injection |

**Environment Properties:**
- **Partially Observable** (discrete zone snapshots, not full continuous telemetry)
- **Stochastic / Dynamic** (evolving storm readings, road blockages, live Q&A injections)
- **Sequential** (allocations at tick `t` constrain available resources at tick `t+1`)
- **Discrete** (synchronized simulation ticks)
- **Multi-Agent & Cooperative** (3 heterogeneous agents sharing `disaster-response-ontology-v1`)

---

## 3. Agent Architecture & Syllabus Mapping

| Agent | Agent Type | Core AI Technique | Code Module |
|---|---|---|---|
| `HazardMonitorAgent` | Model-Based Reflex / Perception | Forward-Chaining Symbolic IF-THEN Rules (`R1–R6`) + internal state for escalation detection & duplicate suppression | `backend/src/agents/monitor_agent.py` |
| `PriorityAssessmentAgent` | Utility-Based Reasoning (CNP Initiator) | Weighted multi-criteria utility (`35% Severity + 30% Population + 20% Vulnerability/Urgency + 15% Isolation`) + White-Box XAI trace | `backend/src/agents/priority_agent.py` |
| `ResourceCoordinatorAgent` | Goal-Based Planning & Negotiation (CNP Participant) | Constraint matching, ETA computation (+35 min road-block delay), priority reallocation (`P3/P2 → P1`), and standby queue fallback | `backend/src/agents/resource_agent.py` |

---

## 4. System Architecture & Contract Net Protocol Diagrams

### 4.1 Architecture Diagram
```mermaid
graph TD
    FE["React + Vite Frontend (Port 5173)<br/>4-Tab Operations & XAI Dashboard"]
    BE["FastAPI Backend (Port 8000)<br/>Auth (Admin@DMS.lk) + REST API"]
    ENV["DisasterEnvironment<br/>5 Sri Lankan Districts"]
    A1["HazardMonitorAgent<br/>(Symbolic IF-THEN)"]
    A2["PriorityAssessmentAgent<br/>(Utility XAI + CNP Initiator)"]
    A3["ResourceCoordinatorAgent<br/>(Allocation & Reallocation)"]
    BUS["FIPA-ACL MessageBus<br/>disaster-response-ontology-v1"]
    DB["SQL Server LocalDB<br/>DisasterResponseMAS (7 Tables)"]

    FE <-->|"HTTP / JSON (Bearer Token)"| BE
    BE --> ENV
    ENV -->|"Sensor Percepts"| A1
    A1 <--> BUS
    A2 <--> BUS
    A3 <--> BUS
    A3 -->|"Dispatch / Reallocate"| ENV
    BE <-->|"pyodbc (Integrated Security)"| DB
```

### 4.2 Contract Net Protocol Sequence (Preset 2 Shortage & Reallocation)
```mermaid
sequenceDiagram
    participant E as DisasterEnvironment
    participant A1 as HazardMonitorAgent
    participant A2 as PriorityAssessmentAgent
    participant A3 as ResourceCoordinatorAgent

    Note over E,A3: Tick 1 — Low-Priority Warnings Consume Scarce Units
    E->>A1: Kegalle slope=52% (WARNING), Kalutara river=5.6m (WARNING)
    A1->>A2: INFORM (R4_WARNING_LANDSLIDE, R5_WARNING_FLOOD)
    A2->>A3: CFP (Kegalle P3: Excavator; Kalutara P3: Boat)
    A3->>A2: PROPOSE (EXC-01, BOAT-01)
    A2->>A3: ACCEPT-PROPOSAL
    A3->>E: Dispatch EXC-01 -> Kegalle, BOAT-01 -> Kalutara
    A3->>A2: INFORM (DISPATCH_CONFIRMED)

    Note over E,A3: Tick 2 — Simultaneous P1 Crises Trigger Reallocation & Refusal
    E->>A1: Ratnapura Flash Flood, Badulla & Kandy Landslides (CRITICAL)
    A1->>A2: INFORM (Alerts)
    A2->>A3: CFP (Badulla P1: Excavator + Medical + Relief)
    A3->>A2: PROPOSE (Reallocation Plan: EXC-01 from Kegalle P3 -> Badulla P1)
    A2->>A3: ACCEPT-PROPOSAL (Approved strictly higher priority)
    A3->>E: Preempt EXC-01 from Kegalle -> Badulla
    A3->>A2: INFORM (DISPATCH_CONFIRMED)
    A2->>A3: CFP (Kandy P1: Excavator + Medical)
    A3->>A2: REFUSE (Resource exhaustion — added to standby queue)
```

---

## 5. Backend/Frontend Separation & LocalDB Schema
- **Authentication:** `Admin@DMS.lk` / `Admin@1234` stored with salted PBKDF2-HMAC-SHA256 hash in `dbo.Users`; stateless HMAC-SHA256 Bearer token secures all simulation endpoints.
- **Database (`(localdb)\MSSQLLocalDB` → `DisasterResponseMAS`):**
  1. `dbo.Users` — Operator accounts
  2. `dbo.SimulationRuns` — Run metadata & tick counter
  3. `dbo.ZoneSnapshots` — Per-tick sensor & status history across all 5 districts
  4. `dbo.ResourceInventory` — Live unit allocations & redeployability
  5. `dbo.ACLMessageLog` — Complete immutable FIPA-ACL message audit log
  6. `dbo.ReasoningTraces` — Persisted White-Box XAI decisions for all 3 agents
  7. `dbo.PerformanceMetrics` — Per-tick PEAS evaluation metrics

---

## 6. Test Scenarios & Verification Summary
- **Preset 1 (Southwest Monsoon Floods):** Verifies `R1/R3/R5` detection, utility ranking (Ratnapura `P1` above Kalutara `P2/P3`), and exact `INFORM → CFP → PROPOSE → ACCEPT-PROPOSAL → INFORM` flow.
- **Preset 2 (Multi-Hazard Crisis & Resource Shortage):** Verifies constrained pool behavior, **priority reallocation** of `EXC-01` from Kegalle (`P3`) to Badulla (`P1`), and **`REFUSE` + standby queue** for Kandy (`P1`).
- **Preset 3 (Escalating Storm):** Verifies calm → warning → critical → stabilization lifecycle across ticks.
- **Automated Tests:** 8/8 `pytest` tests in `backend/tests/test_mas.py` verify rule thresholds, duplicate suppression, exact utility math, ACL protocol ordering, reallocation/refusal, manual injection, PEAS bounds, and FastAPI authentication/endpoints.

---

## 7. 10 Likely Viva Q&A Questions (Code-Grounded)
1. **Why exactly 3 agents instead of more?**  
   Matches the recommended 2–3 agent decomposition (perception, utility-based decision/prioritization, goal-based resource coordination), keeping FIPA-ACL communication clean and avoiding unnecessary overhead.
2. **How is `HazardMonitorAgent` a *Model-Based* Reflex agent rather than a simple reflex agent?**  
   It maintains `previous_zone_state` per district (`(DisasterType, SeverityLevel)`), allowing it to detect severity escalations and suppress duplicate `INFORM` alerts when conditions are unchanged.
3. **Why use Symbolic IF-THEN rules instead of a black-box ML model?**  
   Emergency triage demands deterministic thresholds, zero training-data hallucinations, and auditability. Every alert explicitly cites the exact fired rule ID (e.g., `R2_CRITICAL_LANDSLIDE`).
4. **Explain the Utility Score formula in `PriorityAssessmentAgent`.**  
   `Utility = 0.35 × Severity + 0.30 × Population + 0.20 × Vulnerability/Urgency + 0.15 × Access Isolation`. Thresholds map scores to `P1 - Critical (≥72)`, `P2 - High (≥45)`, and `P3 - Medium (<45)`.
5. **How does the system provide White-Box Explainable AI (XAI)?**  
   All 3 agents emit structured `reasoning_log` entries persisted to `dbo.ReasoningTraces`: Agent 1 lists rule expressions fired, Agent 2 lists exact weighted criterion math plus comparative ranking rationale, and Agent 3 explains ETA, reallocation sources, or standby refusals.
6. **How is the Contract Net Protocol implemented?**  
   `PriorityAssessmentAgent` acts as Initiator sending `CFP` in descending utility order; `ResourceCoordinatorAgent` acts as Participant replying `PROPOSE` (normal or reallocation) or `REFUSE`. The initiator verifies priority invariants and replies `ACCEPT-PROPOSAL` or `REJECT-PROPOSAL`, ending with `INFORM` (`DISPATCH_CONFIRMED`).
7. **How do you prevent double-booking a rescue unit within the same simulation tick?**  
   `ResourceCoordinatorAgent` tracks `_tentatively_reserved` unit IDs during `process_cfps()`, clearing them only after proposals are committed or rejected.
8. **Under what exact condition does reallocation happen?**  
   Only when no `AVAILABLE` unit of the required type remains, the requesting zone is `P1 - Critical`, and a `DEPLOYED` redeployable unit sits on a strictly lower-priority zone (`P3` checked before `P2`). Agent 2 also validates `priority_rank(target) > priority_rank(source)` before sending `ACCEPT-PROPOSAL`.
9. **How is security handled for the separated backend and frontend?**  
   Passwords are stored as salted `PBKDF2-HMAC-SHA256` hashes (`120,000` iterations) in `dbo.Users`, and protected FastAPI routes require an HMAC-SHA256 signed expiring Bearer token.
10. **What happens in the database during a live simulation?**  
    Every reset, tick, and manual injection persists zone snapshots, live inventory, new FIPA-ACL messages, new XAI reasoning traces, and PEAS metrics into `(localdb)\MSSQLLocalDB` database `DisasterResponseMAS`.
