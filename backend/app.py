"""FastAPI REST server for the Disaster Response Multi-Agent System.

Exposes authenticated endpoints for:
- Health & SQL Server LocalDB status
- Operator authentication (default: Admin@DMS.lk / Admin@1234)
- Scenario control (Preset 1, 2, 3), tick stepping, and live sensor injection
- FIPA-ACL message log filtering & historical simulation runs
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Any, Dict, Optional

from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from src.auth import create_access_token, verify_access_token, verify_password
from src.config import CORS_ORIGINS, USE_IN_MEMORY_DB
from src.coordinator import SimulationCoordinator
from src.database import DatabaseManager
from src.environment import SCENARIOS


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=150)
    password: str = Field(..., min_length=4, max_length=128)


class ResetRequest(BaseModel):
    scenario_key: str = Field(default="preset_1")


class StepRequest(BaseModel):
    steps: int = Field(default=1, ge=1, le=10)


class LiveTickRequest(BaseModel):
    intensity: str = Field(default="DYNAMIC", max_length=20)


class InjectEventRequest(BaseModel):
    zone_id: str = Field(..., min_length=2, max_length=10)
    rainfall_mm_hr: float = Field(..., ge=0.0, le=300.0)
    river_level_m: float = Field(..., ge=0.0, le=20.0)
    slope_instability_pct: float = Field(..., ge=0.0, le=100.0)
    road_blocked: bool = False
    affected_population: Optional[int] = Field(default=None, ge=0, le=200000)


db_manager = DatabaseManager(use_in_memory=USE_IN_MEMORY_DB)
coordinator: Optional[SimulationCoordinator] = None


@asynccontextmanager
async def lifespan(_app: FastAPI):
    global coordinator
    db_manager.initialize()
    coordinator = SimulationCoordinator(db_manager, default_scenario="preset_1")
    yield


app = FastAPI(
    title="Intelligent Disaster Response & Emergency Coordination System (EEI6320/EES6320)",
    description="Multi-Agent System (3 Cooperating Agents) with FIPA-ACL, Contract Net Protocol & SQL Server LocalDB",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _get_coordinator() -> SimulationCoordinator:
    global coordinator
    if coordinator is None:
        db_manager.initialize()
        coordinator = SimulationCoordinator(db_manager, default_scenario="preset_1")
    return coordinator


def require_user(
    authorization: Optional[str] = Header(default=None),
) -> Dict[str, Any]:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Authentication required.")
    token = authorization.split(" ", 1)[1].strip()
    payload = verify_access_token(token)
    if not payload:
        raise HTTPException(status_code=401, detail="Invalid or expired token.")
    return {
        "username": payload["sub"],
        "full_name": payload.get("full_name", payload["sub"]),
        "role": payload.get("role", "ADMIN"),
    }


@app.get("/api/health")
def health() -> Dict[str, Any]:
    return {
        "status": "ok",
        "service": "disaster-response-mas-backend",
        "database": db_manager.get_health_status(),
    }


@app.post("/api/auth/login")
def login(body: LoginRequest) -> Dict[str, Any]:
    user = db_manager.get_user_by_username(body.username)
    if not user or not verify_password(body.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Invalid username or password.")
    token = create_access_token(user)
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "username": user["username"],
            "full_name": user["full_name"],
            "role": user["role"],
        },
    }


@app.get("/api/auth/me")
def me(user: Dict[str, Any] = Depends(require_user)) -> Dict[str, Any]:
    return {"user": user}


@app.post("/api/auth/logout")
def logout(_user: Dict[str, Any] = Depends(require_user)) -> Dict[str, str]:
    return {"status": "signed_out"}


@app.get("/api/scenarios")
def list_scenarios(_user: Dict[str, Any] = Depends(require_user)) -> Dict[str, Any]:
    return {"scenarios": list(SCENARIOS.values())}


@app.get("/api/state")
def get_state(_user: Dict[str, Any] = Depends(require_user)) -> Dict[str, Any]:
    return _get_coordinator().get_state()


@app.post("/api/simulation/reset")
def reset_simulation(
    body: ResetRequest,
    _user: Dict[str, Any] = Depends(require_user),
) -> Dict[str, Any]:
    try:
        return _get_coordinator().reset_scenario(body.scenario_key)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/simulation/step")
def step_simulation(
    body: StepRequest,
    _user: Dict[str, Any] = Depends(require_user),
) -> Dict[str, Any]:
    return _get_coordinator().step(steps=body.steps)


@app.post("/api/simulation/live-tick")
def live_tick_simulation(
    body: LiveTickRequest,
    _user: Dict[str, Any] = Depends(require_user),
) -> Dict[str, Any]:
    return _get_coordinator().live_tick(intensity=body.intensity)


@app.post("/api/simulation/inject")
def inject_sensor_event(
    body: InjectEventRequest,
    _user: Dict[str, Any] = Depends(require_user),
) -> Dict[str, Any]:
    try:
        return _get_coordinator().inject_manual_event(
            zone_id=body.zone_id.upper(),
            rainfall_mm_hr=body.rainfall_mm_hr,
            river_level_m=body.river_level_m,
            slope_instability_pct=body.slope_instability_pct,
            road_blocked=body.road_blocked,
            affected_population=body.affected_population,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/messages")
def get_messages(
    agent: Optional[str] = Query(default="ALL"),
    performative: Optional[str] = Query(default="ALL"),
    _user: Dict[str, Any] = Depends(require_user),
) -> Dict[str, Any]:
    coord = _get_coordinator()
    messages = coord.bus.get_history(agent=agent, performative=performative)
    return {
        "run_id": coord.run_id,
        "count": len(messages),
        "messages": [m.to_dict() for m in messages],
    }


@app.get("/api/runs")
def get_runs(_user: Dict[str, Any] = Depends(require_user)) -> Dict[str, Any]:
    return {"runs": db_manager.list_runs(limit=15)}
