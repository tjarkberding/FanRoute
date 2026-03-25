from rest_framework import serializers
from encounters.models import Encounter, EncounterLeg
from .transport import LegSerializer


class EncounterLegSerializer(serializers.ModelSerializer):
    leg_a = LegSerializer(read_only=True)
    leg_b = LegSerializer(read_only=True)

    class Meta:
        model = EncounterLeg
        fields = ["sequence", "leg_a", "leg_b"]


class EncounterSerializer(serializers.ModelSerializer):
    encounter_legs = EncounterLegSerializer(many=True, read_only=True)
    other_trip = serializers.SerializerMethodField()

    class Meta:
        model = Encounter
        fields = ["id", "other_trip", "encounter_legs"]

    def get_other_trip(self, obj):
        """Return the 'other' trip (not the user's trip)."""
        user_trip_id = self.context.get("user_trip_id")

        # Find which journey belongs to the other trip
        trip_a = obj.journey_a.trips.first()
        trip_b = obj.journey_b.trips.first()

        other_trip = trip_b if (trip_a and trip_a.id == user_trip_id) else trip_a

        if other_trip:
            return {
                "id": other_trip.id,
                "trip_type": other_trip.trip_type,
                "team_name": other_trip.team.name if other_trip.team else None,
                "origin": other_trip.origin,
                "destination": other_trip.destination,
            }
        return None
