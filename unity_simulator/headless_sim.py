"""Headless Python FPS Arena Simulator mirroring the Unity C# simulator contract.

Enables full Phase 2+ simulation, RL training, and Termux testing without a Unity GUI.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import List, Optional

from app.models.schemas import (
    AgentAction,
    DetectedEntity,
    GameMode,
    GameStateSnapshot,
    SafeZoneState,
    Vector3,
)


@dataclass
class HeadlessFpsSimulator:
    """Deterministic 20 Hz FPS sandbox supporting Multiplayer and Battle Royale modes."""

    session_id: str = "headless-sim-001"
    mode: GameMode = GameMode.MULTIPLAYER
    tick: int = 0
    health: float = 100.0
    armor: float = 50.0
    ammo_in_mag: int = 30
    ammo_reserve: int = 120
    mag_capacity: int = 30
    medkits: int = 2
    move_speed: float = 6.0

    position: Vector3 = field(default_factory=lambda: Vector3(x=0.0, y=0.0, z=0.0))
    yaw_deg: float = 0.0
    pitch_deg: float = 0.0

    # Multiplayer objective state
    objective_pos: Vector3 = field(default_factory=lambda: Vector3(x=0.0, y=0.0, z=20.0))
    capture_progress: float = 0.0
    mission_completed: bool = False

    # Battle Royale safe-zone state
    safe_zone_center: Vector3 = field(default_factory=lambda: Vector3(x=0.0, y=0.0, z=0.0))
    safe_zone_radius: float = 100.0
    min_safe_zone_radius: float = 15.0
    shrink_rate_per_s: float = 1.0

    entities: List[DetectedEntity] = field(default_factory=list)

    def reset(self, mode: Optional[GameMode] = None) -> GameStateSnapshot:
        if mode is not None:
            self.mode = mode
        self.tick = 0
        self.health = 100.0
        self.armor = 50.0
        self.ammo_in_mag = 30
        self.ammo_reserve = 120
        self.medkits = 2
        self.position = Vector3(x=0.0, y=0.0, z=0.0)
        self.yaw_deg = 0.0
        self.pitch_deg = 0.0
        self.capture_progress = 0.0
        self.mission_completed = False
        self.safe_zone_radius = 100.0
        return self.snapshot()

    def step(self, action: AgentAction, dt: float = 0.05) -> GameStateSnapshot:
        """Advance simulation by dt seconds (default 20 Hz = 0.05s) after applying action."""
        self.tick += 1

        if self.health > 0.0:
            self._apply_action(action, dt)

        if self.mode == GameMode.MULTIPLAYER:
            self._tick_multiplayer(dt)
        else:
            self._tick_battle_royale(dt)

        return self.snapshot()

    def _apply_action(self, action: AgentAction, dt: float) -> None:
        if action.action_type == "MOVE":
            rad = math.radians(self.yaw_deg)
            dx = action.move_vector.x * math.cos(rad) + action.move_vector.z * math.sin(rad)
            dz = -action.move_vector.x * math.sin(rad) + action.move_vector.z * math.cos(rad)
            self.position = Vector3(
                x=self.position.x + dx * self.move_speed * dt,
                y=self.position.y,
                z=self.position.z + dz * self.move_speed * dt,
            )
        elif action.action_type == "LOOK":
            self.yaw_deg = (self.yaw_deg + action.look_delta_yaw) % 360.0
            self.pitch_deg = max(-80.0, min(80.0, self.pitch_deg + action.look_delta_pitch))
        elif action.action_type == "FIRE":
            if self.ammo_in_mag > 0:
                self.ammo_in_mag -= 1
        elif action.action_type == "RELOAD":
            needed = self.mag_capacity - self.ammo_in_mag
            loaded = min(needed, self.ammo_reserve)
            self.ammo_in_mag += loaded
            self.ammo_reserve -= loaded
        elif action.action_type == "USE_MEDKIT":
            if self.medkits > 0 and self.health < 100.0:
                self.medkits -= 1
                self.health = min(100.0, self.health + 40.0)

    def _tick_multiplayer(self, dt: float) -> None:
        dist = math.hypot(
            self.position.x - self.objective_pos.x,
            self.position.z - self.objective_pos.z,
        )
        if dist <= 5.0 and not self.mission_completed:
            self.capture_progress = min(1.0, self.capture_progress + dt / 5.0)
            if self.capture_progress >= 1.0:
                self.mission_completed = True

    def _tick_battle_royale(self, dt: float) -> None:
        if self.safe_zone_radius > self.min_safe_zone_radius:
            self.safe_zone_radius = max(
                self.min_safe_zone_radius,
                self.safe_zone_radius - self.shrink_rate_per_s * dt,
            )
        dist = math.hypot(
            self.position.x - self.safe_zone_center.x,
            self.position.z - self.safe_zone_center.z,
        )
        if dist > self.safe_zone_radius:
            self.apply_damage(4.0 * dt)

    def apply_damage(self, amount: float) -> None:
        if amount <= 0.0:
            return
        absorbed = min(self.armor, amount * 0.5)
        self.armor -= absorbed
        self.health = max(0.0, self.health - (amount - absorbed))

    def snapshot(self) -> GameStateSnapshot:
        safe_zone: Optional[SafeZoneState] = None
        if self.mode == GameMode.BATTLE_ROYALE:
            dist = math.hypot(
                self.position.x - self.safe_zone_center.x,
                self.position.z - self.safe_zone_center.z,
            )
            safe_zone = SafeZoneState(
                center=self.safe_zone_center,
                radius_m=self.safe_zone_radius,
                shrink_countdown_s=max(
                    0.0,
                    (self.safe_zone_radius - self.min_safe_zone_radius) / self.shrink_rate_per_s,
                ),
                player_inside=dist <= self.safe_zone_radius,
            )
            objective = "Survive and stay inside safe zone"
        else:
            if self.mission_completed:
                objective = "Mission Complete: Hold Alpha Zone"
            else:
                dist = math.hypot(
                    self.position.x - self.objective_pos.x,
                    self.position.z - self.objective_pos.z,
                )
                objective = f"Capture Alpha Zone ({dist:.1f}m away, {self.capture_progress * 100:.0f}%)"

        return GameStateSnapshot(
            session_id=self.session_id,
            tick=self.tick,
            mode=self.mode,
            health=self.health,
            armor=self.armor,
            ammo_in_mag=self.ammo_in_mag,
            ammo_reserve=self.ammo_reserve,
            position=self.position,
            current_objective=objective,
            visible_entities=list(self.entities),
            safe_zone=safe_zone,
        )
