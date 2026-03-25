from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from transport.models import Trip
from encounters.services.encounter_finder import find_encounters_for_trip
from api.serializers.transport import TripSerializer
from api.serializers.encounters import EncounterSerializer


class TripViewSet(viewsets.ModelViewSet):
    """
    ViewSet for user trips.
    Provides CRUD operations and encounter finding.
    """

    queryset = Trip.objects.filter(trip_type=Trip.TripType.USER).prefetch_related(
        "journeys"
    )
    serializer_class = TripSerializer

    @action(detail=True, methods=["get"])
    def encounters(self, request, pk=None):
        """
        GET /api/trips/{id}/encounters/

        Find all encounters between this trip and away fans on the same day.
        """
        trip = self.get_object()
        encounters = find_encounters_for_trip(trip.id)
        serializer = EncounterSerializer(
            encounters, many=True, context={"user_trip_id": trip.id}
        )
        return Response({"encounters": serializer.data})
