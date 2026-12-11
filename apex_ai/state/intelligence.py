"""Module B: Game State Intelligence — fuses telemetry and perception into tactical signals."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from typing import Deque, Literal, Optional

from app.models.schemas import DetectedEntity, GameStateSnapshot
from apex_ai.perception.detector import PerceptionOutput

ThreatLevel = Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"]


@dataclass(frozen=True)
class TacticalSituation:
    """Derived intelligence summary consumed by Decision, Navigation, and Tactical engines."""

    snapshot: GameStateSnapshot
    threat_level: ThreatLevel
    is_low_health: bool
    is_low_ammo: bool
    needs_reload: bool
    outside_safe_zone: bool
    nearest_enemy: Optional[DetectedEntity]
    nearest_loot: Optional[DetectedEntity]
    nearest_cover: Optional[DetectedEntity]
    left_clear: bool
    center_clear: bool
    right_clear: bool


class GameStateIntelligence:
    """Maintains temporal game state history and computes real-time tactical awareness."""

    def __init__(self, history_size: int = 30, low_health_threshold: float = 35.0) -> None:
        self.history: Deque[GameStateSnapshot] = deque(maxlen=history_size)
        self.low_health_threshold = low_health_threshold

    def update(
        self,
        snapshot: GameStateSnapshot,
        perception: Optional[PerceptionOutput] = None,
    ) -> TacticalSituation:
        """Fuse simulator snapshot with latest VisualPerception output."""
        merged_entities = list(snapshot.visible_entities)
        if perception is not None and perception.entities:
            existing_ids = {e.entity_id for e in merged_entities}
            for det in perception.entities:
                if det.entity_id not in existing_ids:
                    merged_entities.append(det)

        enriched = snapshot.model_copy(update={"visible_entities": merged_entities})
        self.history.append(enriched)

        enemies = [e for e in merged_entities if e.label == "enemy"]
        loots = [e for e in merged_entities if e.label == "loot"]
        covers = [e for e in merged_entities if e.label == "cover"]

        nearest_enemy = min(enemies, key=lambda e: e.distance_m, default=None)
        nearest_loot = min(loots, key=lambda e: e.distance_m, default=None)
        nearest_cover = min(covers, key=lambda e: e.distance_m, default=None)

        is_low_health = enriched.health <= self.low_health_threshold
        needs_reload = enriched.ammo_in_mag == 0 and enriched.ammo_reserve > 0
        is_low_ammo = (enriched.ammo_in_mag + enriched.ammo_reserve) <= 15
        outside_safe_zone = bool(enriched.safe_zone and not enriched.safe_zone.player_inside)

        threat_level = self._compute_threat(
            is_low_health=is_low_health,
            outside_safe_zone=outside_safe_zone,
            nearest_enemy=nearest_enemy,
            enemy_count=len(enemies),
        )

        return TacticalSituation(
            snapshot=enriched,
            threat_level=threat_level,
            is_low_health=is_low_health,
            is_low_ammo=is_low_ammo,
            needs_reload=needs_reload,
            outside_safe_zone=outside_safe_zone,
            nearest_enemy=nearest_enemy,
            nearest_loot=nearest_loot,
            nearest_cover=nearest_cover,
            left_clear=perception.left_clear if perception else True,
            center_clear=perception.center_clear if perception else True,
            right_clear=perception.right_clear if perception else True,
        )

    @staticmethod
    def _compute_threat(
        is_low_health: bool,
        outside_safe_zone: bool,
        nearest_enemy: Optional[DetectedEntity],
        enemy_count: int,
    ) -> ThreatLevel:
        if is_low_health and (outside_safe_zone or (nearest_enemy and nearest_enemy.distance_m < 15.0)):
            return "CRITICAL"
        if outside_safe_zone or enemy_count >= 2 or (nearest_enemy and nearest_enemy.distance_m < 12.0):
            return "HIGH"
        if nearest_enemy is not None or is_low_health:
            return "MEDIUM"
        return "LOW"
