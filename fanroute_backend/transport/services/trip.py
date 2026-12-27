from django.db import transaction

from transport.models import Journey, Trip
from transport.services.railway import BERLIN_TIME


@transaction.atomic
def save_user_trip(journey: Journey, trip: Trip | None = None) -> Trip:
    if trip is None:
        trip = Trip()
    trip.trip_type = Trip.TripType.USER
    trip.origin = journey.origin.name
    trip.destination = journey.destination.name
    trip.travel_date = journey.departure_time.astimezone(BERLIN_TIME).date()
    trip.save()
    trip.journeys.set([journey])
    return trip
