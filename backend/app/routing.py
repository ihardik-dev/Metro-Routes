from dataclasses import dataclass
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

def find_fastest_journey(
    graph: dict[str, list[RideEdge | WalkingEdge]],
    origin_id: str,
    destination_id: str,
    transfer_seconds: int = 420,
) -> Journey | None:
    start: State = (origin_id, None)
    best = {start: (0, 0)}
    previous: dict[State, State] = {}

    order = count()
    queue = [(0, 0, next(order), start)]

    while queue:
        seconds, transfers, _, state = heappop(queue)
        station_id, current_line = state

        if (seconds, transfers) != best[state]:
            continue

        if station_id == destination_id:
            station_ids = [station_id]
            while state in previous:
                state = previous[state]
                station_ids.append(state[0])
            station_ids.reverse()
            return Journey(station_ids, seconds, transfers)

        for edge in graph.get(station_id, []):
            next_line = getattr(edge, "physical_line", None)
            next_seconds = seconds + edge.duration_seconds
            next_transfers = transfers

            if next_line is None:
                next_transfers += 1
            elif current_line is not None and current_line != next_line:
                next_seconds += transfer_seconds
                next_transfers += 1

            next_state = (edge.end_station_id, next_line)
            next_cost = (next_seconds, next_transfers)
            old_cost = best.get(next_state)

            if old_cost is not None and old_cost <= next_cost:
                continue

            best[next_state] = next_cost
            previous[next_state] = state
            heappush(queue, (*next_cost, next(order), next_state))

    return None