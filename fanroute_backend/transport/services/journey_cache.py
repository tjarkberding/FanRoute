"""Which Journeys answered which search."""
from django.db import transaction
from django.db.models import Q

from transport.models import Journey, JourneySearch


class JourneyCache:
    """Stores the answers to journey searches.

    A search is a dict holding every identifying field of JourneySearch.
    """

    def find(self, search: dict) -> list[Journey] | None:
        """The Journeys that answered exactly this search, or None if it has no answer."""
        record = JourneySearch.objects.filter(**search).first()
        if not record:
            return None
        journeys = list(self._ordered(record.journeys, search))
        if record.journey_count != len(journeys):
            return None
        if record.journeys.filter(Q(legs__isnull=True) | Q(legs__stops_loaded=False)).exists():
            return None
        return journeys

    @transaction.atomic
    def store(
        self, search: dict, journeys: list[Journey], cache_empty: bool = False
    ) -> list[Journey]:
        """Replace the answer to a search by those of the Journeys that fit it.

        Journeys of an earlier answer are kept, because Trips may refer to them.
        """
        time_field = JourneySearch.Mode(search["mode"]).time_field
        in_window = Journey.objects.filter(
            pk__in=[journey.pk for journey in journeys],
            **{f"{time_field}__gte": search["earliest_time"]},
            **{f"{time_field}__lte": search["latest_time"]},
        )
        answer = list(self._ordered(in_window, search)[: search["max_results"]])
        if answer or cache_empty:
            record, _ = JourneySearch.objects.get_or_create(**search)
            record.journeys.set(answer)
            record.journey_count = len(answer)
            record.save(update_fields=["journey_count"])
        else:
            JourneySearch.objects.filter(**search).delete()
        return answer

    def _ordered(self, journeys, search: dict):
        time_field = JourneySearch.Mode(search["mode"]).time_field
        ordering = f"-{time_field}" if search["mode"] == JourneySearch.Mode.ARRIVAL else time_field
        return journeys.order_by(ordering, "pk")
