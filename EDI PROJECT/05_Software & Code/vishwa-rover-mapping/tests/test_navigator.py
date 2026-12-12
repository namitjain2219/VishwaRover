"""Map-based route planning: floor-plan grid -> waypoints -> ESP32 PT / PD commands."""
import numpy as np

from mapping.floorplan import BLOCKED, FREE, UNKNOWN, GridSettings, OccupancyGrid
from mapping.navigator import line_is_safe, nearest_frontier, plan_home, plan_route, to_moves, wrap180

CELL = 0.05


def _grid(nx=80, ny=60, origin=(-1.0, -1.0)) -> OccupancyGrid:
    """A 4 x 3 m room, all free, with a wall ring around it."""
    g = np.full((nx, ny), FREE, np.uint8)
    g[0, :] = g[-1, :] = BLOCKED
    g[:, 0] = g[:, -1] = BLOCKED
    return OccupancyGrid.from_saved(g, origin, GridSettings(cell_m=CELL, rover_radius_m=0.1))


def _turns(plan):
    return [m.value for m in plan.moves if m.kind == "turn"]


def _drive_cm(plan):
    return sum(m.value for m in plan.moves if m.kind == "drive")


def test_straight_home_is_one_turn_and_short_drives():
    g = _grid()
    plan = plan_home(g, (2.0, 0.0), 0.0)
    assert plan is not None
    assert len(plan.waypoints) == 2                       # no corners in an empty room
    assert abs(abs(_turns(plan)[0]) - 180) <= 1           # facing away from home -> turn round
    assert abs(_drive_cm(plan) - 200) <= 3
    assert all(m.value <= 50 for m in plan.moves if m.kind == "drive")
    assert plan.commands()[0].startswith("PT") and plan.commands()[1].startswith("PD")


def test_route_goes_round_a_wall_and_stays_safe():
    g = _grid()
    g.grid[40, 0:45] = BLOCKED                            # wall at x = 1.0 m with a gap at the top
    plan = plan_route(g, (0.0, 0.0), 0.0, (2.0, 0.0))
    assert plan is not None
    assert plan.length_m > 2.0 + 0.5                      # had to detour
    ok = g.safe_mask()
    ok[g.cells(np.array([[0.0, 0.0]]))[0][0], g.cells(np.array([[0.0, 0.0]]))[1][0]] = True
    for a, b in zip(plan.waypoints, plan.waypoints[1:]):
        assert line_is_safe(ok, g, a, b)                  # every straight piece avoids the grown wall
    assert np.allclose(plan.waypoints[-1], [2.0, 0.0], atol=CELL)


def test_moves_replay_to_the_goal():
    """Dead-reckon the moves: the rover must end up on the goal."""
    g = _grid()
    g.grid[40, 0:45] = BLOCKED
    start, h = np.array([0.0, 0.0]), 30.0
    plan = plan_route(g, start, h, (2.0, 0.0))
    x, y = start
    for m in plan.moves:
        if m.kind == "turn":
            h = wrap180(h + m.value)
        else:
            x += m.value / 100 * np.cos(np.radians(h))
            y += m.value / 100 * np.sin(np.radians(h))
    assert np.hypot(x - 2.0, y - 0.0) < 0.08


def test_no_path_returns_none_and_home_can_cross_unknown():
    g = _grid()
    g.grid[40, :] = BLOCKED                               # wall right across the room
    assert plan_route(g, (0.0, 0.0), 0.0, (2.0, 0.0)) is None
    g2 = _grid()
    g2.grid[30:50, :] = UNKNOWN                           # unseen strip between rover and home
    assert plan_route(g2, (2.0, 0.0), 0.0, (0.0, 0.0)) is None
    assert plan_home(g2, (2.0, 0.0), 0.0) is not None     # fallback allows unknown floor


def test_nearest_frontier_is_reachable():
    g = _grid()
    g.grid[60:79, 1:59] = UNKNOWN                         # unexplored right end of the room
    found = nearest_frontier(g, (0.0, 0.0), 0.0)
    assert found is not None
    frontier, plan = found
    assert frontier["xy"][0] > 1.5
    assert plan.moves and plan.moves[-1].kind == "drive"


def test_small_turns_are_skipped():
    moves = to_moves((0, 0), 1.0, [[0, 0], [1.0, 0.0]])
    assert [m.kind for m in moves] == ["drive", "drive"]  # 1 deg is inside the firmware's turn tolerance


def test_astar_does_not_cut_between_diagonal_blocked_cells():
    g = _grid(20, 20)
    ok = np.ones((20, 20), bool)
    for i in range(20):
        ok[i, i] = False                                  # a diagonal wall, corner to corner
    g.safe_mask = lambda allow_unknown=False: ok.copy()
    start, goal = g.centre(15, 2).tolist(), g.centre(2, 15).tolist()
    assert g.plan(start, goal) is None                    # only a corner-squeeze would cross it
