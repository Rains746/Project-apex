"""Phase 5 & 6 tests for Groq Strategic Advisor and Hybrid Decision Engine."""

from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest

import httpx

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from app.db.database import ApexDatabase  # noqa: E402
from app.models.schemas import DetectedEntity, GameMode, GameStateSnapshot, Vector3  # noqa: E402
from apex_ai.decision.engine import HybridDecisionEngine  # noqa: E402
from apex_ai.decision.groq_client import GroqStrategicAdvisor  # noqa: E402
from apex_ai.state.intelligence import GameStateIntelligence  # noqa: E402


class TestPhase5And6DecisionEngine(unittest.TestCase):
    def _make_situation(self, ammo_in_mag: int = 30, enemy_dist: float | None = 18.0):
        entities = []
        if enemy_dist is not None:
            entities.append(
                DetectedEntity(entity_id="enemy-1", label="enemy", confidence=0.95, distance_m=enemy_dist)
            )
        snap = GameStateSnapshot(
            session_id="sess-dec-1",
            tick=1,
            mode=GameMode.MULTIPLAYER,
            health=90.0,
            armor=50.0,
            ammo_in_mag=ammo_in_mag,
            ammo_reserve=90,
            position=Vector3(x=0.0, y=0.0, z=0.0),
            current_objective="Capture Alpha",
            visible_entities=entities,
        )
        return GameStateIntelligence().update(snap)

    def test_groq_client_parses_strict_json_and_respects_cooldown(self) -> None:
        calls = {"count": 0}

        def mock_handler(request: httpx.Request) -> httpx.Response:
            calls["count"] += 1
            directive_json = json.dumps(
                {
                    "strategy": "ENGAGE",
                    "priority": 1,
                    "target_objective": "Eliminate enemy-1",
                    "risk_level": "MEDIUM",
                    "reasoning": "Hostile spotted at 18m with full magazine.",
                    "confidence": 0.91,
                }
            )
            return httpx.Response(
                200,
                json={"choices": [{"message": {"content": directive_json}}]},
            )

        with tempfile.TemporaryDirectory() as tmpdir:
            db = ApexDatabase(os.path.join(tmpdir, "dec.db"))
            advisor = GroqStrategicAdvisor(
                api_key="gsk_test_key_12345",
                transport=httpx.MockTransport(mock_handler),
            )
            engine = HybridDecisionEngine(advisor=advisor, db=db, strategic_cooldown_s=5.0)
            sit = self._make_situation()

            d1 = engine.decide(sit, now=10.0)
            self.assertEqual(d1.source, "GROQ_STRATEGIC")
            self.assertEqual(d1.directive.strategy, "ENGAGE")
            self.assertEqual(calls["count"], 1)

            # Next frame within cooldown must NOT call Groq again
            d2 = engine.decide(sit, now=10.05)
            self.assertEqual(d2.source, "LOCAL_REALTIME")
            self.assertEqual(calls["count"], 1)
            self.assertEqual(len(db.list_decisions()), 1)

    def test_malformed_groq_json_triggers_safe_fallback(self) -> None:
        def bad_handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(
                200,
                json={"choices": [{"message": {"content": "{not valid json"}}]},
            )

        advisor = GroqStrategicAdvisor(
            api_key="gsk_test_key_12345",
            transport=httpx.MockTransport(bad_handler),
        )
        sit = self._make_situation(enemy_dist=None)
        directive, _, used_groq = advisor.request_directive(sit)
        self.assertFalse(used_groq)
        self.assertEqual(directive.strategy, "CAPTURE_OBJECTIVE")

    def test_local_reflex_overrides_when_magazine_empty(self) -> None:
        advisor = GroqStrategicAdvisor(api_key="")
        engine = HybridDecisionEngine(advisor=advisor)
        sit = self._make_situation(ammo_in_mag=0)
        entry = engine.decide(sit, now=1.0)
        self.assertEqual(entry.source, "LOCAL_REALTIME")
        self.assertEqual(entry.directive.strategy, "RELOAD")


if __name__ == "__main__":
    unittest.main()
