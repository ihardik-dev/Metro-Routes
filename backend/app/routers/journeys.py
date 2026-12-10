from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sqlalchemy import case, func, select

from backend.app.database import SessionLocal
from backend.app.models import Line, Station, StationLine
from backend.app.network import RideEdge, WalkingEdge, load_network_graph
from backend.app.routing import (
    Journey,
    find_fastest_journey,
    find_fewest_transfers_journey,
)


router = APIRouter()


class JourneyStop(BaseModel):
    id: str
    name: str


class TrainLeg(BaseModel):
    kind: Literal["train"] = "train"
    line: str
    towards: str | None
    stops: list[JourneyStop]


class WalkingLeg(BaseModel):
    kind: Literal["walk"] = "walk"
    stops: list[JourneyStop]


class JourneyResult(BaseModel):
    station_ids: list[str]
    total_seconds: int
    transfer_count: int
    stops: list[JourneyStop]
    legs: list[TrainLeg | WalkingLeg]


class JourneyComparison(BaseModel):
    fastest: JourneyResult | None
    fewest_transfers: JourneyResult | None


class StationSuggestion(BaseModel):
    id: str
    name: str
    lines: list[str]


@router.get("/stations")
def search_stations(q: str) -> list[StationSuggestion]:
    query = q.strip().lower()
    if not query:
        return []

    station_name = func.lower(Station.name)
    exact_match = station_name == query
    prefix_match = station_name.startswith(query, autoescape=True)
    fuzzy_score = func.word_similarity(query, station_name)
    match_rank = case((exact_match, 0), (prefix_match, 1), else_=2)

    with SessionLocal() as session:
        stations = session.execute(
            select(Station.id, Station.name)
            .where(exact_match | prefix_match | (fuzzy_score >= 0.6))
            .order_by(match_rank, fuzzy_score.desc(), station_name, Station.id)
            .limit(10)
        ).all()

        if not stations:
            return []

        lines_by_station: dict[str, list[str]] = {station_id: [] for station_id, _ in stations}
        station_lines = session.execute(
            select(StationLine.station_id, Line.color)
            .join(Line, Line.id == StationLine.line_id)
            .where(StationLine.station_id.in_(list(lines_by_station)))
            .distinct()
            .order_by(StationLine.station_id, Line.color)
        )
        for station_id, line in station_lines:
            lines_by_station[station_id].append(line)

    return [
        StationSuggestion(id=station_id, name=name, lines=lines_by_station[station_id])
        for station_id, name in stations
    ]


def build_itinerary(
    journey: Journey | None,
    station_names: dict[str, str],
    graph: dict[str, list[RideEdge | WalkingEdge]],
) -> JourneyResult | None:
    if journey is None:
        return None

    stops = [
        JourneyStop(id=station_id, name=station_names[station_id])
        for station_id in journey.station_ids
    ]
    legs: list[TrainLeg | WalkingLeg] = []
    train_stops: list[JourneyStop] = []
    train_routes: dict[str, RideEdge] = {}

    def finish_train_leg() -> None:
        if train_stops:
            route = min(
                train_routes.values(),
                key=lambda ride: (ride.towards is None, ride.route_id),
            )
            legs.append(TrainLeg(
                line=route.physical_line,
                towards=route.towards,
                stops=train_stops.copy(),
            ))
            train_stops.clear()
            train_routes.clear()

    for start, end, edge in zip(stops[:-1], stops[1:], journey.edges, strict=True):
        if isinstance(edge, WalkingEdge):
            finish_train_leg()
            legs.append(WalkingLeg(stops=[start, end]))
            continue

        # A boarding direction must serve every segment in the leg.
        segment_routes = {
            ride.route_id: ride
            for ride in graph[start.id]
            if isinstance(ride, RideEdge)
            and ride.end_station_id == end.id
            and ride.physical_line == edge.physical_line
        }
        shared_routes = {
            route_id: ride
            for route_id, ride in train_routes.items()
            if route_id in segment_routes
        }
        if shared_routes:
            train_stops.append(end)
            train_routes = shared_routes
        else:
            finish_train_leg()
            train_stops = [start, end]
            train_routes = segment_routes

    finish_train_leg()
    return JourneyResult(
        station_ids=journey.station_ids,
        total_seconds=journey.total_seconds,
        transfer_count=journey.transfer_count,
        stops=stops,
        legs=legs,
    )


@router.get("/journeys")
def get_journeys(origin_id: str, destination_id: str) -> JourneyComparison:
    with SessionLocal() as session:
        requested_ids = (origin_id, destination_id)
        station_names = dict(session.execute(select(Station.id, Station.name)).tuples().all())
        for station_id in requested_ids:
            if station_id not in station_names:
                raise HTTPException(
                    status_code=404,
                    detail=f"Station '{station_id}' was not found.",
                )

        graph = load_network_graph(session)

    return JourneyComparison(
        fastest=build_itinerary(
            find_fastest_journey(graph, origin_id, destination_id), station_names, graph
        ),
        fewest_transfers=build_itinerary(
            find_fewest_transfers_journey(graph, origin_id, destination_id), station_names, graph
        ),
    )
