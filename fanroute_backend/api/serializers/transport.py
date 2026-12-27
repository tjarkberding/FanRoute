from zoneinfo import ZoneInfo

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
    journey_id = serializers.PrimaryKeyRelatedField(
        queryset=Journey.objects.all(), write_only=True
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
            "journey_id",
            "team_name",
            "created_at",
        ]
        read_only_fields = [
            "trip_type",
            "origin",
            "destination",
            "travel_date",
            "created_at",
            "team_name",
        ]

    def get_team_name(self, obj):
        return obj.team.name if obj.team else None

    def create(self, validated_data):
        journey = validated_data.pop("journey_id")
        trip = Trip.objects.create(
            trip_type=Trip.TripType.USER,
            origin=journey.origin.name,
            destination=journey.destination.name,
            travel_date=journey.departure_time.astimezone(
                ZoneInfo("Europe/Berlin")
            ).date(),
        )
        trip.journeys.add(journey)
        return trip

    def update(self, instance, validated_data):
        journey = validated_data.pop("journey_id", None)
        if journey is not None:
            instance.origin = journey.origin.name
            instance.destination = journey.destination.name
            instance.travel_date = journey.departure_time.astimezone(
                ZoneInfo("Europe/Berlin")
            ).date()
            instance.save()
            instance.journeys.set([journey])
        return instance
