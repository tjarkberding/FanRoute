from django.db import models
from django.core.exceptions import ValidationError


class Encounter(models.Model):
    """Represents a shared train segment between two journeys (one or more consecutive legs)."""

    journey_a = models.ForeignKey(
        "transport.Journey", on_delete=models.CASCADE, related_name="encounters_as_a"
    )
    journey_b = models.ForeignKey(
        "transport.Journey", on_delete=models.CASCADE, related_name="encounters_as_b"
    )

    def clean(self):
        if self.journey_a_id == self.journey_b_id:
            raise ValidationError("Encounter must involve different journeys.")
        self._reorder_journeys_based_on_pk()

    def _reorder_journeys_based_on_pk(self):
        if (
            self.journey_a_id
            and self.journey_b_id
            and self.journey_a_id > self.journey_b_id
        ):
            self.journey_a, self.journey_b = self.journey_b, self.journey_a

    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)

    def __str__(self):
        trip_a = self.journey_a.trips.first()
        trip_b = self.journey_b.trips.first()

        def trip_label(trip):
            if not trip:
                return "?"
            if trip.trip_type == "AWAY" and trip.team:
                return trip.team.name
            return f"User ({trip.origin})"

        label_a = trip_label(trip_a)
        label_b = trip_label(trip_b)

        first_leg = self.encounter_legs.first()
        if first_leg:
            return f"{label_a} ↔ {label_b} ({first_leg.leg_a.origin} → {first_leg.leg_a.destination})"
        return f"{label_a} ↔ {label_b}"


class EncounterLeg(models.Model):
    """A single leg pair within an encounter (consecutive legs form one encounter)."""

    encounter = models.ForeignKey(
        Encounter, on_delete=models.CASCADE, related_name="encounter_legs"
    )
    leg_a = models.ForeignKey(
        "transport.Leg", on_delete=models.CASCADE, related_name="encounter_legs_as_a"
    )
    leg_b = models.ForeignKey(
        "transport.Leg", on_delete=models.CASCADE, related_name="encounter_legs_as_b"
    )
    sequence = models.PositiveIntegerField()

    class Meta:
        ordering = ["encounter", "sequence"]

    def __str__(self):
        return f"Leg {self.sequence}: {self.leg_a.origin} → {self.leg_a.destination}"
