from rest_framework import serializers
from transport.models import Station, Leg, Journey, Trip
from transport.services.trip import save_user_trip


class StationSerializer(serializers.ModelSerializer):
    # Keep the existing API field for clients while the model uses MOTIS stop IDs.
    ibnr = serializers.CharField(source="stop_id", read_only=True)

    class Meta:
        model = Station
        fields = ["id", "name", "ibnr"]


class LegStopSerializer(serializers.Serializer):
    station = StationSerializer(read_only=True)
    arrival_time = serializers.DateTimeField(allow_null=True)
    departure_time = serializers.DateTimeField(allow_null=True)


class LegSerializer(serializers.ModelSerializer):
    origin = StationSerializer(read_only=True)
    destination = StationSerializer(read_only=True)
    stops = LegStopSerializer(many=True, read_only=True)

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
            "stops_loaded",
            "stops",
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

    def validate(self, attrs):
        extra_fields = set(self.initial_data) - {"journey_id"}
        if extra_fields:
            raise serializers.ValidationError(
                {field: "This field is not allowed." for field in extra_fields}
            )
        if self.instance is not None and "journey_id" not in attrs:
            raise serializers.ValidationError({"journey_id": "This field is required."})
        return attrs

    def create(self, validated_data):
        journey = validated_data.pop("journey_id")
        return save_user_trip(journey)

    def update(self, instance, validated_data):
        journey = validated_data.pop("journey_id")
        return save_user_trip(journey, instance)
