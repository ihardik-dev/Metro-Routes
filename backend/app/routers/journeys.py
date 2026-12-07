from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sqlalchemy import case, func, select

from backend.app.database import SessionLocal
from backend.app.models import Line, Station, StationLine
from backend.app.network import load_network_graph
from backend.app.routing import (
    Journey,
    find_fastest_journey,
    find_fewest_transfers_journey,
)


router = APIRouter()


class JourneyComparison(BaseModel):
    fastest: Journey | None
    fewest_transfers: Journey | None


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


@router.get("/journeys")
def get_journeys(origin_id: str, destination_id: str) -> JourneyComparison:
    with SessionLocal() as session:
        requested_ids = (origin_id, destination_id)
        station_ids = set(
            session.scalars(select(Station.id).where(Station.id.in_(requested_ids)))
        )
        for station_id in requested_ids:
            if station_id not in station_ids:
                raise HTTPException(
                    status_code=404,
                    detail=f"Station '{station_id}' was not found.",
                )

        graph = load_network_graph(session)

    return JourneyComparison(
        fastest=find_fastest_journey(graph, origin_id, destination_id),
        fewest_transfers=find_fewest_transfers_journey(graph, origin_id, destination_id),
    )
