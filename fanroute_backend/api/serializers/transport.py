from rest_framework import serializers
from transport.models import Station, Leg, Journey, Trip


class StationSerializer(serializers.ModelSerializer):
    # Keep the existing API field for clients while the model uses MOTIS stop IDs.
    ibnr = serializers.CharField(source="stop_id", read_only=True)

    class Meta:
        model = Station
        fields = ["id", "name", "ibnr"]


class LegSerializer(serializers.ModelSerializer):
    origin = StationSerializer(read_only=True)
    destination = StationSerializer(read_only=True)

    class Meta:
        model = Leg
        fields = [
            "id",
            "origin",
            "destination",
            "departure_time",
            "arrival_time",
            "train_type",
            "train_number",
            "sequence",
        ]


class JourneySerializer(serializers.ModelSerializer):
    origin = StationSerializer(read_only=True)
    destination = StationSerializer(read_only=True)
    legs = LegSerializer(many=True, read_only=True)

    class Meta:
        model = Journey
        fields = [
            "id",
            "origin",
            "destination",
            "departure_time",
            "arrival_time",
            "legs",
        ]


class TripSerializer(serializers.ModelSerializer):
    journeys = JourneySerializer(many=True, read_only=True)
    journey_ids = serializers.ListField(
        child=serializers.IntegerField(), write_only=True, required=False
    )
    team_name = serializers.SerializerMethodField()

    class Meta:
        model = Trip
        fields = [
            "id",
            "trip_type",
            "origin",
            "destination",
            "travel_date",
            "journeys",
            "journey_ids",
            "team_name",
            "created_at",
        ]
        read_only_fields = ["trip_type", "created_at", "team_name"]

    def get_team_name(self, obj):
        return obj.team.name if obj.team else None

    def create(self, validated_data):
        journey_ids = validated_data.pop("journey_ids", [])
        validated_data["trip_type"] = Trip.TripType.USER
        trip = Trip.objects.create(**validated_data)
        if journey_ids:
            trip.journeys.set(Journey.objects.filter(id__in=journey_ids))
        return trip
