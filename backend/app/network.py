from collections import defaultdict
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models import Line, RideConnection, StationLine, TransferEdge


@dataclass(frozen=True)
class RideEdge:
    end_station_id: str
    route_id: str
    physical_line: str
    duration_seconds: int
    stoppage_time: int | None = None
    towards: str | None = None


@dataclass(frozen=True)
class WalkingEdge:
    end_station_id: str
    duration_seconds: int


def load_ride_graph(session: Session) -> dict[str, list[RideEdge]]:
    route_names = {
        line.id: line.name
        for line in session.scalars(select(Line))
    }
    stoppage_by_station_route = {
        (membership.station_id, membership.line_id): membership.stoppage_time
        for membership in session.scalars(select(StationLine))
    }

    graph = defaultdict(list)

    for ride in session.scalars(select(RideConnection)):
        route_name = route_names[ride.line_id]
        _, separator, terminal = route_name.rpartition(" to ")
        graph[ride.start_station_id].append(
            RideEdge(
                end_station_id=ride.end_station_id,
                route_id=ride.line_id,
                physical_line=route_name.split("_", 1)[0],
                duration_seconds=ride.duration_seconds,
                stoppage_time=stoppage_by_station_route.get(
                    (ride.start_station_id, ride.line_id)
                ),
                towards=terminal.strip() if separator else None,
            )
        )

    return dict(graph)


def load_network_graph(session: Session) -> dict[str, list[RideEdge | WalkingEdge]]:
    """Load outgoing train rides and walking links by station ID."""
    graph: dict[str, list[RideEdge | WalkingEdge]] = {
        station_id: list(rides)
        for station_id, rides in load_ride_graph(session).items()
    }

    for transfer in session.scalars(select(TransferEdge)):
        walk = WalkingEdge(
            end_station_id=transfer.end_station_id,
            duration_seconds=transfer.duration_seconds,
        )
        graph.setdefault(transfer.start_station_id, []).append(walk)

    return graph
