from django.db import models
from django.core.exceptions import ValidationError


class Encounter(models.Model):
    leg_a = models.ForeignKey(
        "transport.leg", on_delete=models.CASCADE, related_name="encounters_as_a"
    )

    leg_b = models.ForeignKey(
        "transport.leg", on_delete=models.CASCADE, related_name="encounters_as_b"
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["leg_a", "leg_b"], name="unique_encounter_pair"
            )
        ]

    def clean(self):
        if self.leg_a.journey == self.leg_b.journey:
            raise ValidationError(
                "Encounter must involve legs from different journeys."
            )

        self.__reorder_legs_based_on_pk()

    def __reorder_legs_based_on_pk(self):
        if self.leg_a.pk and self.leg_b.pk and self.leg_a.pk > self.leg_b.pk:
            self.leg_a, self.leg_b = self.leg_b, self.leg_a

    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)

    def __str__(self):
        trip_a = self.leg_a.journey.away_trips.first()
        trip_b = self.leg_b.journey.away_trips.first()
        team_a = trip_a.match.away_team.name if trip_a else "?"
        team_b = trip_b.match.away_team.name if trip_b else "?"
        return f"{team_a} ↔ {team_b} ({self.leg_a.origin} → {self.leg_a.destination})"


class AwayTrip(models.Model):
    match = models.ForeignKey(
        "football.Match", on_delete=models.CASCADE, related_name="away_trips"
    )
    origin = models.CharField(max_length=100)
    destination = models.CharField(max_length=100)

    journeys = models.ManyToManyField(
        "transport.Journey", related_name="away_trips", blank=True
    )

    @property
    def team(self):
        return self.match.away_team

    def __str__(self):
        return f"{self.match.away_team.name}: {self.origin} → {self.destination}"
