"""Phase 4 tests for Visual Perception and Game State Intelligence."""

from __future__ import annotations

import os
import sys
import unittest

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from app.models.schemas import GameMode, GameStateSnapshot, SafeZoneState, Vector3  # noqa: E402
from apex_ai.perception.detector import BoundingBoxDetection, VisualPerceptionEngine  # noqa: E402
from apex_ai.state.intelligence import GameStateIntelligence  # noqa: E402


class TestPhase4PerceptionAndState(unittest.TestCase):
    def test_perception_maps_labels_estimates_distance_and_clearance(self) -> None:
        engine = VisualPerceptionEngine(conf_threshold=0.5, focal_length_px=520.0, frame_width=640)
        boxes = [
            BoundingBoxDetection("person", 0.92, 280, 140, 340, 320, entity_id="enemy-1"),
            BoundingBoxDetection("wall", 0.88, 250, 50, 380, 420, entity_id="wall-center"),
            BoundingBoxDetection("medkit", 0.30, 10, 10, 30, 30, entity_id="ignored-low-conf"),
        ]

        out = engine.process_detections(boxes)
        self.assertEqual(len(out.entities), 2)
        self.assertEqual(out.entities[0].label, "enemy")
        self.assertAlmostEqual(out.entities[0].distance_m, round((1.75 * 520.0) / 180.0, 2))
        self.assertTrue(out.left_clear)
        self.assertFalse(out.center_clear)
        self.assertTrue(out.right_clear)

    def test_game_state_intelligence_fuses_perception_and_computes_threat(self) -> None:
        engine = VisualPerceptionEngine()
        perception = engine.process_detections(
            [
                BoundingBoxDetection("enemy", 0.95, 290, 100, 350, 300, entity_id="bot-1"),
                BoundingBoxDetection("medkit", 0.90, 50, 300, 90, 340, entity_id="med-1"),
            ]
        )

        intel = GameStateIntelligence(history_size=10)
        snap = GameStateSnapshot(
            session_id="s-1",
            tick=12,
            mode=GameMode.BATTLE_ROYALE,
            health=28.0,
            armor=10.0,
            ammo_in_mag=0,
            ammo_reserve=60,
            position=Vector3(x=120.0, y=0.0, z=0.0),
            current_objective="Rotate to safe zone",
            safe_zone=SafeZoneState(
                center=Vector3(x=0.0, y=0.0, z=0.0),
                radius_m=80.0,
                shrink_countdown_s=15.0,
                player_inside=False,
            ),
        )

        sit = intel.update(snap, perception)
        self.assertEqual(sit.threat_level, "CRITICAL")
        self.assertTrue(sit.is_low_health)
        self.assertTrue(sit.needs_reload)
        self.assertTrue(sit.outside_safe_zone)
        self.assertIsNotNone(sit.nearest_enemy)
        self.assertEqual(sit.nearest_loot.entity_id, "med-1")
        self.assertEqual(len(intel.history), 1)


if __name__ == "__main__":
    unittest.main()
