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
  other_trip: { id: 20, trip_type: "AWAY", team_name: "Stuttgart", origin: "Frankfurt", destination: "Stuttgart" },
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
    assert.match(await rows(0).nth(0).innerText(), /08:00\s+Frankfurt\s+ICE 123\s+09:00\s+Mannheim/);
    // The Encounter sits on the Leg where it starts, in every option that has it.
    assert.equal(await rows(0).nth(0).locator("details").count(), 0);
    assert.equal(await rows(0).nth(1).getByText("Fans von Stuttgart bis Stuttgart").count(), 1);
    assert.equal(await rows(1).nth(1).getByText("Fans von Stuttgart").count(), 1);
    assert.equal(await timetables.nth(2).locator("details").count(), 0);

    const encounterDetails = rows(0).nth(1).locator("details").first();
    assert.equal(await encounterDetails.getAttribute("open"), null);
    await encounterDetails.locator(":scope > summary").click();
    assert.match(await encounterDetails.innerText(), /Frankfurt → Stuttgart/);
    assert.match(await encounterDetails.innerText(), /2 von 3 Fan-Reiseoptionen enthalten diese Strecke\./);
    const options = encounterDetails.locator("details");
    const summaries = await options.locator(":scope > summary").allInnerTexts();
    assert.equal(summaries.length, 3);
    assert.match(summaries[0], /07:00 – 10:00\s+mit gemeinsamer Strecke/);
    assert.match(summaries[1], /08:00 – 10:00\s+mit gemeinsamer Strecke/);
    assert.match(summaries[2], /11:00 – 12:00\s+ohne gemeinsame Strecke/);
    assert.deepEqual(
      await options.evaluateAll((elements) => elements.map((element) => element.open)),
      [true, false, false],
      "The first option that includes the stretch is open",
    );
    await options.nth(1).locator("summary").click();
    const optionLegs = options.nth(1).locator("li");
    const marked = await optionLegs.allInnerTexts()
      .then((texts) => texts.map((text) => text.includes("Gemeinsame Strecke")));
    assert.deepEqual(marked, [false, false, false, true]);
    await options.nth(2).locator("summary").click();
    assert.equal(await options.nth(2).getByText("Gemeinsame Strecke", { exact: true }).count(), 0);

    await page.setViewportSize({ width: 390, height: 844 });
    assert.equal(
      await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth),
      true,
      "The Trip with an open Encounter fits a phone screen",
    );
    await page.setViewportSize({ width: 1280, height: 900 });

    // Deleting a Trip is confirmed in its details, and does not change another selection.
    await page.reload();
    await page.getByRole("button", { name: /Frankfurt → Stuttgart/ }).first().click();
    await page.getByText("1 mögliche Begegnung:").waitFor();
    const deleteButton = (origin, destination) =>
      page.getByRole("button", { name: `Fahrt ${origin} nach ${destination} löschen` }).first();
    assert.equal(await page.getByRole("button", { name: /löschen$/i }).count(), 3);
    const deleteSecondTrip = deleteButton("Frankfurt", "München");
    await deleteSecondTrip.focus();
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
    assert.equal(await deleteSecondTrip.evaluate((element) => document.activeElement === element), true);
    assert.equal(await page.getByRole("heading", { name: "Fahrt Frankfurt nach München löschen?" }).count(), 0);
    assert.equal(await page.getByRole("button", { name: /2026-10-/ }).count(), 3);
    assert.equal(await page.getByRole("button", { name: /Frankfurt → Stuttgart/ }).first().getAttribute("aria-pressed"), "true");

    deleteFails = true;
    await deleteSecondTrip.click();
    await page.getByRole("button", { name: "Fahrt löschen" }).click();
    await page.getByRole("alert").getByText("Die Fahrt konnte nicht gelöscht werden.").waitFor();
    assert.equal(await confirmation.evaluate((element) => element.parentElement.contains(document.activeElement)), true);
    assert.equal(await page.getByRole("button", { name: /2026-10-/ }).count(), 3);
    assert.equal(await page.getByRole("button", { name: /Frankfurt → Stuttgart/ }).first().getAttribute("aria-pressed"), "true");
    assert.equal(await page.getByText("1 mögliche Begegnung:").isVisible(), true);

    deleteFails = false;
    await page.getByRole("button", { name: "Fahrt löschen" }).click();
    await page.waitForFunction(() => document.querySelectorAll("button[aria-pressed]").length === 2);
    assert.equal(await page.getByRole("heading", { name: "Deine Fahrt" }).evaluate((element) => document.activeElement === element), true);
    assert.deepEqual(deletedTripIds, [2]);
    assert.equal(await page.getByRole("button", { name: /Frankfurt → Stuttgart/ }).first().getAttribute("aria-pressed"), "true");
    assert.equal(await page.getByText("1 mögliche Begegnung:").isVisible(), true);

    await deleteButton("Frankfurt", "Stuttgart").click();
    await page.getByRole("button", { name: "Fahrt löschen" }).click();
    await page.getByText("Wähle eine Fahrt aus, um mögliche Begegnungen zu sehen.").waitFor();
    assert.deepEqual(deletedTripIds, [2, 1]);
    assert.equal(await page.getByRole("button", { name: /2026-10-/ }).count(), 1);
    assert.equal(await page.getByText("Wähle eine Fahrt aus, um mögliche Begegnungen zu sehen.").isVisible(), true);
    assert.equal(await page.getByText("1 mögliche Begegnung:").count(), 0);

    // A Journey passing the stretch a microsecond later is a different train.
    await page.getByRole("button", { name: /Frankfurt → München/ }).last().click();
    await page.getByText("1 mögliche Begegnung:").waitFor();
    assert.equal(await timetables.count(), 2);
    assert.equal(await timetables.nth(0).locator(":scope > li > div > details").count(), 1);
    assert.equal(await timetables.nth(1).locator("details").count(), 0);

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
    await page.getByText("Fans von Stuttgart bis Stuttgart").waitFor();
    assert.deepEqual(savedRequests, [{ journey_id: 90 }]);
    assert.equal(await timetables.count(), 1);
    assert.equal(await page.getByText(/^Reiseoption \d$/).count(), 0);
    assert.equal(await rows(0).nth(1).locator("details").count(), 4);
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

    // Cancelling leaves search results and the phone list as they were.
    mockTrips = [...trips];
    await page.setViewportSize({ width: 1280, height: 900 });
    await page.reload();
    await originInput.fill("Frankfurt");
    await destinationInput.fill("Stuttgart");
    await submit.click();
    await results.waitFor();
    await deleteButton("Frankfurt", "Stuttgart").click();
    await page.getByRole("button", { name: "Abbrechen" }).click();
    await results.waitFor();

    await page.setViewportSize({ width: 390, height: 844 });
    await page.getByRole("button", { name: "← Deine Fahrten" }).click();
    await deleteButton("Frankfurt", "Stuttgart").click();
    await page.getByRole("button", { name: "Abbrechen" }).click();
    assert.equal(await deleteButton("Frankfurt", "Stuttgart").isVisible(), true);
    assert.equal(await results.isVisible(), false);

    // Selecting another Trip during deletion must not clear its Encounters.
    await page.setViewportSize({ width: 1280, height: 900 });
    await page.reload();
    await page.getByRole("button", { name: /Frankfurt → Stuttgart/ }).first().click();
    await page.getByText("1 mögliche Begegnung:").waitFor();
    let releaseDelete;
    deleteGate = new Promise((resolve) => { releaseDelete = resolve; });
    await deleteButton("Frankfurt", "Stuttgart").click();
    const requestsBeforeDelete = deleteRequests.length;
    await page.getByRole("button", { name: "Fahrt löschen" }).dblclick();
    assert.equal(await page.getByRole("button", { name: "Wird gelöscht…" }).isDisabled(), true);
    await page.getByRole("button", { name: /Frankfurt → München/ }).first().click();
    assert.equal(await page.getByRole("heading", { name: "Fahrt Frankfurt nach Stuttgart löschen?" }).count(), 0);
    releaseDelete();
    await page.waitForFunction(() => document.querySelectorAll("button[aria-pressed]").length === 2);
    assert.equal(deleteRequests.length, requestsBeforeDelete + 1);
    assert.equal(await page.getByRole("button", { name: /Frankfurt → München/ }).first().evaluate((element) => document.activeElement === element), true);
    assert.equal(await page.getByRole("button", { name: /Frankfurt → München/ }).first().getAttribute("aria-pressed"), "true");
    assert.equal(await page.getByText("1 mögliche Begegnung:").isVisible(), true);

    // A failed delete remains visible after starting a search.
    deleteFails = true;
    deleteGate = new Promise((resolve) => { releaseDelete = resolve; });
    await deleteButton("Frankfurt", "München").click();
    await page.getByRole("button", { name: "Fahrt löschen" }).click();
    await originInput.fill("Frankfurt");
    await destinationInput.fill("Stuttgart");
    await submit.click();
    await results.waitFor();
    assert.equal(await page.getByRole("heading", { name: "Fahrt Frankfurt nach München löschen?" }).count(), 0);
    await originInput.focus();
    releaseDelete();
    await alert.getByText("Die Fahrt konnte nicht gelöscht werden.").waitFor();
    assert.equal(await originInput.evaluate((element) => document.activeElement === element), true);
    assert.equal(await page.getByRole("button", { name: /2026-10-/ }).count(), 2);
    deleteFails = false;
    deleteGate = Promise.resolve();

    // A failure is also visible after returning to the list on a phone.
    await page.setViewportSize({ width: 390, height: 844 });
    await page.getByRole("button", { name: "← Deine Fahrten" }).click();
    deleteFails = true;
    deleteGate = new Promise((resolve) => { releaseDelete = resolve; });
    await deleteButton("Frankfurt", "München").click();
    await page.getByRole("button", { name: "Fahrt löschen" }).click();
    await page.getByRole("button", { name: "← Deine Fahrten" }).click();
    releaseDelete();
    await alert.getByText("Die Fahrt konnte nicht gelöscht werden.").waitFor();
    assert.equal(await deleteButton("Frankfurt", "München").isVisible(), true);
    deleteFails = false;
    deleteGate = Promise.resolve();

    // On a phone, a confirmed deletion returns to the list.
    mockTrips = [...trips];
    await page.setViewportSize({ width: 390, height: 844 });
    await page.reload();
    await deleteButton("Frankfurt", "Stuttgart").click();
    await page.getByRole("button", { name: "Fahrt löschen" }).click();
    await deleteButton("Frankfurt", "München").waitFor();
    assert.equal(await deleteButton("Frankfurt", "Stuttgart").count(), 0);

    // A search finishing while the confirmation is open must not hide a failure.
    mockTrips = [...trips];
    await page.reload();
    await originInput.fill("Leere Suche");
    await destinationInput.fill("Stuttgart");
    release = holdSearch();
    await submit.click();
    await running.waitFor();
    await deleteButton("Frankfurt", "Stuttgart").click();
    deleteFails = true;
    deleteGate = new Promise((resolve) => { releaseDelete = resolve; });
    await page.getByRole("button", { name: "Fahrt löschen" }).click();
    release();
    await page.getByText("Keine Verbindungen gefunden.").waitFor();
    releaseDelete();
    await alert.getByText("Die Fahrt konnte nicht gelöscht werden.").waitFor();
    assert.equal(await page.getByRole("heading", { name: "Fahrt Frankfurt nach Stuttgart löschen?" }).isVisible(), true);
    await page.getByRole("button", { name: "Abbrechen" }).click();
    assert.equal(await deleteButton("Frankfurt", "Stuttgart").evaluate((element) => document.activeElement === element), true);
    deleteFails = false;
    deleteGate = Promise.resolve();

    // An error arriving after a failure must not hide the confirmation either.
    await originInput.fill("Offline");
    release = holdSearch();
    await submit.click();
    await running.waitFor();
    await deleteButton("Frankfurt", "Stuttgart").click();
    deleteFails = true;
    await page.getByRole("button", { name: "Fahrt löschen" }).click();
    await alert.getByText("Die Fahrt konnte nicht gelöscht werden.").waitFor();
    release();
    await alert.getByText("Fahrplandienst nicht erreichbar.").waitFor();
    assert.equal(await page.getByRole("heading", { name: "Fahrt Frankfurt nach Stuttgart löschen?" }).isVisible(), true);
    await page.getByRole("button", { name: "Abbrechen" }).click();
    deleteFails = false;

    // New Journeys arriving behind confirmation are shown on cancellation.
    await originInput.fill("Frankfurt");
    release = holdSearch();
    await submit.click();
    await running.waitFor();
    await deleteButton("Frankfurt", "Stuttgart").click();
    release();
    await page.locator("h2").filter({ hasText: "Gefundene Verbindungen" }).waitFor({ state: "attached" });
    await page.getByRole("button", { name: "Abbrechen" }).click();
    await results.waitFor();
    assert.equal(await deleteButton("Frankfurt", "Stuttgart").evaluate((element) => document.activeElement === element), true);

    // A missing Trip is removed just like a successful deletion.
    await page.getByRole("button", { name: "← Deine Fahrten" }).click();
    await page.getByRole("button", { name: /Frankfurt → Stuttgart/ }).first().click();
    await page.getByText("1 mögliche Begegnung:").waitFor();
    await page.getByRole("button", { name: "← Deine Fahrten" }).click();
    deleteMissing = true;
    await deleteButton("Frankfurt", "Stuttgart").click();
    await page.getByRole("button", { name: "Fahrt löschen" }).click();
    await deleteButton("Frankfurt", "München").waitFor();
    assert.equal(await deleteButton("Frankfurt", "Stuttgart").count(), 0);
    assert.equal(await alert.getByText("Die Fahrt konnte nicht gelöscht werden.").count(), 0);
    assert.equal(await page.getByRole("heading", { name: "Deine Fahrt" }).evaluate((element) => document.activeElement === element), true);
    await page.setViewportSize({ width: 1280, height: 900 });
    assert.equal(await page.getByText("1 mögliche Begegnung:").count(), 0);

    // A search started earlier must not undo the return to the list after deletion.
    mockTrips = [...trips];
    deleteMissing = false;
    await page.setViewportSize({ width: 390, height: 844 });
    await page.reload();
    await originInput.fill("Frankfurt");
    await destinationInput.fill("Stuttgart");
    release = holdSearch();
    await submit.click();
    await running.waitFor();
    await deleteButton("Frankfurt", "Stuttgart").click();
    await page.getByRole("button", { name: "Fahrt löschen" }).click();
    await deleteButton("Frankfurt", "München").waitFor();
    release();
    await page.locator("h2").filter({ hasText: "Gefundene Verbindungen" }).waitFor({ state: "attached" });
    assert.equal(await deleteButton("Frankfurt", "München").isVisible(), true);
    assert.equal(await results.isVisible(), false);
    assert.equal(await page.getByRole("heading", { name: "Deine Fahrt" }).evaluate((element) => document.activeElement === element), true);
  } else {
    const page = await browser.newPage({ timezoneId: "Europe/Berlin" });
    await page.goto(BASE_URL);
    await page.getByRole("button", { name: /Frankfurt → München/ }).first().click();
    await page.getByText("2 mögliche Begegnungen:").waitFor();
    await page.getByText("Fans von Stuttgart bis München Hbf").waitFor();
    await page.getByText("Fans von Dortmund bis München Hbf").waitFor();
    const encounterDetails = page.getByRole("list", { name: "Fahrplan" }).locator("li > div > details").first();
    assert.equal(await encounterDetails.getAttribute("open"), null);
    await encounterDetails.locator(":scope > summary").click();
    assert.equal(await encounterDetails.getByText("1 von 1 Fan-Reiseoptionen", { exact: false }).count(), 1);
    assert.equal(await encounterDetails.getByText("Gemeinsame Strecke", { exact: true }).count(), 1);
  }
  console.log("Smoke test passed!");
} finally {
  await browser.close();
}
