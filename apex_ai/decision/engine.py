"""Phase 6: Hybrid AI Decision Engine (Groq Strategic Tier + Local Real-Time Control)."""

from __future__ import annotations

import time
from typing import Optional

from app.db.database import ApexDatabase
from app.models.schemas import DecisionLogEntry, GameMode, TacticalDirective
from apex_ai.decision.groq_client import GroqStrategicAdvisor
from apex_ai.state.intelligence import TacticalSituation


class HybridDecisionEngine:
    """Combines cached Groq strategic directives with 0-latency local real-time decisions."""

    def __init__(
        self,
        advisor: GroqStrategicAdvisor,
        db: Optional[ApexDatabase] = None,
        strategic_cooldown_s: float = 3.0,
    ) -> None:
        self.advisor = advisor
        self.db = db
        self.strategic_cooldown_s = strategic_cooldown_s
        self._last_strategic_call: float = 0.0
        self._cached_directive: Optional[TacticalDirective] = None
        self._last_threat: Optional[str] = None
        self._last_outside_zone: Optional[bool] = None

    def decide(self, sit: TacticalSituation, now: Optional[float] = None) -> DecisionLogEntry:
        """Produce a tactical decision for the current tick without calling Groq per-frame."""
        ts = now if now is not None else time.monotonic()

        # 1. Immediate local real-time reflexes (survival, reload, safe-zone urgency)
        reflex = self._evaluate_local_reflex(sit)
        if reflex is not None:
            entry = DecisionLogEntry(
                session_id=sit.snapshot.session_id,
                source="LOCAL_REALTIME",
                directive=reflex,
                latency_ms=0.2,
            )
            self._persist(entry)
            return entry

        # 2. Check whether Groq strategic tier should refresh (cooldown or major state shift)
        state_shifted = (
            self._cached_directive is None
            or sit.threat_level != self._last_threat
            or sit.outside_safe_zone != self._last_outside_zone
        )
        cooldown_elapsed = (ts - self._last_strategic_call) >= self.strategic_cooldown_s

        if state_shifted and cooldown_elapsed:
            directive, latency_ms, used_groq = self.advisor.request_directive(
                sit, fallback_fn=self._local_strategic_policy
            )
            self._cached_directive = directive
            self._last_strategic_call = ts
            self._last_threat = sit.threat_level
            self._last_outside_zone = sit.outside_safe_zone

            entry = DecisionLogEntry(
                session_id=sit.snapshot.session_id,
                source="GROQ_STRATEGIC" if used_groq else "LOCAL_REALTIME",
                directive=directive,
                latency_ms=round(latency_ms, 2),
            )
            self._persist(entry)
            return entry

        # 3. Reuse cached strategic directive or evaluate local strategic policy
        directive = self._cached_directive or self._local_strategic_policy(sit)
        return DecisionLogEntry(
            session_id=sit.snapshot.session_id,
            source="LOCAL_REALTIME",
            directive=directive,
            latency_ms=0.1,
        )

    def _evaluate_local_reflex(self, sit: TacticalSituation) -> Optional[TacticalDirective]:
        if sit.needs_reload:
            return TacticalDirective(
                strategy="RELOAD",
                priority=1,
                target_objective="Reload empty magazine",
                risk_level=sit.threat_level,
                reasoning="Magazine is empty with reserve ammo available; immediate reload required.",
                confidence=0.98,
            )
        if sit.is_low_health and sit.threat_level in ("HIGH", "CRITICAL"):
            return TacticalDirective(
                strategy="HEAL" if not sit.nearest_cover else "TAKE_COVER",
                priority=1,
                target_objective="Survive critical health",
                risk_level="CRITICAL",
                reasoning="Health below critical threshold under threat; prioritizing recovery/cover.",
                confidence=0.95,
            )
        if sit.outside_safe_zone:
            return TacticalDirective(
                strategy="ROTATE_SAFE_ZONE",
                priority=1,
                target_objective="Enter safe zone immediately",
                risk_level="HIGH",
                reasoning="Player is outside shrinking Battle Royale safe zone.",
                confidence=0.96,
            )
        return None

    @staticmethod
    def _local_strategic_policy(sit: TacticalSituation) -> TacticalDirective:
        if sit.nearest_enemy and sit.nearest_enemy.distance_m <= 25.0 and sit.snapshot.ammo_in_mag > 0:
            return TacticalDirective(
                strategy="ENGAGE",
                priority=2,
                target_objective=f"Engage {sit.nearest_enemy.entity_id}",
                risk_level=sit.threat_level,
                reasoning="Hostile within engagement range with loaded magazine.",
                confidence=0.85,
            )
        if sit.snapshot.mode == GameMode.BATTLE_ROYALE and sit.nearest_loot and sit.is_low_ammo:
            return TacticalDirective(
                strategy="LOOT",
                priority=2,
                target_objective=f"Collect {sit.nearest_loot.entity_id}",
                risk_level=sit.threat_level,
                reasoning="Ammo reserves low; collecting nearby loot.",
                confidence=0.82,
            )
        strategy = "CAPTURE_OBJECTIVE" if sit.snapshot.mode == GameMode.MULTIPLAYER else "HOLD_POSITION"
        return TacticalDirective(
            strategy=strategy,
            priority=3,
            target_objective=sit.snapshot.current_objective,
            risk_level=sit.threat_level,
            reasoning="Advancing primary mode objective under current threat posture.",
            confidence=0.80,
        )

    def _persist(self, entry: DecisionLogEntry) -> None:
        if self.db is not None:
            self.db.log_decision(entry)
