import assert from "node:assert/strict";
import { chromium } from "playwright";

const BASE_URL = process.env.BASE_URL || "http://127.0.0.1:5173";
const station = (id, name) => ({ id, name, ibnr: String(id) });
const frankfurt = station(1, "Frankfurt");
const mannheim = station(2, "Mannheim");
const stuttgart = station(3, "Stuttgart");
const leg = (id, origin, destination, departure, arrival, number, sequence) => ({
  id, origin, destination, departure_time: departure, arrival_time: arrival,
  train_type: "ICE", train_number: number, sequence,
});
const firstLeg = leg(1, frankfurt, mannheim, "2026-10-10T08:00:00+02:00", "2026-10-10T09:00:00+02:00", "123", 0);
const earlierLeg = leg(4, frankfurt, mannheim, "2026-10-10T07:00:00+02:00", "2026-10-10T09:00:00+02:00", "122", 0);
const sharedLeg = leg(2, mannheim, stuttgart, "2026-10-10T09:10:00+02:00", "2026-10-10T10:00:00+02:00", "456", 1);
const otherLeg = leg(3, frankfurt, stuttgart, "2026-10-10T11:00:00+02:00", "2026-10-10T12:00:00+02:00", "789", 0);
const journey = (id, legs) => ({
  id, origin: frankfurt, destination: stuttgart,
  departure_time: legs[0].departure_time, arrival_time: legs.at(-1).arrival_time, legs,
});
const trip = (id, journeys) => ({
  id, trip_type: "USER", origin: "Frankfurt", destination: id === 1 ? "Stuttgart" : "München",
  travel_date: "2026-10-10", journeys, team_name: null, created_at: "2026-10-01T00:00:00Z",
});
const trips = [
  trip(1, [journey(10, [firstLeg, sharedLeg]), journey(11, [earlierLeg, sharedLeg]), journey(12, [otherLeg])]),
  trip(2, [journey(12, [firstLeg, sharedLeg]), journey(13, [{ ...firstLeg, id: 21 }, { ...sharedLeg, id: 22 }])]),
  trip(3, [journey(14, [sharedLeg]), journey(15, [{ ...sharedLeg, id: 23, departure_time: "2026-10-10T09:10:00.000001+02:00" }])]),
];
const overnightJourney = journey(90, [
  leg(90, frankfurt, mannheim, "2026-10-09T23:50:00+02:00", "2026-10-10T00:40:00+02:00", "123", 0),
  leg(91, mannheim, stuttgart, "2026-10-10T00:50:00+02:00", "2026-10-10T01:50:00+02:00", "456", 1),
]);
const upcomingJourney = journey(91, [
  leg(92, frankfurt, stuttgart, "2026-10-10T00:45:00+02:00", "2026-10-10T01:55:00+02:00", "789", 0),
]);
const encounter = {
  other_trip: { id: 20, trip_type: "AWAY", direction: "OUTBOUND", team_name: "Stuttgart", origin: "Frankfurt", destination: "Stuttgart" },
  legs: [sharedLeg], journey_ids: [10, 11],
  fan_options: [
    { id: 30, departure_time: firstLeg.departure_time, legs: [{ ...firstLeg, id: 31 }, { ...sharedLeg, id: 35, departure_time: "2026-10-10T09:10:00.000001+02:00" }, { ...sharedLeg, id: 38, train_type: "IC" }, { ...sharedLeg, id: 32 }], includes_stretch: true },
    { id: 33, departure_time: otherLeg.departure_time, legs: [{ ...otherLeg, id: 34 }], includes_stretch: false },
    { id: 36, departure_time: earlierLeg.departure_time, legs: [earlierLeg, { ...sharedLeg, id: 37 }], includes_stretch: true },
  ],
  coverage: { included: 2, total: 3 },
};

const savedEncounter = {
  ...encounter, legs: [overnightJourney.legs[1]], journey_ids: [overnightJourney.id],
};

// 15 options, of which `count` have a Shared stretch. The first four never do.
const fifteenOptions = (count) => Array.from({ length: 15 }, (_, i) => ({
  id: 100 + i, departure_time: `2026-10-10T${String(6 + Math.floor(i / 4)).padStart(2, "0")}:${String((i % 4) * 15).padStart(2, "0")}:00+02:00`,
  legs: [firstLeg, sharedLeg], includes_stretch: i >= 4 && i < 4 + count,
}));
const encounterWith = (legs, count) => ({
  ...encounter, legs, fan_options: fifteenOptions(count), coverage: { included: count, total: 15 },
});
const bothDirections = [
  encounterWith([firstLeg, sharedLeg], 3),
  encounterWith([sharedLeg], 5),
  encounterWith([sharedLeg], 6),
  encounterWith([sharedLeg], 7),
  { ...encounterWith([sharedLeg], 3), other_trip: { ...encounter.other_trip, id: 21, direction: "RETURN", origin: "Stuttgart", destination: "Frankfurt" } },
];
const twelveFanTrips = Array.from({ length: 12 }, (_, i) => ({
  ...encounter, other_trip: { ...encounter.other_trip, id: 20 + i },
}));
const sameStationsOnDifferentTrains = [
  { ...encounter, legs: [firstLeg], journey_ids: [10] },
  { ...encounter, legs: [earlierLeg], journey_ids: [11] },
  { ...encounter, legs: [sharedLeg], journey_ids: [10, 11] },
];
const ulm = station(4, "Ulm");
const augsburg = station(5, "Augsburg");
const longJourney = journey(60, [
  firstLeg, sharedLeg,
  leg(61, stuttgart, ulm, "2026-10-10T10:10:00+02:00", "2026-10-10T11:00:00+02:00", "61", 2),
  leg(62, ulm, augsburg, "2026-10-10T11:10:00+02:00", "2026-10-10T12:00:00+02:00", "62", 3),
]);
const separateStretches = [
  { ...encounter, legs: [firstLeg, sharedLeg], journey_ids: [60] },
  { ...encounter, legs: [firstLeg], journey_ids: [60] },
  { ...encounter, legs: [longJourney.legs[3]], journey_ids: [60] },
];
const hamm = station(6, "Hamm");
const dortmund = station(7, "Dortmund");
const muenchen = station(8, "München");
const stop = (station, arrival_time, departure_time) => ({ station, arrival_time, departure_time });
const at = (time) => `2026-10-10T${time}:00+02:00`;
const partialLeg = {
  ...leg(70, frankfurt, muenchen, at("08:00"), at("12:00"), "700", 0),
  stops: [
    stop(hamm, at("09:00"), at("09:05")),
    stop(dortmund, at("10:00"), at("10:05")),
    stop(ulm, at("11:00"), at("11:05")),
  ],
};
const clipped = (id, origin, destination, departure, arrival) =>
  leg(id, origin, destination, at(departure), at(arrival), "700", 0);
