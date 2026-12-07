from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sqlalchemy import select

from backend.app.database import SessionLocal
from backend.app.models import Station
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
