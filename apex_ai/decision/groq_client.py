"""Phase 5: Groq API Strategic Client with strict TacticalDirective JSON validation."""

from __future__ import annotations

import json
import time
from typing import Any, Callable, Optional

import httpx
from pydantic import ValidationError

from app.models.schemas import TacticalDirective
from apex_ai.state.intelligence import TacticalSituation

GROQ_CHAT_URL = "https://api.groq.com/openai/v1/chat/completions"

SYSTEM_PROMPT = (
    "You are the high-level tactical commander for Project APEX, an autonomous FPS agent "
    "operating inside an authorized simulation. Respond ONLY with a valid JSON object matching "
    "this exact schema: "
    '{"strategy": "ENGAGE|TAKE_COVER|RELOAD|HEAL|LOOT|ROTATE_SAFE_ZONE|CAPTURE_OBJECTIVE|HOLD_POSITION|RETREAT", '
    '"priority": 1..5, '
    '"target_objective": "string", '
    '"risk_level": "LOW|MEDIUM|HIGH|CRITICAL", '
    '"reasoning": "concise tactical rationale (5-500 chars)", '
    '"confidence": 0.0..1.0}.'
)


class GroqStrategicAdvisor:
    """Calls Groq API asynchronously/periodically (never per-frame) with strict JSON validation."""

    def __init__(
        self,
        api_key: str,
        model: str = "llama-3.3-70b-versatile",
        timeout_s: float = 8.0,
        transport: Optional[httpx.BaseTransport] = None,
    ) -> None:
        self.api_key = api_key.strip()
        self.model = model
        self.timeout_s = timeout_s
        self._transport = transport

    @property
    def is_configured(self) -> bool:
        return bool(self.api_key and not self.api_key.startswith("your-groq-api-key"))

    def build_situation_prompt(self, sit: TacticalSituation) -> str:
        s = sit.snapshot
        payload = {
            "mode": s.mode.value,
            "health": s.health,
            "armor": s.armor,
            "ammo_in_mag": s.ammo_in_mag,
            "ammo_reserve": s.ammo_reserve,
            "objective": s.current_objective,
            "threat_level": sit.threat_level,
            "outside_safe_zone": sit.outside_safe_zone,
            "nearest_enemy_m": sit.nearest_enemy.distance_m if sit.nearest_enemy else None,
            "nearest_loot_m": sit.nearest_loot.distance_m if sit.nearest_loot else None,
            "nearest_cover_m": sit.nearest_cover.distance_m if sit.nearest_cover else None,
            "corridors_clear": {
                "left": sit.left_clear,
                "center": sit.center_clear,
                "right": sit.right_clear,
            },
        }
        return json.dumps(payload)

    def request_directive(
        self,
        sit: TacticalSituation,
        fallback_fn: Optional[Callable[[TacticalSituation], TacticalDirective]] = None,
    ) -> tuple[TacticalDirective, float, bool]:
        """Request a validated TacticalDirective from Groq.

        Returns (directive, latency_ms, used_groq).
        Falls back cleanly if API key is missing, network fails, or JSON violates schema.
        """
        t0 = time.perf_counter()
        if not self.is_configured:
            directive = (
                fallback_fn(sit)
                if fallback_fn
                else self.default_fallback(sit, "Groq API key not configured; using local fallback.")
            )
            return directive, (time.perf_counter() - t0) * 1000.0, False

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        body: dict[str, Any] = {
            "model": self.model,
            "temperature": 0.1,
            "max_tokens": 256,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": self.build_situation_prompt(sit)},
            ],
        }

        try:
            with httpx.Client(timeout=self.timeout_s, transport=self._transport) as client:
                resp = client.post(GROQ_CHAT_URL, headers=headers, json=body)
                resp.raise_for_status()
                content = resp.json()["choices"][0]["message"]["content"]
            directive = TacticalDirective.model_validate_json(content)
            latency_ms = (time.perf_counter() - t0) * 1000.0
            return directive, latency_ms, True
        except (httpx.HTTPError, KeyError, IndexError, TypeError, ValidationError, json.JSONDecodeError) as exc:
            directive = (
                fallback_fn(sit)
                if fallback_fn
                else self.default_fallback(sit, f"Groq fallback triggered: {type(exc).__name__}")
            )
            latency_ms = (time.perf_counter() - t0) * 1000.0
            return directive, latency_ms, False

    @staticmethod
    def default_fallback(sit: TacticalSituation, reason: str) -> TacticalDirective:
        return TacticalDirective(
            strategy="CAPTURE_OBJECTIVE" if sit.snapshot.mode.value == "MULTIPLAYER" else "HOLD_POSITION",
            priority=3,
            target_objective=sit.snapshot.current_objective,
            risk_level=sit.threat_level,
            reasoning=reason[:500] if len(reason) >= 5 else "Local fallback directive.",
            confidence=0.65,
        )
