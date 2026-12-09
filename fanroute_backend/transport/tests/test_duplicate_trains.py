"""One train can be listed by two feeds. Fixtures follow a live Düsseldorf answer."""
from django.test import TestCase

from transport.models import Station
from transport.services.mapper import JourneyMapper


def stop(stop_id, name, lat, lon):
    return {"stopId": stop_id, "name": name, "lat": lat, "lon": lon}


DE_DUESSELDORF = stop("de-DELFI_de:05111:18235:93:16", "Düsseldorf Hbf", 51.219543, 6.794776)
DE_FRANKFURT = stop("de-DELFI_de:06412:10_G", "Frankfurt (Main) Hbf", 50.10668, 8.662828)
NL_DUESSELDORF = stop("nl-OpenOV_2992597", "Düsseldorf Hbf", 51.219948, 6.79429)
NL_FRANKFURT = stop("nl-OpenOV_2992792", "Frankfurt (M) Hbf", 50.10712, 8.66383)


def itinerary(origin, destination, train, start="07:46", end="09:27", mode="HIGHSPEED_RAIL"):
    return {"legs": [{
        "mode": mode,
        "tripShortName": train,
        "from": origin,
        "to": destination,
        "scheduledStartTime": f"2026-12-12T{start}:00Z",
        "scheduledEndTime": f"2026-12-12T{end}:00Z",
    }]}


GERMAN = itinerary(DE_DUESSELDORF, DE_FRANKFURT, "ICE 121")
DUTCH = itinerary(NL_DUESSELDORF, NL_FRANKFURT, "121", start="07:47")


class DuplicateTrainTestCase(TestCase):
    def test_the_same_train_from_a_second_feed_is_saved_once(self):
        for answer in ([GERMAN, DUTCH], [DUTCH, GERMAN]):
            with self.subTest(first=answer[0]["legs"][0]["tripShortName"]):
                journeys = JourneyMapper().create_journeys(answer)

                self.assertEqual([j.legs.get().train_type for j in journeys], ["ICE"])
                self.assertEqual(
                    set(Station.objects.values_list("stop_id", flat=True)),
                    {"de:05111:18235", "de:06412:10"},
                )

    def test_trains_that_could_differ_are_all_kept(self):
        far_away = stop("nl-OpenOV_1", "Frankfurt (M) Süd", 50.0993, 8.6865)
        cases = {
            "another number": itinerary(NL_DUESSELDORF, NL_FRANKFURT, "123", start="07:47"),
            "another type": itinerary(NL_DUESSELDORF, NL_FRANKFURT, "IC 121", start="07:47"),
            "another mode": itinerary(
                NL_DUESSELDORF, NL_FRANKFURT, "121", start="07:47", mode="REGIONAL_RAIL"
            ),
            "later departure": itinerary(NL_DUESSELDORF, NL_FRANKFURT, "121", start="07:49"),
            "later arrival": itinerary(NL_DUESSELDORF, NL_FRANKFURT, "121", end="09:30"),
            "other station": itinerary(NL_DUESSELDORF, far_away, "121", start="07:47"),
        }
        for case, other in cases.items():
            with self.subTest(case):
                self.assertEqual(len(JourneyMapper().create_journeys([GERMAN, other])), 2)

    def test_two_listings_with_german_station_numbers_are_kept(self):
        other = itinerary(DE_DUESSELDORF, DE_FRANKFURT, "121", start="07:47")
        self.assertEqual(len(JourneyMapper().create_journeys([GERMAN, other])), 2)

    def test_unnumbered_trains_are_never_treated_as_the_same(self):
        german = itinerary(DE_DUESSELDORF, DE_FRANKFURT, "")
        dutch = itinerary(NL_DUESSELDORF, NL_FRANKFURT, "", start="07:47")
        self.assertEqual(len(JourneyMapper().create_journeys([german, dutch])), 2)

    def test_a_change_between_two_listings_of_one_train_is_not_another_journey(self):
        nl_cologne = stop("nl-OpenOV_2993267", "Köln Hbf", 50.943558, 6.958315)
        de_cologne = stop("de-DELFI_de:05315:11201", "Köln Hbf", 50.94303, 6.958729)
        # The Dutch listing up to Köln, then the German listing of the same train.
        spliced = {"legs": [
            *itinerary(NL_DUESSELDORF, nl_cologne, "121", "07:47", "08:11")["legs"],
            {"mode": "WALK"},
            *itinerary(de_cologne, DE_FRANKFURT, "ICE 121", "08:14", "09:27")["legs"],
        ]}

        journeys = JourneyMapper().create_journeys([GERMAN, spliced])

        self.assertEqual([j.legs.count() for j in journeys], [1])
        self.assertFalse(Station.objects.filter(stop_id__startswith="nl-").exists())
