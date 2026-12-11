"""Thread-safe runtime state manager for the autonomous agent lifecycle."""

from __future__ import annotations

import threading
import uuid
from datetime import datetime, timezone
from typing import Optional

from app.models.schemas import (
    AgentLifecycleState,
    AgentStatusResponse,
    GameMode,
    GameStateSnapshot,
    ModuleHealth,
)


class AgentRuntimeManager:
    """Tracks current agent lifecycle, module health, telemetry, and emergency stop state."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.session_id: Optional[str] = None
        self.lifecycle_state: AgentLifecycleState = AgentLifecycleState.IDLE
        self.mode: GameMode = GameMode.MULTIPLAYER
        self.emergency_stop_active: bool = False
        self.perception_status: ModuleHealth = ModuleHealth.READY
        self.decision_engine_status: ModuleHealth = ModuleHealth.READY
        self.navigation_status: ModuleHealth = ModuleHealth.READY
        self.controller_status: ModuleHealth = ModuleHealth.READY
        self.current_objective: str = "Standby"
        self.health: float = 100.0
        self.armor: float = 100.0
        self.ammo_in_mag: int = 30
        self.ammo_reserve: int = 120
        self.last_snapshot: Optional[GameStateSnapshot] = None
        self.updated_at: datetime = datetime.now(timezone.utc)

    def start(self, mode: GameMode, objective: str) -> str:
        with self._lock:
            self.session_id = f"apex-{uuid.uuid4().hex[:12]}"
            self.mode = mode
            self.current_objective = objective
            self.emergency_stop_active = False
            self.lifecycle_state = AgentLifecycleState.RUNNING
            self.perception_status = ModuleHealth.ACTIVE
            self.decision_engine_status = ModuleHealth.ACTIVE
            self.navigation_status = ModuleHealth.ACTIVE
            self.controller_status = ModuleHealth.ACTIVE
            self.updated_at = datetime.now(timezone.utc)
            return self.session_id

    def pause(self) -> None:
        with self._lock:
            if self.lifecycle_state == AgentLifecycleState.RUNNING:
                self.lifecycle_state = AgentLifecycleState.PAUSED
                self.controller_status = ModuleHealth.READY
                self.updated_at = datetime.now(timezone.utc)

    def stop(self) -> Optional[str]:
        with self._lock:
            sid = self.session_id
            self.lifecycle_state = AgentLifecycleState.STOPPED
            self.perception_status = ModuleHealth.READY
            self.decision_engine_status = ModuleHealth.READY
            self.navigation_status = ModuleHealth.READY
            self.controller_status = ModuleHealth.READY
            self.updated_at = datetime.now(timezone.utc)
            return sid

    def trigger_emergency_stop(self) -> Optional[str]:
        with self._lock:
            sid = self.session_id
            self.emergency_stop_active = True
            self.lifecycle_state = AgentLifecycleState.EMERGENCY_STOPPED
            self.perception_status = ModuleHealth.OFFLINE
            self.decision_engine_status = ModuleHealth.OFFLINE
            self.navigation_status = ModuleHealth.OFFLINE
            self.controller_status = ModuleHealth.OFFLINE
            self.updated_at = datetime.now(timezone.utc)
            return sid

    def update_from_snapshot(self, snap: GameStateSnapshot) -> None:
        with self._lock:
            self.last_snapshot = snap
            self.mode = snap.mode
            self.health = snap.health
            self.armor = snap.armor
            self.ammo_in_mag = snap.ammo_in_mag
            self.ammo_reserve = snap.ammo_reserve
            self.current_objective = snap.current_objective
            self.updated_at = datetime.now(timezone.utc)

    def snapshot(self) -> AgentStatusResponse:
        with self._lock:
            return AgentStatusResponse(
                session_id=self.session_id,
                lifecycle_state=self.lifecycle_state,
                mode=self.mode,
                emergency_stop_active=self.emergency_stop_active,
                perception_status=self.perception_status,
                decision_engine_status=self.decision_engine_status,
                navigation_status=self.navigation_status,
                controller_status=self.controller_status,
                current_objective=self.current_objective,
                health=self.health,
                armor=self.armor,
                ammo_in_mag=self.ammo_in_mag,
                ammo_reserve=self.ammo_reserve,
                updated_at=self.updated_at,
            )
