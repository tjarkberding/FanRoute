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

const browser = await chromium.launch({
  executablePath: process.env.CHROMIUM_EXECUTABLE_PATH || undefined,
});
try {
  const page = await browser.newPage({ timezoneId: "Europe/Berlin" });
  if (process.env.SMOKE_MOCKS === "1") {
    await page.route("**/api/trips/", (route) => route.fulfill({ json: trips }));
    await page.route("**/api/trips/*/encounters/", (route) => {
      const singleOption = route.request().url().includes("/2/encounters/");
      const microsecondOptions = route.request().url().includes("/3/encounters/");
      return route.fulfill({ json: { encounters: [{ ...encounter, journey_ids: singleOption ? [12, 13] : microsecondOptions ? [14] : [10, 11] }] } });
    });

    await page.goto(BASE_URL);
    await page.getByRole("button", { name: /Frankfurt → Stuttgart/ }).click();
    await page.getByRole("heading", { name: "Mögliche Begegnungen" }).waitFor();
    const card = page.locator("div.rounded-lg").filter({ has: page.getByRole("heading", { name: "Fans von Stuttgart" }) }).last();
    assert.match(await card.innerText(), /2 von 3 Fan-Reiseoptionen.*07:00, 08:00 Uhr/);
    assert.match(await card.innerText(), /Deine passenden Reiseoptionen: Abfahrt 07:00, 08:00 Uhr/);
    const details = card.locator("details");
    assert.equal(await details.getAttribute("open"), null);
    assert.equal(await details.locator("summary").innerText(), "Verbindungen der Fans anzeigen");
    await details.locator("summary").click();
    assert.match(await details.innerText(), /Abfahrt 08:00 Uhr · Enthält die gemeinsame Strecke/);
    assert.match(await details.innerText(), /Abfahrt 11:00 Uhr · Ohne gemeinsame Strecke/);
    assert.equal(await details.getByText("Gemeinsame Strecke", { exact: true }).count(), 2);
    assert.match(await details.locator("p").allInnerTexts().then((items) => items.join("|")), /07:00.*08:00.*11:00/);
    const optionLegs = details.locator(".space-y-2").nth(1).locator(":scope > div");
    assert.equal(await optionLegs.nth(1).getByText("Gemeinsame Strecke", { exact: true }).count(), 0);
    assert.equal(await optionLegs.nth(2).getByText("Gemeinsame Strecke", { exact: true }).count(), 0);
    assert.equal(await optionLegs.nth(3).getByText("Gemeinsame Strecke", { exact: true }).count(), 1);

    await page.getByRole("button", { name: /Frankfurt → München/ }).first().click();
    await page.getByRole("heading", { name: "Fans von Stuttgart" }).waitFor();
    assert.equal(await page.getByText("Deine passenden Reiseoptionen", { exact: false }).count(), 0);
    await page.getByRole("button", { name: /Frankfurt → München/ }).last().click();
    await page.getByText("Deine passenden Reiseoptionen", { exact: false }).waitFor();
  } else {
    await page.goto(BASE_URL);
    await page.getByRole("button", { name: /Frankfurt → München/ }).first().click();
    await page.getByRole("heading", { name: "Mögliche Begegnungen" }).waitFor();
    await page.getByRole("heading", { name: "Fans von Stuttgart" }).waitFor();
    await page.getByRole("heading", { name: "Fans von Dortmund" }).waitFor();
    assert.equal(await page.getByText("1 von 1 Fan-Reiseoptionen", { exact: false }).count(), 2);
    assert.equal(await page.getByText("Deine passenden Reiseoptionen", { exact: false }).count(), 0);
    const details = page.locator("details").first();
    assert.equal(await details.getAttribute("open"), null);
    await details.getByText("Verbindungen der Fans anzeigen").click();
    assert.equal(await details.getByText("Gemeinsame Strecke", { exact: true }).count(), 1);
  }
  console.log("Smoke test passed!");
} finally {
  await browser.close();
}
