from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from sqlalchemy import JSON as SQLJSON, DateTime, func
from sqlmodel import Column, Field, SQLModel


class CalibrationRecord(SQLModel, table=True):
    """One calibration run of a user, with the raw data it was computed from.

    The active record is mirrored into ``users.calibration`` (JSON string read by the frontend).
    """

    __tablename__ = "calibrations"

    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="users.id", index=True)
    created_at: Optional[datetime] = Field(
        default_factory=datetime.utcnow,
        sa_column=Column(DateTime(timezone=False), server_default=func.now()),
    )
    is_active: bool = Field(default=False)
    source: str = Field(default="procedure", max_length=50, description="'procedure' or 'legacy'")
    screen_width: Optional[float] = Field(default=None)
    screen_height: Optional[float] = Field(default=None)
    settings_json: Optional[Dict[str, Any]] = Field(
        default=None,
        sa_column=Column(SQLJSON),
        description="Calibration settings used for this run",
    )
    points_json: Optional[List[Dict[str, Any]]] = Field(
        default=None,
        sa_column=Column(SQLJSON),
        description="Per point: target, raw samples, timings, processed result",
    )
    affine_coefficients: Optional[Dict[str, Any]] = Field(default=None, sa_column=Column(SQLJSON))
    metrics_json: Optional[Dict[str, Any]] = Field(default=None, sa_column=Column(SQLJSON))


class CalibrationTest(SQLModel, table=True):
    """Accuracy test of a calibration: random targets, gaze corrected with the calibration."""

    __tablename__ = "calibration_tests"

    id: Optional[int] = Field(default=None, primary_key=True)
    calibration_id: int = Field(foreign_key="calibrations.id", index=True)
    user_id: int = Field(foreign_key="users.id", index=True)
    created_at: Optional[datetime] = Field(
        default_factory=datetime.utcnow,
        sa_column=Column(DateTime(timezone=False), server_default=func.now()),
    )
    screen_width: Optional[float] = Field(default=None)
    screen_height: Optional[float] = Field(default=None)
    settings_json: Optional[Dict[str, Any]] = Field(default=None, sa_column=Column(SQLJSON))
    points_json: Optional[List[Dict[str, Any]]] = Field(default=None, sa_column=Column(SQLJSON))
    metrics_json: Optional[Dict[str, Any]] = Field(default=None, sa_column=Column(SQLJSON))