const partialOption = { id: 700, departure_time: at("08:00"), legs: [{ ...partialLeg, id: 701 }], includes_stretch: true };
const partialEncounters = [
  { ...encounter, legs: [clipped(800, hamm, dortmund, "09:05", "10:00")], journey_ids: [70], fan_options: [partialOption] },
  { ...encounter, legs: [clipped(801, dortmund, ulm, "10:05", "11:00")], journey_ids: [70], fan_options: [partialOption] },
  { ...encounter, legs: [clipped(802, ulm, muenchen, "11:06", "12:00")], journey_ids: [70], fan_options: [partialOption] },
  { ...encounter, legs: [{ ...clipped(803, hamm, muenchen, "09:05", "12:00"), train_type: "IC" }], journey_ids: [70], fan_options: [partialOption] },
  { ...encounter, legs: [clipped(804, ulm, hamm, "11:05", "09:00")], journey_ids: [70], fan_options: [partialOption] },
  { ...encounter, legs: [{ ...clipped(805, hamm, muenchen, "09:05", "12:00"),
    stops: [stop(dortmund, at("10:01"), at("10:05")), stop(ulm, at("11:00"), at("11:05"))] }], journey_ids: [70], fan_options: [partialOption] },
];
const connectingLeg = {
  ...leg(71, muenchen, stuttgart, at("12:10"), at("14:00"), "701", 1),
  stops: [stop(augsburg, at("13:00"), at("13:05"))],
};
const connectingOption = { id: 710, departure_time: at("08:00"), legs: [
  { ...partialLeg, id: 711 }, { ...connectingLeg, id: 712 },
], includes_stretch: true };
const connectingEncounter = {
  ...encounter, journey_ids: [71], fan_options: [connectingOption],
  legs: [
    { ...clipped(810, hamm, muenchen, "09:05", "12:00"), stops: partialLeg.stops.slice(1) },
    { ...connectingLeg, id: 811, destination: augsburg, arrival_time: at("13:00"), stops: [] },
  ],
};

/** Width in CSS pixels at which `element` is painted, `offset` pixels below its top (or above its bottom if negative). */
const paintedWidth = (locator, offset) => locator.evaluate((element, offset) => {
  element.scrollIntoView({ block: "center" });
  const { left, right, top, bottom } = element.getBoundingClientRect();
  const y = offset < 0 ? bottom + offset : top + offset;
  const step = 0.1;
  let hits = 0;
  for (let x = left - 1; x <= right + 1; x += step) {
    if (document.elementsFromPoint(x, y).includes(element)) hits++;
  }
  return hits * step;
}, offset);
const assertClose = (width, expected, message) =>
  assert.ok(Math.abs(width - expected) <= 0.6, `${message}: expected ${expected}px, got ${width.toFixed(1)}px`);
const assertWidth = async (locator, offset, expected, message) =>
  assertClose(await paintedWidth(locator, offset), expected, message);

