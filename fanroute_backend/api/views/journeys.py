from datetime import datetime, timedelta, timezone

import requests
from django.db.models import prefetch_related_objects
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status

from transport.services.railway import (
    BERLIN_TIME, MalformedTransitousResponse, RailwayService, UnknownPlacesError,
)
from api.serializers.transport import JourneySerializer


class JourneySearchView(APIView):
    """
    GET /api/journeys/search/
        ?origin=Berlin
        &destination=Munich
        &datetime=2026-03-28T14:00:00
        &mode=arrival|departure
        &window_hours=4
        &refresh=false
    """

    def get(self, request):
        origin = request.query_params.get("origin")
        destination = request.query_params.get("destination")
        datetime_str = request.query_params.get("datetime")
        mode = request.query_params.get("mode", "arrival")
        refresh = request.query_params.get("refresh", "false").lower() == "true"

        # Validation
        if not all([origin, destination, datetime_str]):
            return Response(
                {"error": "origin, destination, and datetime are required"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if mode not in ["arrival", "departure"]:
            return Response(
                {"error": 'mode must be either "arrival" or "departure"'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            target_time = datetime.fromisoformat(datetime_str)
        except ValueError:
            return Response(
                {
                    "error": "Invalid datetime format. Use ISO format (YYYY-MM-DDTHH:MM:SS)"
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            if target_time.utcoffset() is None:
                target_time = target_time.replace(tzinfo=BERLIN_TIME)
            target_time = target_time.astimezone(timezone.utc)
            window_hours = int(request.query_params.get("window_hours", 4))
            if window_hours <= 0:
                raise ValueError
            window = timedelta(hours=window_hours)
            earliest_time = target_time - window if mode == "arrival" else target_time
            latest_time = target_time if mode == "arrival" else target_time + window
        except (ValueError, OverflowError):
            return Response(
                {"error": "window_hours must be a positive number of hours"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        service = RailwayService()
        try:
            journeys = service.get_or_fetch_journeys(
                origin=origin,
                destination=destination,
                earliest_time=earliest_time,
                latest_time=latest_time,
                mode=mode,
                max_results=5,
                force_refresh=refresh,
                cache_empty=True,
                cache_stations=True,
                fetch_results=10,
            )
        except UnknownPlacesError as exc:
            return Response(
                {"code": "unknown_places", "fields": exc.fields},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except (requests.RequestException, MalformedTransitousResponse):
            return Response(
                {"code": "timetable_unavailable"},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        prefetch_related_objects(
            journeys, "origin", "destination", "legs__origin", "legs__destination",
            "legs__stops__station",
        )
        serializer = JourneySerializer(journeys, many=True)
        return Response({"journeys": serializer.data})
