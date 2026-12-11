"""Strict Pydantic v2 schemas for Project APEX state, decisions, actions, and telemetry."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field, field_validator


class GameMode(str, Enum):
    MULTIPLAYER = "MULTIPLAYER"
    BATTLE_ROYALE = "BATTLE_ROYALE"


class AgentLifecycleState(str, Enum):
    IDLE = "IDLE"
    RUNNING = "RUNNING"
    PAUSED = "PAUSED"
    STOPPED = "STOPPED"
    EMERGENCY_STOPPED = "EMERGENCY_STOPPED"
    ERROR = "ERROR"


class ModuleHealth(str, Enum):
    OFFLINE = "OFFLINE"
    READY = "READY"
    ACTIVE = "ACTIVE"
    DEGRADED = "DEGRADED"
    ERROR = "ERROR"


class Vector3(BaseModel):
    x: float
    y: float
    z: float


class DetectedEntity(BaseModel):
    entity_id: str = Field(..., min_length=1, max_length=64)
    label: Literal["enemy", "teammate", "loot", "objective", "obstacle", "cover"]
    confidence: float = Field(..., ge=0.0, le=1.0)
    distance_m: float = Field(..., ge=0.0, le=2000.0)
    position: Optional[Vector3] = None


class SafeZoneState(BaseModel):
    center: Vector3
    radius_m: float = Field(..., gt=0.0)
    shrink_countdown_s: float = Field(..., ge=0.0)
    player_inside: bool


class GameStateSnapshot(BaseModel):
    """Unified game-state representation extracted by Visual Perception + Game State Intelligence."""

    session_id: str = Field(..., min_length=1, max_length=64)
    tick: int = Field(..., ge=0)
    mode: GameMode
    health: float = Field(..., ge=0.0, le=100.0)
    armor: float = Field(0.0, ge=0.0, le=100.0)
    ammo_in_mag: int = Field(..., ge=0, le=500)
    ammo_reserve: int = Field(..., ge=0, le=2000)
    position: Vector3
    current_objective: str = Field(..., min_length=1, max_length=256)
    visible_entities: List[DetectedEntity] = Field(default_factory=list)
    safe_zone: Optional[SafeZoneState] = None
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class TacticalDirective(BaseModel):
    """Strict structured JSON schema enforced on Groq high-level tactical decisions."""

    strategy: Literal[
        "ENGAGE",
        "TAKE_COVER",
        "RELOAD",
        "HEAL",
        "LOOT",
        "ROTATE_SAFE_ZONE",
        "CAPTURE_OBJECTIVE",
        "HOLD_POSITION",
        "RETREAT",
    ]
    priority: int = Field(..., ge=1, le=5)
    target_objective: str = Field(..., min_length=1, max_length=256)
    risk_level: Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"]
    reasoning: str = Field(..., min_length=5, max_length=500)
    confidence: float = Field(..., ge=0.0, le=1.0)


class AgentAction(BaseModel):
    """Validated simulator action command emitted by the Autonomous Controller."""

    action_type: Literal[
        "MOVE",
        "LOOK",
        "FIRE",
        "RELOAD",
        "USE_MEDKIT",
        "INTERACT",
        "CROUCH",
        "JUMP",
        "IDLE",
    ]
    move_vector: Vector3 = Field(default_factory=lambda: Vector3(x=0.0, y=0.0, z=0.0))
    look_delta_yaw: float = Field(0.0, ge=-180.0, le=180.0)
    look_delta_pitch: float = Field(0.0, ge=-90.0, le=90.0)
    duration_ms: int = Field(50, ge=10, le=2000)

    @field_validator("move_vector")
    @classmethod
    def validate_move_bounds(cls, v: Vector3) -> Vector3:
        if not (-1.0 <= v.x <= 1.0 and -1.0 <= v.y <= 1.0 and -1.0 <= v.z <= 1.0):
            raise ValueError("move_vector components must be normalized within [-1.0, 1.0]")
        return v


class AgentStartRequest(BaseModel):
    mode: GameMode = GameMode.MULTIPLAYER
    simulator_endpoint: str = Field(default="ws://127.0.0.1:9001/sim", min_length=5, max_length=256)
    objective: str = Field(default="Secure primary zone", min_length=1, max_length=256)


class EmergencyStopRequest(BaseModel):
    reason: str = Field(default="Operator triggered emergency stop", min_length=1, max_length=256)


class AgentStatusResponse(BaseModel):
    session_id: Optional[str] = None
    lifecycle_state: AgentLifecycleState
    mode: GameMode
    emergency_stop_active: bool
    perception_status: ModuleHealth
    decision_engine_status: ModuleHealth
    navigation_status: ModuleHealth
    controller_status: ModuleHealth
    current_objective: str
    health: float
    armor: float
    ammo_in_mag: int
    ammo_reserve: int
    updated_at: datetime


class DecisionLogEntry(BaseModel):
    id: Optional[int] = None
    session_id: str
    source: Literal["GROQ_STRATEGIC", "LOCAL_REALTIME", "RL_POLICY"]
    directive: TacticalDirective
    latency_ms: float = Field(..., ge=0.0)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class TrainingEpisodeCreate(BaseModel):
    episode_number: int = Field(..., ge=1)
    mode: GameMode
    total_reward: float
    steps: int = Field(..., ge=1)
    mission_completed: bool
    model_version: str = Field(..., min_length=1, max_length=64)
    metrics: Dict[str, Any] = Field(default_factory=dict)


class TrainingEpisodeRecord(TrainingEpisodeCreate):
    id: int
    created_at: datetime


class ErrorLogRecord(BaseModel):
    id: int
    component: str
    severity: Literal["WARNING", "ERROR", "CRITICAL"]
    message: str
    created_at: datetime