const browser = await chromium.launch({
  executablePath: process.env.CHROMIUM_EXECUTABLE_PATH || undefined,
});
try {
  if (process.env.SMOKE_MOCKS === "1") {
    // A browser outside Germany shows that dates and times are German anyway.
    const page = await browser.newPage({ timezoneId: "America/New_York" });
    await page.clock.setFixedTime("2026-10-10T00:30:00+02:00");
    await page.setViewportSize({ width: 390, height: 844 });
    let mockTrips = [];
    const savedRequests = [];
    let saveGate = Promise.resolve();
    let saveFails = false;
    let deleteGate = Promise.resolve();
    let deleteFails = false;
    let deleteMissing = false;
    let mockEncounters = null;
    let nextTripId = 4;
    const deletedTripIds = [];
    const deleteRequests = [];
    await page.route("**/api/trips/", async (route) => {
      if (route.request().method() === "POST") {
        savedRequests.push(route.request().postDataJSON());
        await saveGate;
        if (saveFails) return route.fulfill({ status: 500 });
        const created = { ...trip(nextTripId++, [overnightJourney]), destination: "Stuttgart", travel_date: "2026-10-09" };
        mockTrips = [created, ...mockTrips];
        return route.fulfill({ status: 201, json: created });
      }
      return mockTrips ? route.fulfill({ json: mockTrips }) : route.fulfill({ status: 500 });
    });
    await page.route("**/api/trips/*/", async (route) => {
      if (route.request().method() !== "DELETE") return route.fallback();
      const tripId = Number(new URL(route.request().url()).pathname.split("/").at(-2));
      deleteRequests.push(tripId);
      await deleteGate;
      await new Promise((resolve) => setTimeout(resolve, 200));
      if (deleteFails) return route.fulfill({ status: 500 });
      if (deleteMissing) return route.fulfill({ status: 404 });
      deletedTripIds.push(tripId);
      mockTrips = mockTrips.filter(({ id }) => id !== tripId);
      return route.fulfill({ status: 204 });
    });
    await page.route("**/api/trips/*/encounters/", (route) => {
      if (mockEncounters) return route.fulfill({ json: { encounters: mockEncounters } });
      if (route.request().url().includes("/4/encounters/")) {
        return route.fulfill({ json: { encounters: [savedEncounter] } });
      }
      const singleOption = route.request().url().includes("/2/encounters/");
      const microsecondOptions = route.request().url().includes("/3/encounters/");
      return route.fulfill({ json: { encounters: [{ ...encounter, journey_ids: singleOption ? [12, 13] : microsecondOptions ? [14] : [10, 11] }] } });
    });
    let searchGate = Promise.resolve();
    await page.route("**/api/journeys/search/**", async (route) => {
      const url = new URL(route.request().url());
      const searchedOrigin = url.searchParams.get("origin");
      await searchGate;
      if (url.searchParams.get("destination") === "Atlantis") {
        return route.fulfill({
          status: 400,
          json: { code: "unknown_places", fields: { destination: "Atlantis" } },
        });
      }
      if (searchedOrigin === "Frankfurt") {
        return route.fulfill({ json: { journeys: [overnightJourney, upcomingJourney] } });
      }
      if (searchedOrigin === "Atlantis") {
        return route.fulfill({
          status: 400,
          json: { code: "unknown_places", fields: { origin: "Atlantis" } },
        });
      }
      if (searchedOrigin === "Leere Suche") {
        return route.fulfill({ json: { journeys: [] } });
      }
      return route.fulfill({
        status: 502,
        json: { code: "timetable_unavailable" },
      });
    });

    const originInput = page.getByLabel("Start");
    const destinationInput = page.getByLabel("Ziel");
    const dateInput = page.getByLabel("Datum");
    const timeInput = page.getByLabel("Uhrzeit");
    const modeInput = page.getByLabel("Zeitangabe");
    const submit = page.getByRole("button", { name: "Suchen", exact: true });
    const results = page.getByRole("heading", { name: "Gefundene Verbindungen" });
    const running = page.getByRole("status").getByText("Verbindungen werden gesucht…");
    const alert = page.getByRole("alert");
    const emptyList = page.getByText("Du hast noch keine Fahrten.");
    const holdSearch = () => {
      let release;
      searchGate = new Promise((resolve) => { release = resolve; });
      return release;
    };
    const searchParamsAfter = async (action) => {
      const [request] = await Promise.all([
        page.waitForRequest("**/api/journeys/search/**"),
        action(),
      ]);
      return Object.fromEntries(new URL(request.url()).searchParams);
    };

    await page.goto(BASE_URL);
    await emptyList.waitFor();
    await page.getByRole("link", { name: "Suche nach einer Verbindung" }).click();
    for (const input of [originInput, destinationInput]) {
      assert.equal(await input.getAttribute("type"), "text");
      assert.equal(await input.getAttribute("list"), null);
    }
    assert.equal(await dateInput.getAttribute("min"), "2026-10-10");
    assert.equal(await dateInput.inputValue(), "2026-10-10");
    assert.equal(await timeInput.inputValue(), "01:00");
    assert.equal(await modeInput.inputValue(), "arrival");

    await originInput.fill("Frankfurt");
    await destinationInput.fill("Stuttgart");
    let release = holdSearch();
    assert.deepEqual(await searchParamsAfter(() => submit.click()), {
      origin: "Frankfurt", destination: "Stuttgart", datetime: "2026-10-10T01:00:00", mode: "arrival",
    });
    await running.waitFor();
    release();
    await results.waitFor();
    const table = page.locator("table");
    const text = await table.innerText();
    for (const expected of [
      /Frankfurt → Stuttgart/, /23:50\s+Fr\., 09\.10\./, /01:50\s+Sa\., 10\.10\./, /2 Std\./,
      /1 Std\. 10 Min\./, /ICE 123, ICE 456/,
    ]) assert.match(text, expected);
    assert.equal(await table.getByText("schon abgefahren").count(), 1);
    await page.getByText("1 Verbindung ist schon abgefahren.").waitFor();
    assert.equal(await emptyList.isVisible(), false);
    assert.equal(await originInput.isVisible(), false);
    assert.equal(
      await page.evaluate(() => {
        const element = document.querySelector("table");
        return element.getBoundingClientRect().right <= window.innerWidth &&
          element.scrollWidth <= element.parentElement.clientWidth;
      }),
      true,
      "The results fit a phone screen",
    );
    await table.getByRole("button").first().click();
    assert.equal(await page.getByText("Mannheim", { exact: true }).count(), 2);

    // "Ab jetzt suchen" repeats the search shown, not the edited form.
    await page.getByRole("button", { name: "Suche ändern: Frankfurt → Stuttgart, Sa., 10.10., Ankunft bis 01:00 Uhr" }).click();
    await originInput.fill("");
    const fromNow = page.getByRole("button", { name: "Ab jetzt suchen" });
    assert.deepEqual(await searchParamsAfter(() => fromNow.click()), {
      origin: "Frankfurt", destination: "Stuttgart", datetime: "2026-10-10T00:30:00", mode: "departure",
    });
    await results.waitFor();
    await page.getByRole("button", { name: /Suche ändern: Frankfurt.*Abfahrt ab 00:30 Uhr/ }).click();

    await originInput.fill("Atlantis");
    await submit.click();
    await alert.getByText("Ort nicht erkannt (Start: Atlantis)").waitFor();
    assert.equal(await originInput.getAttribute("aria-invalid"), "true");
    assert.equal(await destinationInput.getAttribute("aria-invalid"), "false");
    assert.equal(await emptyList.isVisible(), true);

    await originInput.fill("Frankfurt");
    await destinationInput.fill("Atlantis");
    await submit.click();
    await alert.getByText("Ort nicht erkannt (Ziel: Atlantis)").waitFor();
    assert.equal(await originInput.getAttribute("aria-invalid"), "false");
    assert.equal(await destinationInput.getAttribute("aria-invalid"), "true");

    await destinationInput.fill("Stuttgart");
    await originInput.fill("Leere Suche");
    await submit.click();
    await page.getByRole("status").getByText("Keine Verbindungen gefunden.").waitFor();
    assert.equal(await emptyList.isVisible(), true);

    await originInput.fill("Offline");
    await submit.click();
    await alert.getByText("Fahrplandienst nicht erreichbar.").waitFor();

    // A tab left open past midnight must not search for yesterday.
    await page.clock.setFixedTime("2026-10-11T00:10:00+02:00");
    await submit.click();
    await alert.getByText("Das Datum liegt in der Vergangenheit.").waitFor();
    assert.equal(await dateInput.getAttribute("min"), "2026-10-11");

    // The search stays usable when the Trips cannot be loaded.
    mockTrips = null;
    await page.clock.setFixedTime("2026-10-10T23:30:00+02:00");
    await page.reload();
    await page.getByText("Fehler beim Laden der Fahrten").waitFor();
    assert.equal(await dateInput.getAttribute("min"), "2026-10-10");
    assert.equal(await dateInput.inputValue(), "2026-10-11");
    assert.equal(await timeInput.inputValue(), "00:00");
    await originInput.fill("Frankfurt");
    await destinationInput.fill("Stuttgart");
    await submit.click();
    await results.waitFor();

    // Selecting a Trip replaces a running search.
    mockTrips = trips;
    await page.reload();
    await originInput.fill("Frankfurt");
    await destinationInput.fill("Stuttgart");
    release = holdSearch();
    await searchParamsAfter(() => submit.click());
    await page.getByRole("button", { name: /Frankfurt → Stuttgart/ }).click();
    await page.getByText("1 mögliche Begegnung:").waitFor();
    assert.equal(await running.count(), 0);
    release();
    await page.waitForTimeout(300);
    assert.equal(await results.count(), 0);
    assert.equal(await page.getByText("1 mögliche Begegnung:").isVisible(), true);
    assert.equal(await originInput.isVisible(), false);
    await page.getByRole("button", { name: "← Deine Fahrten" }).click();
    assert.equal(await originInput.isVisible(), true);

    await page.setViewportSize({ width: 1280, height: 900 });
    await page.reload();
    await page.getByRole("button", { name: /Frankfurt → Stuttgart/ }).click();
    // On a wide screen the search button ends the row of entry fields.
    const fields = [originInput, destinationInput, dateInput, timeInput, modeInput];
    const boxes = await Promise.all([...fields, submit].map((element) => element.boundingBox()));
    const button = boxes.pop();
    for (const box of boxes) {
      assert.ok(Math.abs(box.y + box.height - (button.y + button.height)) <= 2, "Same level");
      assert.ok(box.x + box.width <= button.x, "Button on the right");
    }

    const heading = page.getByRole("heading", { level: 2, name: "Frankfurt → Stuttgart" });
    await heading.waitFor();
    await page.getByText("1 mögliche Begegnung:").waitFor();
    const timetables = page.getByRole("list", { name: "Fahrplan" });
    assert.equal(await timetables.count(), 3);
    assert.equal(await page.getByText(/^Reiseoption \d$/).count(), 3);
    const rows = (index) => timetables.nth(index).locator(":scope > li");
    assert.match(await rows(0).nth(0).innerText(), /08:00\s+Frankfurt\s+ICE 123/);
    assert.match(await rows(0).nth(1).innerText(), /09:00\s+Mannheim/);
    const encounterDetails = page.getByRole("list", { name: "Begegnungen" }).getByRole("listitem").first();
    const groupButton = encounterDetails.getByRole("button", { name: /Fans von Stuttgart/ });
    assert.equal(await groupButton.getAttribute("aria-expanded"), "false");
    await groupButton.focus();
    await page.keyboard.press("Enter");
    assert.match(await encounterDetails.innerText(), /Hinfahrt Frankfurt → Stuttgart/);
    assert.match(await encounterDetails.innerText(), /2 von 3/);
    const options = encounterDetails.getByRole("group", { name: "Abfahrten der Fans" }).getByRole("button");
    assert.equal(await options.count(), 3);
    assert.equal(await options.nth(0).getAttribute("aria-pressed"), "true");
    await options.nth(1).click();
    const optionLegs = encounterDetails.getByRole("list", { name: "Fahrt der Fans" }).getByRole("listitem");
    const marked = await optionLegs.allInnerTexts()
      .then((texts) => texts.map((text) => text.includes("Gemeinsame Strecke")));
    assert.deepEqual(marked, [false, false, false, true]);
    await options.nth(2).click();
    assert.equal(await encounterDetails.getByText("Gemeinsame Strecke", { exact: true }).count(), 0);

    mockEncounters = bothDirections;
    await page.reload();
    await page.getByRole("button", { name: /Frankfurt → Stuttgart/ }).click();
    await page.getByText("5 mögliche Begegnungen:").waitFor();
    const groups = page.getByRole("list", { name: "Begegnungen" }).locator(":scope > li");
    assert.equal(await groups.count(), 2);
    assert.match(await groups.nth(0).innerText(), /Hinfahrt.*ab Frankfurt bis Stuttgart.*3 von 15.*ab Mannheim bis Stuttgart.*5 von 15.*6 von 15.*7 von 15/s);
    assert.match(await groups.nth(1).innerText(), /Rückfahrt Stuttgart → Frankfurt/);
    const lane = (row, index) => rows(0).nth(row).locator("button").nth(index);
    const line = (row) => lane(row, 0).locator("path");
    const cap = (row) => lane(row, 0).locator("span");
    await assertWidth(line(0), 40, 6, "One Encounter has the base thickness");
    await assertWidth(line(1), 1, 6, "The line continues across the change of trains");
    await assertWidth(line(2), 1, 6, "The line swells from the base thickness");
    await assertWidth(line(2), -2, 18, "Four overlapping Encounters have the maximum thickness");
    await groups.nth(0).getByRole("button", { name: /Fans von Stuttgart/ }).click();
    assert.equal(await groups.nth(0).getByRole("group", { name: "Abfahrten der Fans" }).getByRole("button").count(), 15);
    const pressed = await groups.nth(0).getByRole("group", { name: "Abfahrten der Fans" }).getByRole("button")
      .evaluateAll((elements) => elements.map((element) => element.getAttribute("aria-pressed")));
    assert.equal(pressed.indexOf("true"), 4, "The first option with a Shared stretch is selected");
    const opacity = (locator) => locator.evaluate((element) => Number(getComputedStyle(element).opacity));
    assert.equal(await opacity(lane(2, 0)), 1);
    assert.ok(await opacity(lane(2, 1)) < 0.5, "The other line fades");
    await lane(2, 1).click();
    assert.equal(await groups.nth(1).getByRole("button", { name: /Fans von Stuttgart/ }).getAttribute("aria-expanded"), "true");

    await page.setViewportSize({ width: 390, height: 844 });
    assert.equal(
      await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth),
      true,
      "The Trip with an open Encounter fits a phone screen",
    );
    mockEncounters = sameStationsOnDifferentTrains;
    await page.reload();
    await page.getByRole("button", { name: /Frankfurt → Stuttgart/ }).click();
    await page.getByText("3 mögliche Begegnungen:").waitFor();
    assert.match(
      await groups.nth(0).innerText(),
      /ab Frankfurt bis Mannheim\s+in Reiseoption 1\s.*ab Frankfurt bis Mannheim\s+in Reiseoption 2\s.*ab Mannheim bis Stuttgart\s+in Reiseoption 1 und 2\s/s,
      "Rows say which timetable their line is on",
    );

    mockEncounters = twelveFanTrips;
    await page.reload();
    await page.getByRole("button", { name: /Frankfurt → Stuttgart/ }).click();
    await page.getByText("12 mögliche Begegnungen:").waitFor();
    const markers = await rows(0).nth(2).locator("button > span").evaluateAll((elements) =>
      elements.map((element) => {
        const { left, right, width } = element.getBoundingClientRect();
        return { left, right, width };
      }),
    );
    assert.equal(markers.length, 12);
    assert.ok(markers.every((marker, index) => marker.width > 0 && (!index || markers[index - 1].right <= marker.left + 0.1)), "Crowded line numbers do not overlap");
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth), true);
    const narrowLine = await paintedWidth(line(2), -2);
    assert.ok(narrowLine < 5, "The line narrows with its lane");
    assertClose((await cap(3).boundingBox()).width, narrowLine, "The end is as wide as a narrow line");

    await page.setViewportSize({ width: 1280, height: 900 });
    mockTrips = [trip(6, [longJourney])];
    mockEncounters = separateStretches;
    await page.reload();
    await page.getByRole("button", { name: /Frankfurt → München/ }).click();
    await page.getByText("3 mögliche Begegnungen:").waitFor();
    assert.equal(await groups.count(), 1);
    assert.doesNotMatch(await groups.nth(0).innerText(), /Reiseoption/, "A single Journey option needs no number");
    await assertWidth(line(1), 1, 12, "Two overlapping Encounters");
    await assertWidth(line(1), -2, 6, "The line thins out again");
    for (const row of [3, 7]) {
      assertClose((await cap(row).boundingBox()).width, 6, "The end is as wide as the line");
      assert.ok(await paintedWidth(cap(row), -0.3) < 4, "The end is round");
    }
    for (const row of [4, 5]) assert.equal(await lane(row, 0).count(), 0, "No line between separate stretches");
    assert.equal(await lane(0, 0).innerText(), "1");
    assert.equal(await lane(6, 0).innerText(), "1", "A separate stretch repeats the number");

    mockTrips = [trip(7, [journey(70, [partialLeg])])];
    mockEncounters = partialEncounters;
    await page.reload();
    await page.getByRole("button", { name: /Frankfurt → München/ }).click();
    await page.getByText("6 mögliche Begegnungen:").waitFor();
    assert.equal(await rows(0).count(), 5);
    for (const [index, expected] of [
      [0, /08:00\s+Frankfurt/], [1, /09:05\s+Hamm/], [2, /10:05\s+Dortmund/],
      [3, /11:00\s+Ulm/], [4, /12:00\s+München/],
    ]) assert.match(await rows(0).nth(index).innerText(), expected);
    assert.equal(await lane(0, 0).count(), 0);
    await assertWidth(line(1), -2, 6, "Partial stretch starts at Hamm");
    await assertWidth(line(2), -2, 6, "Next stretch starts where the previous ends");
    assert.equal(await lane(4, 0).count(), 0, "A mismatching stop time must not extend the line");
    await groups.nth(0).getByRole("button", { name: /Fans von Stuttgart/ }).click();
    assert.match(await groups.nth(0).getByRole("list", { name: "Fahrt der Fans" }).innerText(), /gemeinsam Hamm → Dortmund/i);
    assert.match(await groups.nth(0).getByRole("list", { name: "Fahrt der Fans" }).innerText(), /gemeinsam Dortmund → Ulm/i);
    assert.doesNotMatch(await groups.nth(0).getByRole("list", { name: "Fahrt der Fans" }).innerText(), /gemeinsam Ulm → München/i);

    mockTrips = [trip(8, [journey(71, [partialLeg, connectingLeg])])];
    mockEncounters = [connectingEncounter];
    await page.reload();
    await page.getByRole("button", { name: /Frankfurt → München/ }).click();
    await page.getByText("1 mögliche Begegnung:").waitFor();
    assert.equal(await rows(0).count(), 6);
    assert.match(await rows(0).nth(4).innerText(), /13:00\s+Augsburg/);
    await assertWidth(line(1), -2, 6, "Partial stretch starts on the first train");
    await assertWidth(line(2), -2, 6, "Partial stretch continues across the change");
    await assertWidth(line(3), -2, 6, "Partial stretch continues on the second train");
    assert.equal(await lane(5, 0).count(), 0);
    await groups.nth(0).getByRole("button", { name: /Fans von Stuttgart/ }).click();
    assert.match(await groups.nth(0).getByRole("list", { name: "Fahrt der Fans" }).innerText(), /gemeinsam Hamm → München/i);
    assert.match(await groups.nth(0).getByRole("list", { name: "Fahrt der Fans" }).innerText(), /gemeinsam München → Augsburg/i);

    mockTrips = [trip(9, [journey(70, [partialLeg])])];
    for (const [shared, fanLeg] of [
      [{ ...partialLeg, stops: [], stops_loaded: false }, { ...partialLeg, stops_loaded: true }],
      [{ ...partialLeg, stops_loaded: true }, { ...partialLeg, stops: [], stops_loaded: false }],
    ]) {
      mockEncounters = [{ ...encounter, legs: [shared], journey_ids: [70],
        fan_options: [{ ...partialOption, legs: [fanLeg] }] }];
      await page.reload();
      await page.getByRole("button", { name: /Frankfurt → München/ }).click();
      await page.getByText("1 mögliche Begegnung:").waitFor();
      await assertWidth(line(0), -2, 6, "A whole-Leg match tolerates mixed legacy stop data");
      await groups.nth(0).getByRole("button", { name: /Fans von Stuttgart/ }).click();
      assert.equal(await groups.nth(0).getByText("Gemeinsame Strecke", { exact: true }).count(), 1);
    }

    mockTrips = [trip(9, [journey(70, [{ ...partialLeg, stops_loaded: true }])])];
    mockEncounters = [{ ...encounter, journey_ids: [70],
      legs: [{ ...partialLeg, stops_loaded: true,
        stops: [stop(hamm, at("09:00"), at("09:05")), stop(ulm, at("11:00"), at("11:05"))] }],
      fan_options: [{ ...partialOption, legs: [{ ...partialLeg, stops_loaded: true }] }] }];
    await page.reload();
    await page.getByRole("button", { name: /Frankfurt → München/ }).click();
    await page.getByText("1 mögliche Begegnung:").waitFor();
    assert.equal(await timetables.locator("svg path").count(), 0, "Different loaded stop sequences do not match");
    await groups.nth(0).getByRole("button", { name: /Fans von Stuttgart/ }).click();
    assert.equal(await groups.nth(0).getByText("Gemeinsame Strecke", { exact: true }).count(), 0);

    mockTrips = trips;
    mockEncounters = [];
    await page.reload();
    await page.getByRole("button", { name: /Frankfurt → Stuttgart/ }).click();
    await page.getByText("Keine Begegnungen für diese Fahrt gefunden.").waitFor();
    assert.equal(await timetables.count(), 3);
    assert.equal(await timetables.locator("svg path").count(), 0);
    assert.equal(await page.getByRole("list", { name: "Begegnungen" }).count(), 0);
    mockEncounters = null;

    // Deletion is available only in the selected Trip's details.
    await page.reload();
    const list = page.locator('[aria-label="Deine Fahrt"]');
    await page.getByRole("heading", { name: "Deine Fahrt" }).waitFor();
    assert.equal(await list.getByRole("button", { name: /löschen/i }).count(), 0);
    await page.getByRole("button", { name: /Frankfurt → München/ }).first().click();
    await page.getByText("1 mögliche Begegnung:").waitFor();
    const deleteButton = page.getByRole("button", { name: "Fahrt löschen", exact: true }).first();
    await deleteButton.focus();
    await page.keyboard.press("Enter");
    const confirmation = page.getByRole("heading", { name: "Fahrt Frankfurt nach München löschen?" });
    await confirmation.waitFor();
    assert.equal(await confirmation.evaluate((element) => document.activeElement === element), true);
    assert.equal(await confirmation.evaluate((element) => {
      const rect = element.getBoundingClientRect();
      return rect.top >= 0 && rect.bottom <= window.innerHeight;
    }), true, "The confirmation is visible immediately");
    assert.equal(await page.getByRole("button", { name: /2026-10-/ }).count(), 3);
    assert.equal(await deletedTripIds.length, 0, "Opening confirmation does not delete");
    await page.getByRole("button", { name: "Abbrechen" }).click();
    assert.equal(await deleteButton.evaluate((element) => document.activeElement === element), true);
    assert.equal(await page.getByRole("heading", { name: "Fahrt Frankfurt nach München löschen?" }).count(), 0);
    assert.equal(await page.getByRole("button", { name: /2026-10-/ }).count(), 3);
    assert.equal(await page.getByRole("button", { name: /Frankfurt → München/ }).first().getAttribute("aria-pressed"), "true");

    deleteFails = true;
    await deleteButton.click();
    await page.getByRole("button", { name: "Fahrt löschen", exact: true }).last().click();
    await page.getByRole("alert").getByText("Die Fahrt konnte nicht gelöscht werden.").waitFor();
    assert.equal(await confirmation.evaluate((element) => element.parentElement.contains(document.activeElement)), true);
    assert.equal(await page.getByRole("button", { name: /2026-10-/ }).count(), 3);
    assert.equal(await page.getByRole("button", { name: /Frankfurt → München/ }).first().getAttribute("aria-pressed"), "true");
    assert.equal(await page.getByText("1 mögliche Begegnung:").isVisible(), true);

    deleteFails = false;
    await page.getByRole("button", { name: "Fahrt löschen", exact: true }).last().click();
    await page.waitForFunction(() => document.querySelectorAll("button[aria-pressed]").length === 2);
    assert.equal(await list.evaluate((element) => document.activeElement === element), true);
    assert.deepEqual(deletedTripIds, [2]);

    await page.getByRole("button", { name: /Frankfurt → Stuttgart/ }).first().click();
    await deleteButton.click();
    await page.getByRole("button", { name: "Fahrt löschen", exact: true }).last().click();
    await page.getByText("Wähle eine Fahrt aus, um mögliche Begegnungen zu sehen.").waitFor();
    assert.deepEqual(deletedTripIds, [2, 1]);
    assert.equal(await page.getByRole("button", { name: /2026-10-/ }).count(), 1);
    assert.equal(await page.getByText("Wähle eine Fahrt aus, um mögliche Begegnungen zu sehen.").isVisible(), true);
    assert.equal(await page.getByText("1 mögliche Begegnung:").count(), 0);

    // A Journey passing the stretch a microsecond later is a different train.
    await page.getByRole("button", { name: /Frankfurt → München/ }).last().click();
    await page.getByText("1 mögliche Begegnung:").waitFor();
    assert.equal(await timetables.count(), 2);
    assert.equal(await timetables.nth(0).locator("button svg path").count(), 1);
    assert.equal(await timetables.nth(1).locator("button svg path").count(), 0);

    // Older Trips with no Journey option still display, and so does a failed load.
    mockTrips = [trip(5, []), ...trips];
    await page.reload();
    await page.getByRole("button", { name: /0 Reiseoptionen/ }).click();
    await page.getByText("Zu dieser Fahrt ist keine Verbindung gespeichert.").waitFor();
    mockTrips = trips;
    await page.reload();

    // Saving a chosen Journey as a Trip.
    await originInput.fill("Frankfurt");
    await destinationInput.fill("Stuttgart");
    await submit.click();
    await results.waitFor();
    const save = page.getByRole("button", { name: /Als Fahrt speichern|Wird gespeichert/ });
    const journeyRows = page.locator("table th button");
    assert.equal(await save.count(), 0, "Nothing to save without a chosen Journey");
    await journeyRows.nth(1).click();
    await journeyRows.nth(0).click();
    assert.equal(await save.count(), 1);
    assert.equal(await journeyRows.nth(1).getAttribute("aria-expanded"), "false");
    assert.equal(savedRequests.length, 0, "Choosing does not save");

    // A failed save keeps the choice, and clicking again while saving does nothing.
    saveFails = true;
    let releaseSave;
    saveGate = new Promise((resolve) => { releaseSave = resolve; });
    await save.dblclick();
    await save.click({ force: true });
    assert.equal(await save.isDisabled(), true);
    // The choice stays while saving, so a failure is reported where it happened.
    assert.equal(await journeyRows.nth(1).isDisabled(), true);
    releaseSave();
    await alert.getByText("Die Fahrt konnte nicht gespeichert werden.").waitFor();
    assert.equal(savedRequests.length, 1);
    assert.equal(await journeyRows.nth(0).getAttribute("aria-expanded"), "true");
    await journeyRows.nth(1).click();
    assert.equal(await alert.count(), 0, "The message belongs to the failed Journey");
    await journeyRows.nth(0).click();

    saveFails = false;
    savedRequests.length = 0;
    await save.click();
    await page.getByRole("button", { name: /Fans von Stuttgart/ }).waitFor();
    assert.deepEqual(savedRequests, [{ journey_id: 90 }]);
    assert.equal(await timetables.count(), 1);
    assert.equal(await page.getByText(/^Reiseoption \d$/).count(), 0);
    assert.equal(await page.getByRole("list", { name: "Begegnungen" }).locator(":scope > li").count(), 1);
    assert.equal(await results.count(), 0);
    const tripButtons = page.getByRole("button", { name: /2026-10-/ });
    assert.equal(await tripButtons.count(), 4);
    assert.equal(await tripButtons.first().getAttribute("aria-pressed"), "true");

    // A failure is reported even after the fan moved on.
    await submit.click();
    await results.waitFor();
    await journeyRows.nth(0).click();
    saveFails = true;
    saveGate = new Promise((resolve) => { releaseSave = resolve; });
    await save.click();
    await page.getByRole("button", { name: /Frankfurt → München/ }).first().click();
    releaseSave();
    await alert.getByText("Die Fahrt konnte nicht gespeichert werden.").waitFor();
    await page.getByRole("button", { name: /Frankfurt → München/ }).last().click();
    assert.equal(await alert.count(), 0);
    saveFails = false;

    // A save that finishes after the fan moved on does not take over the page.
    await submit.click();
    await results.waitFor();
    await journeyRows.nth(0).click();
    saveGate = new Promise((resolve) => { releaseSave = resolve; });
    await save.click();
    await page.getByRole("button", { name: /Frankfurt → München/ }).first().click();
    releaseSave();
    await page.waitForFunction(() => document.querySelectorAll("button[aria-pressed]").length === 5);
    assert.equal(
      await page.getByRole("button", { name: /Frankfurt → München/ }).first().getAttribute("aria-pressed"),
      "true",
    );

    // Selection, search and back navigation close the confirmation.
    mockTrips = [...trips];
    await page.setViewportSize({ width: 1280, height: 900 });
    await page.reload();
    await page.getByRole("button", { name: /Frankfurt → Stuttgart/ }).first().click();
    await deleteButton.click();
    await page.getByRole("button", { name: /Frankfurt → München/ }).first().click();
    assert.equal(await page.getByRole("heading", { name: /löschen\?/ }).count(), 0);
    await deleteButton.click();
    await originInput.fill("Frankfurt");
    await destinationInput.fill("Stuttgart");
    release = holdSearch();
    await submit.click();
    await running.waitFor();
    assert.equal(await page.getByRole("button", { name: "Fahrt löschen" }).count(), 0);
    release();
    await results.waitFor();
    assert.equal(await page.getByRole("button", { name: "Fahrt löschen" }).count(), 0);

    // Selecting another Trip during deletion preserves its selection and Encounters.
    await page.getByRole("button", { name: /Frankfurt → Stuttgart/ }).first().click();
    await page.getByText("1 mögliche Begegnung:").waitFor();
    let releaseDelete;
    deleteGate = new Promise((resolve) => { releaseDelete = resolve; });
    await deleteButton.click();
    const requestsBeforeDelete = deleteRequests.length;
    await page.getByRole("button", { name: "Fahrt löschen", exact: true }).last().dblclick();
    await page.getByRole("button", { name: /Frankfurt → München/ }).first().click();
    releaseDelete();
    await page.waitForFunction(() => document.querySelectorAll("button[aria-pressed]").length === 2);
    assert.equal(deleteRequests.length, requestsBeforeDelete + 1);
    assert.equal(await page.getByRole("button", { name: /Frankfurt → München/ }).first().getAttribute("aria-pressed"), "true");
    assert.equal(await page.getByText("1 mögliche Begegnung:").isVisible(), true);

    // Failure after navigating away remains visible without stealing focus.
    deleteFails = true;
    deleteGate = new Promise((resolve) => { releaseDelete = resolve; });
    await deleteButton.click();
    await page.getByRole("button", { name: "Fahrt löschen", exact: true }).last().click();
    await submit.click();
    await results.waitFor();
    await originInput.focus();
    releaseDelete();
    await alert.getByText("Die Fahrt konnte nicht gelöscht werden.").waitFor();
    assert.equal(await originInput.evaluate((element) => document.activeElement === element), true);
    assert.equal(await page.getByRole("button", { name: /2026-10-/ }).count(), 2);
    deleteFails = false;
    deleteGate = Promise.resolve();

    // On a phone, the list and details are separate; 404 is a successful delete.
    mockTrips = [...trips];
    await page.setViewportSize({ width: 390, height: 844 });
    await page.reload();
    assert.equal(await page.getByRole("button", { name: "Fahrt löschen" }).count(), 0);
    await page.getByRole("button", { name: /Frankfurt → Stuttgart/ }).first().click();
    await page.getByText("1 mögliche Begegnung:").waitFor();
    await deleteButton.click();
    await page.getByRole("button", { name: "Abbrechen" }).click();
    assert.equal(await deleteButton.evaluate((element) => document.activeElement === element), true);
    await deleteButton.click();
    await page.getByRole("button", { name: "← Deine Fahrten" }).click();
    assert.equal(await page.getByRole("heading", { name: /löschen\?/ }).count(), 0);
    await page.getByRole("button", { name: /Frankfurt → Stuttgart/ }).first().click();
    deleteMissing = true;
    await deleteButton.click();
    await page.getByRole("button", { name: "Fahrt löschen", exact: true }).last().click();
    await page.getByRole("button", { name: /Frankfurt → München/ }).first().waitFor();
    assert.equal(await page.getByRole("button", { name: /Frankfurt → Stuttgart/ }).count(), 0);
    assert.equal(await alert.getByText("Die Fahrt konnte nicht gelöscht werden.").count(), 0);
    assert.equal(await list.evaluate((element) => document.activeElement === element), true);
    await page.setViewportSize({ width: 1280, height: 900 });
    assert.equal(await page.getByText("1 mögliche Begegnung:").count(), 0);

    // On a phone, a late failure after returning to the list stays visible.
    mockTrips = [...trips];
    deleteMissing = false;
    await page.setViewportSize({ width: 390, height: 844 });
    await page.reload();
    await page.getByRole("button", { name: /Frankfurt → Stuttgart/ }).first().click();
    deleteFails = true;
    deleteGate = new Promise((resolve) => { releaseDelete = resolve; });
    await deleteButton.click();
    await page.getByRole("button", { name: "Fahrt löschen", exact: true }).last().click();
    await page.getByRole("button", { name: "← Deine Fahrten" }).click();
    releaseDelete();
    await alert.getByText("Die Fahrt konnte nicht gelöscht werden.").waitFor();
    assert.equal(await page.getByRole("button", { name: /Frankfurt → Stuttgart/ }).isVisible(), true);
    deleteFails = false;
    deleteGate = Promise.resolve();

    // A successful phone deletion returns focus to the list, even after a double click.
    await page.getByRole("button", { name: /Frankfurt → Stuttgart/ }).first().click();
    await deleteButton.click();
    await page.getByRole("button", { name: "Fahrt löschen", exact: true }).last().dblclick();
    await page.getByRole("button", { name: /Frankfurt → München/ }).first().waitFor();
    assert.equal(await page.getByRole("button", { name: /Frankfurt → Stuttgart/ }).count(), 0);
    assert.equal(await list.evaluate((element) => document.activeElement === element), true);
  } else {
    const page = await browser.newPage({ timezoneId: "Europe/Berlin" });
    await page.goto(BASE_URL);
    await page.getByRole("button", { name: /Frankfurt → München/ }).first().click();
    await page.getByText("2 mögliche Begegnungen:").waitFor();
    const encounterDetails = page.getByRole("list", { name: "Begegnungen" }).locator(":scope > li").first();
    const groupButton = encounterDetails.getByRole("button", { name: /Fans von/ });
    assert.equal(await groupButton.getAttribute("aria-expanded"), "false");
    await groupButton.click();
    assert.match(await encounterDetails.innerText(), /1 von 1/);
    assert.ok(await encounterDetails.getByText("Gemeinsame Strecke", { exact: true }).count() >= 1);
  }
  console.log("Smoke test passed!");
} finally {
  await browser.close();
}
