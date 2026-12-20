"""Configuration settings for the Disaster Response MAS backend."""

from __future__ import annotations

import os

import pyodbc

DB_SERVER: str = os.getenv("DMS_DB_SERVER", r"(localdb)\MSSQLLocalDB")
DB_NAME: str = os.getenv("DMS_DB_NAME", "DisasterResponseMAS")
USE_IN_MEMORY_DB: bool = os.getenv("DMS_USE_IN_MEMORY_DB", "0") == "1"

AUTH_SECRET: str = os.getenv(
    "DMS_AUTH_SECRET", "eei6320-disaster-mas-local-secret-622515242"
)
ADMIN_USERNAME: str = os.getenv("DMS_ADMIN_USERNAME", "Admin@DMS.lk")
ADMIN_PASSWORD: str = os.getenv("DMS_ADMIN_PASSWORD", "Admin@1234")
ADMIN_FULL_NAME: str = "DMC System Administrator"

CORS_ORIGINS: list[str] = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
]


def detect_odbc_driver() -> str:
    """Return the best installed SQL Server ODBC driver on this host."""
    installed = pyodbc.drivers()
    preferred = [
        "ODBC Driver 18 for SQL Server",
        "ODBC Driver 17 for SQL Server",
        "SQL Server",
    ]
    for driver in preferred:
        if driver in installed:
            return driver
    for driver in installed:
        if "SQL Server" in driver:
            return driver
    raise RuntimeError(
        "No SQL Server ODBC driver found. Installed drivers: "
        + (", ".join(installed) if installed else "none")
    )


def build_connection_string(database: str, driver: str | None = None) -> str:
    """Build a Windows Integrated Security ODBC connection string for LocalDB."""
    selected_driver = driver or detect_odbc_driver()
    if "Driver 18" in selected_driver:
        return (
            f"DRIVER={{{selected_driver}}};"
            f"SERVER={DB_SERVER};"
            f"DATABASE={database};"
            "Trusted_Connection=yes;"
            "Encrypt=yes;"
            "TrustServerCertificate=yes;"
            "Connection Timeout=10;"
        )
    return (
        f"DRIVER={{{selected_driver}}};"
        f"SERVER={DB_SERVER};"
        f"DATABASE={database};"
        "Trusted_Connection=yes;"
        "TrustServerCertificate=yes;"
        "Connection Timeout=10;"
    )
