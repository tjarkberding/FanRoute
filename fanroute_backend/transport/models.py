from django.db import models
from django.db.models import Q
from django.core.exceptions import ValidationError

# Shared because a user's Trip copies its station names.
STATION_NAME_MAX_LENGTH = 200


class Station(models.Model):
    name = models.CharField(max_length=STATION_NAME_MAX_LENGTH)
    stop_id = models.CharField(max_length=255, unique=True)

    def __str__(self) -> str:
        return self.name


class Journey(models.Model):
    origin = models.ForeignKey(
        Station, on_delete=models.CASCADE, related_name="departures"
    )
    destination = models.ForeignKey(
        Station, on_delete=models.CASCADE, related_name="arrivals"
    )
    departure_time = models.DateTimeField()
    arrival_time = models.DateTimeField()

    def __str__(self) -> str:
        departure = self.departure_time.strftime('%d.%m %H:%M')
        arrival = self.arrival_time.strftime('%d.%m %H:%M')
        return f"{self.origin} ({departure}) → {self.destination} ({arrival})"


class Leg(models.Model):
    journey = models.ForeignKey(Journey, on_delete=models.CASCADE, related_name="legs")
    origin = models.ForeignKey(
        Station, on_delete=models.CASCADE, related_name="leg_departures"
    )
    destination = models.ForeignKey(
        Station, on_delete=models.CASCADE, related_name="leg_arrivals"
    )
    departure_time = models.DateTimeField()
    arrival_time = models.DateTimeField()
    train_type = models.CharField(max_length=20, blank=True)
    train_number = models.CharField(max_length=50, blank=True)
    sequence = models.PositiveIntegerField(default=0)  # order within a journey
    stops_loaded = models.BooleanField(default=False)

    class Meta:
        ordering = ["journey", "sequence"]

    def __str__(self):
        departure = self.departure_time.strftime('%d.%m %H:%M')
        arrival = self.arrival_time.strftime('%d.%m %H:%M')
        return f"{self.origin} ({departure}) → {self.destination} ({arrival})"

    @property
    def identity(self) -> tuple:
        """What makes two saved rows the same Leg."""
        return (
            self.origin_id,
            self.destination_id,
            self.departure_time,
            self.arrival_time,
            self.train_type,
            self.train_number,
        )

    def matches(self, other: "Leg") -> bool:
        """Check if this leg represents the same Leg as another Leg."""
        return self.identity == other.identity


class LegStop(models.Model):
    leg = models.ForeignKey(Leg, on_delete=models.CASCADE, related_name="stops")
    station = models.ForeignKey(Station, on_delete=models.CASCADE, related_name="leg_stops")
    sequence = models.PositiveIntegerField()
    arrival_time = models.DateTimeField(null=True, blank=True)
    departure_time = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["sequence"]
        constraints = [
            models.UniqueConstraint(fields=["leg", "sequence"], name="unique_leg_stop_sequence")
        ]


class JourneySearch(models.Model):
    """A journey search the API has answered, with the Journeys of that answer.

    Repeating the same search returns exactly these. The station keys are those of
    the searched stations, which can differ from a Journey's origin and destination,
    e.g. when a train leaves from a separate low-level station.
    """

    class Mode(models.TextChoices):
        """Which time of a Journey the search window applies to."""

        ARRIVAL = "arrival", "Arrival"
        DEPARTURE = "departure", "Departure"

        @property
        def time_field(self) -> str:
            return f"{self.value}_time"

    search_origin_id = models.CharField(max_length=255)
    search_destination_id = models.CharField(max_length=255)
    mode = models.CharField(max_length=10, choices=Mode.choices)
    earliest_time = models.DateTimeField()
    latest_time = models.DateTimeField()
    max_results = models.PositiveIntegerField()
    journey_count = models.PositiveIntegerField(null=True)
    journeys = models.ManyToManyField(Journey, related_name="searches")

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=[
                    "search_origin_id",
                    "search_destination_id",
                    "mode",
                    "earliest_time",
                    "latest_time",
                    "max_results",
                ],
                name="unique_journey_search",
            )
        ]


class Trip(models.Model):
    """Represents a trip with one or more journey options."""

    class TripType(models.TextChoices):
        AWAY = "AWAY", "Away Trip"
        USER = "USER", "User Trip"

    class Direction(models.TextChoices):
        OUTBOUND = "OUTBOUND", "Way there"
        RETURN = "RETURN", "Way home"

    trip_type = models.CharField(max_length=10, choices=TripType.choices)
    direction = models.CharField(max_length=10, choices=Direction.choices, null=True, blank=True)
    searched_at = models.DateTimeField(null=True, blank=True)
    searched_kickoff = models.DateTimeField(null=True, blank=True)
    origin = models.CharField(max_length=STATION_NAME_MAX_LENGTH)
    destination = models.CharField(max_length=STATION_NAME_MAX_LENGTH)
    travel_date = models.DateField()
    journeys = models.ManyToManyField(Journey, related_name="trips", blank=True)

    # Optional FK to Match (required for AWAY, null for USER)
    match = models.ForeignKey(
        "football.Match",
        on_delete=models.CASCADE,
        related_name="trips",
        null=True,
        blank=True,
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["match", "direction"],
                condition=Q(trip_type="AWAY"),
                name="unique_fan_trip_direction",
            ),
            models.CheckConstraint(
                condition=(
                    Q(trip_type="AWAY", direction__isnull=False,
                      direction__in=["OUTBOUND", "RETURN"])
                    | Q(trip_type="USER", direction__isnull=True)
                ),
                name="fan_trip_direction_required",
            ),
        ]

    def clean(self):
        if self.trip_type == self.TripType.AWAY and not self.direction:
            self.direction = self.Direction.OUTBOUND
        if self.trip_type == self.TripType.AWAY and not self.match:
            raise ValidationError("AWAY trips must have a match.")

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    @property
    def team(self):
        """Returns away team for AWAY trips, None for USER trips."""
        return self.match.away_team if self.match else None

    def __str__(self):
        if self.trip_type == self.TripType.AWAY and self.team:
            return f"{self.team.name}: {self.origin} → {self.destination}"
        return f"User: {self.origin} → {self.destination} ({self.travel_date})"
