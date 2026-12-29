from rest_framework import serializers

from .transport import LegSerializer


class EncounterTripSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    trip_type = serializers.CharField()
    direction = serializers.CharField()
    team_name = serializers.SerializerMethodField()
    origin = serializers.CharField()
    destination = serializers.CharField()

    def get_team_name(self, obj):
        return obj.team.name if obj.team else None


class FanOptionSerializer(serializers.Serializer):
    id = serializers.IntegerField(source="journey.id")
    departure_time = serializers.DateTimeField(source="journey.departure_time")
    legs = LegSerializer(source="journey.legs", many=True, read_only=True)
    includes_stretch = serializers.BooleanField()


class EncounterCoverageSerializer(serializers.Serializer):
    included = serializers.IntegerField()
    total = serializers.IntegerField()


class EncounterSerializer(serializers.Serializer):
    other_trip = EncounterTripSerializer()
    legs = LegSerializer(many=True, read_only=True)
    journey_ids = serializers.ListField(child=serializers.IntegerField())
    fan_options = FanOptionSerializer(many=True)
    coverage = EncounterCoverageSerializer()
