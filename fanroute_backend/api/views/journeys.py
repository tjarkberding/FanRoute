from datetime import datetime, timedelta

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status

from transport.services.railway import RailwayService
from api.serializers.transport import JourneySerializer


class JourneySearchView(APIView):
    """
    GET /api/journeys/search/
        ?origin=Berlin
        &destination=Munich
        &datetime=2026-03-28T14:00:00
        &mode=arrival|departure
        &window_hours=2
        &refresh=false
    """

    def get(self, request):
        origin = request.query_params.get("origin")
        destination = request.query_params.get("destination")
        datetime_str = request.query_params.get("datetime")
        mode = request.query_params.get("mode", "arrival")
        window_hours = int(request.query_params.get("window_hours", 2))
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

        window = timedelta(hours=window_hours)

        service = RailwayService()
        journeys = service.get_or_fetch_journeys(
            origin=origin,
            destination=destination,
            earliest_time=target_time - window if mode == "arrival" else target_time,
            latest_time=target_time if mode == "arrival" else target_time + window,
            mode=mode,
            force_refresh=refresh,
        )

        serializer = JourneySerializer(journeys, many=True)
        return Response({"journeys": serializer.data})
