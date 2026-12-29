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
        "journeys__origin",
        "journeys__destination",
        "journeys__legs__origin",
        "journeys__legs__destination",
        "journeys__legs__stops__station",
    )
    serializer_class = TripSerializer

    @action(detail=True, methods=["get"])
    def encounters(self, request, pk=None):
        """
        GET /api/trips/{id}/encounters/

        Find Encounters with Fan group Trips dated from one day before to one day after this Trip.
        """
        trip = self.get_object()
        encounters = find_encounters_for_trip(trip.id)
        serializer = EncounterSerializer(encounters, many=True)
        return Response({"encounters": serializer.data})
