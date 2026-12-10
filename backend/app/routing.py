from __future__ import annotations

from dataclasses import dataclass, field
from heapq import heappop, heappush
from itertools import count
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from backend.app.network import RideEdge, WalkingEdge


State = tuple[str, str | None]


@dataclass
class Journey:
    station_ids: list[str]
    total_seconds: int
    transfer_count: int
    edges: list[RideEdge | WalkingEdge] = field(default_factory=list)


def find_fastest_journey(
    graph: dict[str, list[RideEdge | WalkingEdge]],
    origin_id: str,
    destination_id: str,
    transfer_seconds: int = 420,
) -> Journey | None:
    return _find_journey(graph, origin_id, destination_id, transfer_seconds, fewest_transfers=False)


def find_fewest_transfers_journey(
    graph: dict[str, list[RideEdge | WalkingEdge]],
    origin_id: str,
    destination_id: str,
    transfer_seconds: int = 420,
) -> Journey | None:
    return _find_journey(graph, origin_id, destination_id, transfer_seconds, fewest_transfers=True)


def _find_journey(
    graph: dict[str, list[RideEdge | WalkingEdge]],
    origin_id: str,
    destination_id: str,
    transfer_seconds: int,
    *,
    fewest_transfers: bool,
) -> Journey | None:
    def priority(cost: tuple[int, int]) -> tuple[int, int]:
        seconds, transfers = cost
        if fewest_transfers:
            return transfers, seconds
        return seconds, transfers

    start: State = (origin_id, None)
    # (0, 0) -> time, transfers
    best = {start: (0, 0)}
    previous: dict[State, tuple[State, RideEdge | WalkingEdge]] = {}

    order = count()
    queue = [(priority(best[start]), next(order), start)]

    while queue:
        queued_priority, _, state = heappop(queue)
        station_id, current_line = state

        current_cost = best[state]
        if queued_priority != priority(current_cost):
            continue
        seconds, transfers = current_cost

        if station_id == destination_id:
            station_ids = [station_id]
            edges = []
            while state in previous:
                state, edge = previous[state]
                station_ids.append(state[0])
                edges.append(edge)
            station_ids.reverse()
            edges.reverse()
            return Journey(station_ids, seconds, transfers, edges)

        for edge in graph.get(station_id, []):
            next_line = getattr(edge, "physical_line", None)
            next_seconds = seconds + edge.duration_seconds
            next_transfers = transfers

            if next_line is None:
                next_transfers += 1
            elif current_line is not None:
                if current_line == next_line:
                    next_seconds += getattr(edge, "stoppage_time", None) or 0
                else:
                    next_seconds += transfer_seconds
                    next_transfers += 1

            next_state = (edge.end_station_id, next_line)
            next_cost = (next_seconds, next_transfers)
            old_cost = best.get(next_state)

            next_priority = priority(next_cost)
            if old_cost is not None and priority(old_cost) <= next_priority:
                continue

            best[next_state] = next_cost
            previous[next_state] = (state, edge)
            heappush(queue, (next_priority, next(order), next_state))

    return None
