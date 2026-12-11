"""Module D: Navigation Engine — A* pathfinding, obstacle avoidance, and stuck recovery."""

from __future__ import annotations

import heapq
import math
from dataclasses import dataclass
from typing import Dict, List, Optional, Set, Tuple

from app.models.schemas import Vector3
from apex_ai.state.intelligence import TacticalSituation

GridCell = Tuple[int, int]


@dataclass
class NavigationPlan:
    waypoints: List[Vector3]
    next_move_vector: Vector3
    stuck_detected: bool = False


class NavigationEngine:
    """Grid-based A* planner with local obstacle avoidance and stuck recovery."""

    def __init__(self, cell_size_m: float = 2.0, stuck_ticks_threshold: int = 8) -> None:
        self.cell_size_m = cell_size_m
        self.stuck_ticks_threshold = stuck_ticks_threshold
        self.blocked_cells: Set[GridCell] = set()
        self._last_pos: Optional[Vector3] = None
        self._stationary_ticks: int = 0

    def world_to_grid(self, pos: Vector3) -> GridCell:
        return (int(round(pos.x / self.cell_size_m)), int(round(pos.z / self.cell_size_m)))

    def grid_to_world(self, cell: GridCell, y: float = 0.0) -> Vector3:
        return Vector3(x=cell[0] * self.cell_size_m, y=y, z=cell[1] * self.cell_size_m)

    def add_obstacle_cell(self, x: int, z: int) -> None:
        self.blocked_cells.add((x, z))

    def find_path(
        self,
        start_pos: Vector3,
        goal_pos: Vector3,
        max_expansions: int = 2000,
    ) -> List[Vector3]:
        """Compute an A* path from start_pos to goal_pos avoiding blocked_cells."""
        start = self.world_to_grid(start_pos)
        goal = self.world_to_grid(goal_pos)
        if start == goal:
            return [goal_pos]

        open_heap: List[Tuple[float, GridCell]] = [(0.0, start)]
        came_from: Dict[GridCell, GridCell] = {}
        g_score: Dict[GridCell, float] = {start: 0.0}
        closed: Set[GridCell] = set()

        neighbors = [
            (1, 0, 1.0),
            (-1, 0, 1.0),
            (0, 1, 1.0),
            (0, -1, 1.0),
            (1, 1, 1.414),
            (1, -1, 1.414),
            (-1, 1, 1.414),
            (-1, -1, 1.414),
        ]

        expansions = 0
        while open_heap and expansions < max_expansions:
            _, current = heapq.heappop(open_heap)
            if current == goal:
                return self._reconstruct(came_from, current, start_pos.y)
            if current in closed:
                continue
            closed.add(current)
            expansions += 1

            for dx, dz, cost in neighbors:
                nxt = (current[0] + dx, current[1] + dz)
                if nxt in self.blocked_cells and nxt != goal:
                    continue
                tentative = g_score[current] + cost
                if tentative < g_score.get(nxt, float("inf")):
                    came_from[nxt] = current
                    g_score[nxt] = tentative
                    h = math.hypot(goal[0] - nxt[0], goal[1] - nxt[1])
                    heapq.heappush(open_heap, (tentative + h, nxt))

        # Fallback direct vector if goal is unreachable
        return [goal_pos]

    def _reconstruct(
        self,
        came_from: Dict[GridCell, GridCell],
        current: GridCell,
        y: float,
    ) -> List[Vector3]:
        cells = [current]
        while current in came_from:
            current = came_from[current]
            cells.append(current)
        cells.reverse()
        return [self.grid_to_world(c, y=y) for c in cells[1:]] or [self.grid_to_world(cells[0], y=y)]

    def compute_navigation(
        self,
        sit: TacticalSituation,
        destination: Vector3,
        attempting_move: bool = True,
    ) -> NavigationPlan:
        """Compute normalized move vector toward destination with local obstacle avoidance & recovery."""
        pos = sit.snapshot.position
        stuck = self._check_stuck(pos, attempting_move)

        if stuck:
            # Lateral recovery sidestep toward whichever corridor is clear
            strafe_x = -1.0 if sit.left_clear else (1.0 if sit.right_clear else 0.0)
            recovery_vec = Vector3(x=strafe_x, y=0.0, z=-0.4 if not sit.center_clear else 0.6)
            return NavigationPlan(waypoints=[destination], next_move_vector=recovery_vec, stuck_detected=True)

        waypoints = self.find_path(pos, destination)
        target = waypoints[0]
        dx = target.x - pos.x
        dz = target.z - pos.z
        dist = math.hypot(dx, dz)
        if dist < 0.05:
            return NavigationPlan(waypoints=waypoints, next_move_vector=Vector3(x=0.0, y=0.0, z=0.0))

        nx, nz = dx / dist, dz / dist

        # Local perception obstacle avoidance
        if not sit.center_clear:
            if sit.left_clear:
                nx = max(-1.0, min(1.0, nx - 0.65))
            elif sit.right_clear:
                nx = max(-1.0, min(1.0, nx + 0.65))

        mag = math.hypot(nx, nz)
        if mag > 1.0:
            nx /= mag
            nz /= mag

        return NavigationPlan(
            waypoints=waypoints,
            next_move_vector=Vector3(x=round(nx, 3), y=0.0, z=round(nz, 3)),
            stuck_detected=False,
        )

    def _check_stuck(self, pos: Vector3, attempting_move: bool) -> bool:
        if not attempting_move:
            self._stationary_ticks = 0
            self._last_pos = pos
            return False

        if self._last_pos is not None:
            moved = math.hypot(pos.x - self._last_pos.x, pos.z - self._last_pos.z)
            if moved < 0.05:
                self._stationary_ticks += 1
            else:
                self._stationary_ticks = 0
        self._last_pos = pos
        return self._stationary_ticks >= self.stuck_ticks_threshold
