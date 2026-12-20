"""SQL Server LocalDB persistence manager (with optional in-memory mode for tests).

Auto-creates the `DisasterResponseMAS` database on `(localdb)\\MSSQLLocalDB`
and manages 7 relational tables:
  1. Users
  2. SimulationRuns
  3. ZoneSnapshots
  4. ResourceInventory
  5. ACLMessageLog
  6. ReasoningTraces
  7. PerformanceMetrics
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import pyodbc

from .auth import hash_password
from .config import (
    ADMIN_FULL_NAME,
    ADMIN_PASSWORD,
    ADMIN_USERNAME,
    DB_NAME,
    DB_SERVER,
    build_connection_string,
    detect_odbc_driver,
)


SCHEMA_TABLES_SQL = [
    """
    IF OBJECT_ID(N'dbo.Users', N'U') IS NULL
    CREATE TABLE dbo.Users (
        user_id INT IDENTITY(1,1) PRIMARY KEY,
        username NVARCHAR(150) NOT NULL UNIQUE,
        password_hash NVARCHAR(256) NOT NULL,
        full_name NVARCHAR(150) NOT NULL,
        role NVARCHAR(50) NOT NULL,
        created_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME()
    );
    """,
    """
    IF OBJECT_ID(N'dbo.SimulationRuns', N'U') IS NULL
    CREATE TABLE dbo.SimulationRuns (
        run_id NVARCHAR(64) NOT NULL PRIMARY KEY,
        scenario_key NVARCHAR(50) NOT NULL,
        scenario_name NVARCHAR(150) NOT NULL,
        current_tick INT NOT NULL DEFAULT 0,
        status NVARCHAR(30) NOT NULL,
        created_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
        updated_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME()
    );
    """,
    """
    IF OBJECT_ID(N'dbo.ZoneSnapshots', N'U') IS NULL
    CREATE TABLE dbo.ZoneSnapshots (
        id INT IDENTITY(1,1) PRIMARY KEY,
        run_id NVARCHAR(64) NOT NULL,
        tick INT NOT NULL,
        zone_id NVARCHAR(20) NOT NULL,
        zone_name NVARCHAR(100) NOT NULL,
        rainfall_mm_hr FLOAT NOT NULL,
        river_level_m FLOAT NOT NULL,
        slope_instability_pct FLOAT NOT NULL,
        affected_population INT NOT NULL,
        vulnerable_population INT NOT NULL,
        road_blocked BIT NOT NULL,
        detected_disaster NVARCHAR(40) NOT NULL,
        severity NVARCHAR(20) NOT NULL,
        zone_status NVARCHAR(20) NOT NULL,
        priority_tier NVARCHAR(30) NULL,
        utility_score FLOAT NOT NULL,
        assigned_units_json NVARCHAR(MAX) NOT NULL,
        estimated_eta_min INT NULL
    );
    """,
    """
    IF OBJECT_ID(N'dbo.ResourceInventory', N'U') IS NULL
    CREATE TABLE dbo.ResourceInventory (
        id INT IDENTITY(1,1) PRIMARY KEY,
        run_id NVARCHAR(64) NOT NULL,
        unit_id NVARCHAR(30) NOT NULL,
        resource_type NVARCHAR(80) NOT NULL,
        status NVARCHAR(20) NOT NULL,
        assigned_zone_id NVARCHAR(20) NULL,
        assigned_zone_priority NVARCHAR(30) NULL,
        eta_min INT NULL,
        is_redeployable BIT NOT NULL,
        updated_tick INT NOT NULL
    );
    """,
    """
    IF OBJECT_ID(N'dbo.ACLMessageLog', N'U') IS NULL
    CREATE TABLE dbo.ACLMessageLog (
        id INT IDENTITY(1,1) PRIMARY KEY,
        run_id NVARCHAR(64) NOT NULL,
        message_id NVARCHAR(30) NOT NULL,
        tick INT NOT NULL,
        timestamp NVARCHAR(40) NOT NULL,
        performative NVARCHAR(30) NOT NULL,
        sender NVARCHAR(80) NOT NULL,
        receiver NVARCHAR(80) NOT NULL,
        ontology NVARCHAR(80) NOT NULL,
        conversation_id NVARCHAR(64) NOT NULL,
        content_json NVARCHAR(MAX) NOT NULL
    );
    """,
    """
    IF OBJECT_ID(N'dbo.ReasoningTraces', N'U') IS NULL
    CREATE TABLE dbo.ReasoningTraces (
        id INT IDENTITY(1,1) PRIMARY KEY,
        run_id NVARCHAR(64) NOT NULL,
        tick INT NOT NULL,
        agent_name NVARCHAR(80) NOT NULL,
        trace_type NVARCHAR(40) NOT NULL,
        zone_id NVARCHAR(20) NULL,
        summary NVARCHAR(500) NOT NULL,
        details_json NVARCHAR(MAX) NOT NULL
    );
    """,
    """
    IF OBJECT_ID(N'dbo.PerformanceMetrics', N'U') IS NULL
    CREATE TABLE dbo.PerformanceMetrics (
        id INT IDENTITY(1,1) PRIMARY KEY,
        run_id NVARCHAR(64) NOT NULL,
        tick INT NOT NULL,
        active_emergencies INT NOT NULL,
        p1_count INT NOT NULL,
        response_rate_pct FLOAT NOT NULL,
        p1_coverage_pct FLOAT NOT NULL,
        avg_utility_addressed FLOAT NOT NULL,
        resource_utilization_pct FLOAT NOT NULL,
        overall_performance_score FLOAT NOT NULL,
        total_acl_messages INT NOT NULL
    );
    """,
]


class DatabaseManager:
    """Manages SQL Server LocalDB connectivity, schema setup, and persistence."""

    def __init__(self, use_in_memory: bool = False) -> None:
        self.use_in_memory = use_in_memory
        self.server = DB_SERVER
        self.database = DB_NAME
        self.driver: Optional[str] = None
        self.connected: bool = False
        self.last_error: Optional[str] = None

        # In-memory mirrors used only when use_in_memory=True (unit tests)
        self._mem_users: Dict[str, Dict[str, Any]] = {}
        self._mem_runs: Dict[str, Dict[str, Any]] = {}
        self._mem_zones: List[Dict[str, Any]] = []
        self._mem_resources: Dict[str, List[Dict[str, Any]]] = {}
        self._mem_messages: List[Dict[str, Any]] = []
        self._mem_traces: List[Dict[str, Any]] = []
        self._mem_metrics: List[Dict[str, Any]] = []

    def _connect(self, database: str, autocommit: bool = False) -> pyodbc.Connection:
        conn_str = build_connection_string(database, self.driver)
        return pyodbc.connect(conn_str, autocommit=autocommit)

    def initialize(self) -> None:
        """Create database/tables idempotently and seed default admin account."""
        if self.use_in_memory:
            self.driver = "IN-MEMORY-TEST"
            self.connected = True
            self._seed_default_admin()
            return

        self.driver = detect_odbc_driver()
        try:
            with self._connect("master", autocommit=True) as master_conn:
                cursor = master_conn.cursor()
                cursor.execute(
                    f"IF DB_ID(N'{self.database}') IS NULL "
                    f"CREATE DATABASE [{self.database}];"
                )

            with self._connect(self.database, autocommit=True) as db_conn:
                cursor = db_conn.cursor()
                for ddl in SCHEMA_TABLES_SQL:
                    cursor.execute(ddl)

            self._seed_default_admin()
            self.connected = True
            self.last_error = None
        except Exception as exc:
            self.connected = False
            self.last_error = str(exc)
            raise

    def _seed_default_admin(self) -> None:
        existing = self.get_user_by_username(ADMIN_USERNAME)
        if existing:
            return
        password_hash = hash_password(ADMIN_PASSWORD)
        if self.use_in_memory:
            self._mem_users[ADMIN_USERNAME.lower()] = {
                "user_id": 1,
                "username": ADMIN_USERNAME,
                "password_hash": password_hash,
                "full_name": ADMIN_FULL_NAME,
                "role": "ADMIN",
                "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            }
            return

        with self._connect(self.database) as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT INTO dbo.Users (username, password_hash, full_name, role)
                VALUES (?, ?, ?, ?)
                """,
                (ADMIN_USERNAME, password_hash, ADMIN_FULL_NAME, "ADMIN"),
            )
            conn.commit()

    def get_user_by_username(self, username: str) -> Optional[Dict[str, Any]]:
        if self.use_in_memory:
            return self._mem_users.get(username.strip().lower())

        with self._connect(self.database) as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT user_id, username, password_hash, full_name, role, created_at
                FROM dbo.Users
                WHERE LOWER(username) = LOWER(?)
                """,
                (username.strip(),),
            )
            row = cursor.fetchone()
            if not row:
                return None
            return {
                "user_id": row[0],
                "username": row[1],
                "password_hash": row[2],
                "full_name": row[3],
                "role": row[4],
                "created_at": row[5].isoformat() if row[5] else None,
            }

    def create_run(self, run_id: str, scenario_key: str, scenario_name: str) -> None:
        now_iso = datetime.now(timezone.utc).isoformat(timespec="seconds")
        if self.use_in_memory:
            self._mem_runs[run_id] = {
                "run_id": run_id,
                "scenario_key": scenario_key,
                "scenario_name": scenario_name,
                "current_tick": 0,
                "status": "ACTIVE",
                "created_at": now_iso,
                "updated_at": now_iso,
            }
            return

        with self._connect(self.database) as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT INTO dbo.SimulationRuns
                    (run_id, scenario_key, scenario_name, current_tick, status)
                VALUES (?, ?, ?, 0, 'ACTIVE')
                """,
                (run_id, scenario_key, scenario_name),
            )
            conn.commit()

    def update_run_tick(self, run_id: str, current_tick: int, status: str = "ACTIVE") -> None:
        if self.use_in_memory:
            if run_id in self._mem_runs:
                self._mem_runs[run_id]["current_tick"] = current_tick
                self._mem_runs[run_id]["status"] = status
                self._mem_runs[run_id]["updated_at"] = datetime.now(
                    timezone.utc
                ).isoformat(timespec="seconds")
            return

        with self._connect(self.database) as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                UPDATE dbo.SimulationRuns
                SET current_tick = ?, status = ?, updated_at = SYSUTCDATETIME()
                WHERE run_id = ?
                """,
                (current_tick, status, run_id),
            )
            conn.commit()

    def save_zone_snapshots(
        self, run_id: str, tick: int, zones: List[Dict[str, Any]]
    ) -> None:
        if self.use_in_memory:
            for z in zones:
                self._mem_zones.append({"run_id": run_id, "tick": tick, **z})
            return

        with self._connect(self.database) as conn:
            cursor = conn.cursor()
            for z in zones:
                cursor.execute(
                    """
                    INSERT INTO dbo.ZoneSnapshots (
                        run_id, tick, zone_id, zone_name, rainfall_mm_hr,
                        river_level_m, slope_instability_pct, affected_population,
                        vulnerable_population, road_blocked, detected_disaster,
                        severity, zone_status, priority_tier, utility_score,
                        assigned_units_json, estimated_eta_min
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        run_id,
                        tick,
                        z["zone_id"],
                        z["name"],
                        float(z["rainfall_mm_hr"]),
                        float(z["river_level_m"]),
                        float(z["slope_instability_pct"]),
                        int(z["affected_population"]),
                        int(z["vulnerable_population"]),
                        1 if z["road_blocked"] else 0,
                        z["detected_disaster"],
                        z["severity"],
                        z["status"],
                        z["priority_tier"],
                        float(z["utility_score"]),
                        json.dumps(z["assigned_units"]),
                        z["estimated_eta_min"],
                    ),
                )
            conn.commit()

    def save_resource_inventory(
        self, run_id: str, tick: int, resources: List[Dict[str, Any]]
    ) -> None:
        if self.use_in_memory:
            self._mem_resources[run_id] = [
                {"run_id": run_id, "updated_tick": tick, **r} for r in resources
            ]
            return

        with self._connect(self.database) as conn:
            cursor = conn.cursor()
            cursor.execute(
                "DELETE FROM dbo.ResourceInventory WHERE run_id = ?", (run_id,)
            )
            for r in resources:
                cursor.execute(
                    """
                    INSERT INTO dbo.ResourceInventory (
                        run_id, unit_id, resource_type, status,
                        assigned_zone_id, assigned_zone_priority,
                        eta_min, is_redeployable, updated_tick
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        run_id,
                        r["unit_id"],
                        r["resource_type"],
                        r["status"],
                        r["assigned_zone_id"],
                        r["assigned_zone_priority"],
                        r["eta_min"],
                        1 if r["is_redeployable"] else 0,
                        tick,
                    ),
                )
            conn.commit()

    def save_acl_messages(self, run_id: str, messages: List[Dict[str, Any]]) -> None:
        if not messages:
            return
        if self.use_in_memory:
            for m in messages:
                self._mem_messages.append({"run_id": run_id, **m})
            return

        with self._connect(self.database) as conn:
            cursor = conn.cursor()
            for m in messages:
                cursor.execute(
                    """
                    INSERT INTO dbo.ACLMessageLog (
                        run_id, message_id, tick, timestamp, performative,
                        sender, receiver, ontology, conversation_id, content_json
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        run_id,
                        m["message_id"],
                        int(m["tick"]),
                        m["timestamp"],
                        m["performative"],
                        m["sender"],
                        m["receiver"],
                        m["ontology"],
                        m["conversation_id"],
                        json.dumps(m["content"]),
                    ),
                )
            conn.commit()

    def save_reasoning_traces(
        self, run_id: str, traces: List[Dict[str, Any]]
    ) -> None:
        if not traces:
            return
        if self.use_in_memory:
            for t in traces:
                self._mem_traces.append({"run_id": run_id, **t})
            return

        with self._connect(self.database) as conn:
            cursor = conn.cursor()
            for t in traces:
                cursor.execute(
                    """
                    INSERT INTO dbo.ReasoningTraces (
                        run_id, tick, agent_name, trace_type,
                        zone_id, summary, details_json
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        run_id,
                        int(t["tick"]),
                        t["agent_name"],
                        t["trace_type"],
                        t.get("zone_id"),
                        str(t["summary"])[:500],
                        json.dumps(t.get("details", {})),
                    ),
                )
            conn.commit()

    def save_performance_metrics(
        self, run_id: str, tick: int, metrics: Dict[str, Any]
    ) -> None:
        if self.use_in_memory:
            self._mem_metrics.append({"run_id": run_id, "tick": tick, **metrics})
            return

        with self._connect(self.database) as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT INTO dbo.PerformanceMetrics (
                    run_id, tick, active_emergencies, p1_count,
                    response_rate_pct, p1_coverage_pct, avg_utility_addressed,
                    resource_utilization_pct, overall_performance_score,
                    total_acl_messages
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run_id,
                    tick,
                    int(metrics["active_emergencies"]),
                    int(metrics["p1_count"]),
                    float(metrics["response_rate_pct"]),
                    float(metrics["p1_coverage_pct"]),
                    float(metrics["avg_utility_addressed"]),
                    float(metrics["resource_utilization_pct"]),
                    float(metrics["overall_performance_score"]),
                    int(metrics["total_acl_messages"]),
                ),
            )
            conn.commit()

    def list_runs(self, limit: int = 15) -> List[Dict[str, Any]]:
        if self.use_in_memory:
            runs = list(self._mem_runs.values())
            runs.sort(key=lambda r: r["created_at"], reverse=True)
            return runs[:limit]

        with self._connect(self.database) as conn:
            cursor = conn.cursor()
            cursor.execute(
                f"""
                SELECT TOP ({int(limit)})
                    run_id, scenario_key, scenario_name, current_tick,
                    status, created_at, updated_at
                FROM dbo.SimulationRuns
                ORDER BY created_at DESC
                """
            )
            return [
                {
                    "run_id": r[0],
                    "scenario_key": r[1],
                    "scenario_name": r[2],
                    "current_tick": r[3],
                    "status": r[4],
                    "created_at": r[5].isoformat() if r[5] else None,
                    "updated_at": r[6].isoformat() if r[6] else None,
                }
                for r in cursor.fetchall()
            ]

    def get_messages_for_run(
        self,
        run_id: str,
        agent: Optional[str] = None,
        performative: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        if self.use_in_memory:
            rows = [m for m in self._mem_messages if m["run_id"] == run_id]
            if agent and agent != "ALL":
                rows = [
                    m for m in rows if m["sender"] == agent or m["receiver"] == agent
                ]
            if performative and performative != "ALL":
                rows = [m for m in rows if m["performative"] == performative]
            return rows

        clauses = ["run_id = ?"]
        params: List[Any] = [run_id]
        if agent and agent != "ALL":
            clauses.append("(sender = ? OR receiver = ?)")
            params.extend([agent, agent])
        if performative and performative != "ALL":
            clauses.append("performative = ?")
            params.append(performative)
        where_sql = " AND ".join(clauses)
        with self._connect(self.database) as conn:
            cursor = conn.cursor()
            cursor.execute(
                f"""
                SELECT message_id, tick, timestamp, performative, sender,
                       receiver, ontology, conversation_id, content_json
                FROM dbo.ACLMessageLog
                WHERE {where_sql}
                ORDER BY id ASC
                """,
                tuple(params),
            )
            return [
                {
                    "message_id": r[0],
                    "tick": r[1],
                    "timestamp": r[2],
                    "performative": r[3],
                    "sender": r[4],
                    "receiver": r[5],
                    "ontology": r[6],
                    "conversation_id": r[7],
                    "content": json.loads(r[8]) if r[8] else {},
                }
                for r in cursor.fetchall()
            ]

    def get_health_status(self) -> Dict[str, Any]:
        table_counts: Dict[str, int] = {}
        if self.use_in_memory:
            table_counts = {
                "Users": len(self._mem_users),
                "SimulationRuns": len(self._mem_runs),
                "ZoneSnapshots": len(self._mem_zones),
                "ResourceInventory": sum(len(v) for v in self._mem_resources.values()),
                "ACLMessageLog": len(self._mem_messages),
                "ReasoningTraces": len(self._mem_traces),
                "PerformanceMetrics": len(self._mem_metrics),
            }
            return {
                "connected": self.connected,
                "mode": "in-memory",
                "server": "in-memory",
                "database": "in-memory-test",
                "driver": self.driver,
                "table_counts": table_counts,
            }

        try:
            with self._connect(self.database) as conn:
                cursor = conn.cursor()
                for table in (
                    "Users",
                    "SimulationRuns",
                    "ZoneSnapshots",
                    "ResourceInventory",
                    "ACLMessageLog",
                    "ReasoningTraces",
                    "PerformanceMetrics",
                ):
                    cursor.execute(f"SELECT COUNT(*) FROM dbo.{table}")
                    table_counts[table] = int(cursor.fetchone()[0])
            self.connected = True
            self.last_error = None
        except Exception as exc:
            self.connected = False
            self.last_error = str(exc)

        return {
            "connected": self.connected,
            "mode": "sql-server-localdb",
            "server": self.server,
            "database": self.database,
            "driver": self.driver,
            "table_counts": table_counts,
            "error": self.last_error,
        }
