from django.db import transaction

from encounters.models import Encounter, EncounterLeg
from transport.models import Journey, Leg, Trip


def find_encounter_runs(
    journey_a: Journey, journey_b: Journey
) -> list[list[tuple[Leg, Leg]]]:
    """
    Find all common substrings (runs of consecutive matching legs) between two journeys.

    Args:
        journey_a: First journey to compare
        journey_b: Second journey to compare

    Returns:
        List of runs, where each run is a list of consecutive matching leg pairs
    """
    legs_a = list(journey_a.legs.order_by("sequence"))
    legs_b = list(journey_b.legs.order_by("sequence"))

    runs = []
    used_b_indices = set()  # Prevent double-counting

    i = 0
    while i < len(legs_a):
        for j in range(len(legs_b)):
            if j in used_b_indices:
                continue
            if legs_a[i].matches(legs_b[j]):
                # Found start of a match — extend it as far as possible
                run = []
                k = 0
                while (
                    i + k < len(legs_a)
                    and j + k < len(legs_b)
                    and legs_a[i + k].matches(legs_b[j + k])
                ):
                    run.append((legs_a[i + k], legs_b[j + k]))
                    used_b_indices.add(j + k)
                    k += 1
                runs.append(run)
                i += k - 1
                break
        i += 1

    return runs


def find_encounters_for_trip(trip_id: int) -> list[Encounter]:
    """
    Find and save all encounters between a Trip and all AWAY trips on the same date.
    Works for both USER and AWAY trip types.

    Args:
        trip_id: ID of the Trip to find encounters for

    Returns:
        List of created Encounter objects

    Raises:
        Trip.DoesNotExist: If the trip_id doesn't exist
    """
    trip = Trip.objects.prefetch_related("journeys__legs").get(id=trip_id)

    # Find all AWAY trips on the same date (excluding self if it's an AWAY trip)
    other_trips = (
        Trip.objects.filter(trip_type=Trip.TripType.AWAY, travel_date=trip.travel_date)
        .exclude(id=trip_id)
        .prefetch_related("journeys__legs")
    )

    encounters = []

    with transaction.atomic():
        for my_journey in trip.journeys.all():
            for other_trip in other_trips:
                for other_journey in other_trip.journeys.all():
                    runs = find_encounter_runs(my_journey, other_journey)

                    for run in runs:
                        # Create Encounter
                        encounter = Encounter(
                            journey_a=my_journey, journey_b=other_journey
                        )
                        encounter.save()

                        # Create EncounterLegs
                        for sequence, (leg_a, leg_b) in enumerate(run, start=1):
                            EncounterLeg.objects.create(
                                encounter=encounter,
                                leg_a=leg_a,
                                leg_b=leg_b,
                                sequence=sequence,
                            )

                        encounters.append(encounter)

    return encounters


def find_encounters_for_away_trip(away_trip_id: int) -> list[Encounter]:
    """
    Legacy function for backward compatibility.
    Now just calls find_encounters_for_trip().

    Args:
        away_trip_id: ID of the Trip (with type=AWAY) to find encounters for

    Returns:
        List of created Encounter objects
    """
    return find_encounters_for_trip(away_trip_id)
