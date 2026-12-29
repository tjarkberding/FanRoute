from unittest.mock import patch

from django.test import TestCase

from transport.services.railway import RailwayService
from transport.tests.fake_transitous import (
    FRANKFURT_HBF, GEOCODE, MUNICH_HBF, FakeTransitous, geocode_match,
)


class MainStationTestCase(TestCase):
    def find(self, city, geocode=None):
        self.api = FakeTransitous(geocode=geocode)
        with patch("transport.services.railway.requests.get", side_effect=self.api):
            return RailwayService().find_main_station(city)

    def test_most_important_station_wins_over_text_rank(self):
        station = self.find("Frankfurt am Main")
        self.assertEqual(station.geocode_id, FRANKFURT_HBF["id"])
        self.assertEqual(station.name, "Frankfurt (M) Hbf")

    def test_geocode_ignores_extra_match_without_country(self):
        unknown = geocode_match("unknown", "Frankfurt Hbf", "Frankfurt am Main", 1)
        del unknown["country"]
        geocode = {**GEOCODE, "Frankfurt am Main": [unknown, FRANKFURT_HBF]}
        self.assertEqual(self.find("Frankfurt am Main", geocode).geocode_id, FRANKFURT_HBF["id"])

    def test_lookup_asks_for_german_named_rail_stations(self):
        self.find("München")
        self.assertEqual(self.api.params_for("/v1/geocode"), [{
            "text": "München",
            "type": "STOP",
            "mode": "HIGHSPEED_RAIL,LONG_DISTANCE,REGIONAL_RAIL",
            "language": "de",
            "numResults": 10,
        }])

    def test_common_spellings_resolve_to_the_german_city(self):
        for city, expected in (
            ("Munich", MUNICH_HBF), ("Frankfurt", FRANKFURT_HBF), ("  frankfurt ", FRANKFURT_HBF),
            ("münchen", MUNICH_HBF), ("München Hbf", MUNICH_HBF),
            ("Frankfurt am Main Hauptbahnhof", FRANKFURT_HBF),
        ):
            with self.subTest(city=city):
                geocode = {**GEOCODE, "münchen": GEOCODE["München"]}
                self.assertEqual(self.find(city, geocode).geocode_id, expected["id"])

    def test_stations_abroad_or_in_another_place_are_ignored(self):
        geocode = {"Berlin": [
            geocode_match("co", "Berlin", "Berlin", 9e-5, country="CO"),
            geocode_match("elsewhere", "Berlin", "Seedorf", 8e-5),
            geocode_match("hbf", "Berlin Hbf", "Berlin", 5.6e-5),
        ]}
        self.assertEqual(self.find("Berlin", geocode).geocode_id, "hbf")

    def test_official_longer_city_name_still_matches(self):
        geocode = {"Freiburg": [
            geocode_match("freiburg", "Freiburg ZOB", "Freiburg im Breisgau", 1.2e-5),
        ]}
        self.assertEqual(self.find("Freiburg", geocode).geocode_id, "freiburg")

    def test_city_without_a_station_in_it_resolves_to_nothing(self):
        geocode = {"Halle": [geocode_match("other", "Halle Hbf", "Hallein", 1e-5)]}
        self.assertIsNone(self.find("Halle", geocode))

    def test_english_names_and_ascii_umlaut_spellings_resolve(self):
        geocode = {
            "Köln": [geocode_match("koeln", "Köln Hbf", "Köln", 2.1e-5)],
            "Nürnberg": [geocode_match("nuernberg", "Nürnberg Hbf", "Nürnberg", 2.6e-5)],
            "Hannover": [geocode_match("hannover", "Hannover Hbf", "Hannover", 7.9e-5)],
            # The geocoder finds the German city from the ASCII spelling itself.
            "Muenchen": [geocode_match("muenchen", "MUENCHEN HBF", "München", 4.9e-5)],
        }
        for city, expected in (
            ("Cologne", "koeln"), ("Nuremberg", "nuernberg"), ("Hanover", "hannover"),
            ("Muenchen", "muenchen"), ("Muenchen Hbf", "muenchen"),
            # The geocoder finds nothing for this one, so the umlaut is restored.
            ("Koeln", "koeln"),
        ):
            with self.subTest(city=city):
                self.assertEqual(self.find(city, geocode).geocode_id, expected)

    def test_a_station_can_be_named_directly(self):
        geocode = {
            "Berlin Ostbahnhof": [
                geocode_match("ulm", "Ulm Ostbahnhof", "Ulm", 4.4e-7),
                geocode_match("ost", "Berlin Ostbahnhof", "Berlin", 2.2e-5),
            ],
            "Hamburg Altona": [
                geocode_match("altona", "Hamburg-Altona", "Hamburg", 5.8e-6),
                geocode_match("hbf", "Hamburg Hbf", "Hamburg", 3e-5),
            ],
        }
        for name, expected in (("Berlin Ostbahnhof", "ost"), ("Hamburg Altona", "altona")):
            with self.subTest(name=name):
                self.assertEqual(self.find(name, geocode).geocode_id, expected)

    def test_a_station_name_that_only_resembles_the_input_is_not_accepted(self):
        geocode = {"Halle": [
            geocode_match("be", "Halle", "Halle", 7e-6, country="BE"),
            geocode_match("hallein", "Halle Hbf", "Hallein", 1e-5),
            geocode_match("lotte", "Halen", "Lotte", 4.5e-7),
        ]}
        self.assertIsNone(self.find("Halle", geocode))
