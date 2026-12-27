// PROTOTYPE, throwaway. Sample data and fake rules only; nothing here talks to the API.
import type { Encounter, FanOption, Journey, Leg, Station, Trip } from "../types";

export type Mode = "arrival" | "departure";
export interface Form { origin: string; destination: string; date: string; time: string; mode: Mode }

export type SearchState =
  | { kind: "idle" }
  | { kind: "loading" }
  | { kind: "unknown"; field: "origin" | "destination"; text: string }
  | { kind: "none" }
  | { kind: "unavailable" }
  | { kind: "results"; journeys: Journey[]; query: Form };

const MIN = 60_000;
const pad = (n: number) => String(n).padStart(2, "0");
export const isoDate = (d: Date) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;

// The clock is pinned to 14:20 today so that every state looks the same at any time of day.
export const NOW = new Date();
NOW.setHours(14, 20, 0, 0);
export const TODAY = isoDate(NOW);
export const NOW_TIME = "14:20";
export const dayFromNow = (days: number) =>
  isoDate(new Date(NOW.getFullYear(), NOW.getMonth(), NOW.getDate() + days));

export const DEFAULT_FORM: Form = {
  origin: "", destination: "", date: TODAY, time: "15:00", mode: "arrival",
};
export const FILLED_FORM: Form = { ...DEFAULT_FORM, origin: "München", destination: "Dortmund" };

const PLACES: Record<string, string> = {
  münchen: "München Hbf", dortmund: "Dortmund Hbf", köln: "Köln Hbf", hamburg: "Hamburg Hbf",
  berlin: "Berlin Hbf", frankfurt: "Frankfurt(Main)Hbf", stuttgart: "Stuttgart Hbf",
  leipzig: "Leipzig Hbf", bremen: "Bremen Hbf", freiburg: "Freiburg(Breisgau) Hbf",
  mainz: "Mainz Hbf", augsburg: "Augsburg Hbf", nürnberg: "Nürnberg Hbf",
  hannover: "Hannover Hbf", pasing: "München-Pasing",
};
export function resolvePlace(text: string): string | null {
  const query = text.trim().toLowerCase();
  const key = Object.keys(PLACES).find((k) => query.includes(k));
  return key ? PLACES[key] : null;
}

const stationIds = new Map<string, number>();
function station(name: string): Station {
  if (!stationIds.has(name)) stationIds.set(name, stationIds.size + 1);
  const id = stationIds.get(name)!;
  return { id, name, ibnr: `de:proto:${id}` };
}
let nextId = 1000;

// [train type, number, minutes, next stop or null for the destination, minutes to change]
type Ride = [string, string, number, string | null, number];
const TEMPLATES: Ride[][] = [
  [["ICE", "612", 341, null, 0]],
  [["ICE", "516", 178, "Mannheim Hbf", 14], ["ICE", "104", 92, "Köln Hbf", 12],
    ["RE", "1", 74, null, 0]],
  [["ICE", "28", 275, "Köln Hbf", 17], ["IC", "2310", 68, null, 0]],
  [["ICE", "724", 194, "Frankfurt(Main)Hbf", 22], ["ICE", "1712", 163, null, 0]],
  [["ICE", "610", 338, null, 0]],
];

function buildJourney(from: string, to: string, rides: Ride[], start: Date): Journey {
  let clock = start.getTime();
  let at = from;
  const legs: Leg[] = rides.map(([type, number, minutes, stop, change], sequence) => {
    const next = stop ?? to;
    const leg: Leg = {
      id: nextId++, origin: station(at), destination: station(next),
      departure_time: new Date(clock).toISOString(),
      arrival_time: new Date(clock + minutes * MIN).toISOString(),
      train_type: type, train_number: number, sequence,
    };
    clock += (minutes + change) * MIN;
    at = next;
    return leg;
  });
  return {
    id: nextId++, origin: station(from), destination: station(to), legs,
    departure_time: legs[0].departure_time, arrival_time: legs[legs.length - 1].arrival_time,
  };
}

const length = (rides: Ride[]) => rides.reduce((sum, r) => sum + r[2] + r[4], 0);

export function findJourneys(form: Form): Journey[] {
  const from = resolvePlace(form.origin) ?? "München Hbf";
  const to = resolvePlace(form.destination) ?? "Dortmund Hbf";
  const wanted = new Date(`${form.date}T${form.time}`).getTime();
  const offsets = form.mode === "arrival" ? [-6, -31, -58, -95, -126] : [4, 27, 55, 88, 121];
  return TEMPLATES.map((rides, i) => {
    const edge = wanted + offsets[i] * MIN;
    return buildJourney(
      from, to, rides, new Date(form.mode === "arrival" ? edge - length(rides) * MIN : edge));
  }).sort((a, b) => a.departure_time.localeCompare(b.departure_time));
}

export function tripFrom(journeys: Journey[], names?: [string, string, string]): Trip {
  const first = journeys[0];
  return {
    id: nextId++, trip_type: "USER",
    origin: names?.[0] ?? first.origin.name, destination: names?.[1] ?? first.destination.name,
    travel_date: names?.[2] ?? isoDate(new Date(first.departure_time)),
    journeys, team_name: null, created_at: NOW.toISOString(),
  };
}

function sampleTrip(origin: string, destination: string, days: number, picks: number[]): Trip {
  const all = findJourneys({ origin, destination, date: dayFromNow(days), time: "14:30", mode: "arrival" });
  return tripFrom(picks.map((i) => all[i]));
}
const threeLegs = findJourneys({ ...FILLED_FORM, date: dayFromNow(6), time: "14:30" })
  .find((j) => j.legs.length === 3)!;
export const TRIPS: Trip[] = [
  tripFrom([threeLegs]),
  sampleTrip("Köln", "Hamburg", 1, [1, 3]), // older Trip with two Journey options
];
export const MANY_TRIPS: Trip[] = [
  ...TRIPS,
  sampleTrip("Freiburg", "Berlin", 13, [2]),
  sampleTrip("Mainz", "Leipzig", 20, [0]),
  sampleTrip("Augsburg", "Bremen", 27, [3]),
  sampleTrip("Stuttgart", "Hannover", 34, [1]),
  tripFrom([], ["Nürnberg Hbf", "Köln Hbf", dayFromNow(41)]), // older Trip without any
];

function fanOption(
  shared: Leg[] | null, feeder: string, base: Leg, shift: number, to: string,
): FanOption {
  const end = new Date(base.departure_time).getTime() + shift * MIN;
  const legs = [
    ...buildJourney(feeder, base.origin.name, [["RE", "57", 48, null, 0]],
      new Date(end - 60 * MIN)).legs,
    ...(shared ?? buildJourney(base.origin.name, to,
      [["ICE", String(520 + shift), 190, null, 0]], new Date(end)).legs),
  ];
  const last = legs[legs.length - 1];
  if (last.destination.name !== to) {
    legs.push(...buildJourney(last.destination.name, to, [["ICE", "914", 160, null, 0]],
      new Date(new Date(last.arrival_time).getTime() + 25 * MIN)).legs);
  }
  return { id: nextId++, departure_time: legs[0].departure_time, legs, includes_stretch: !!shared };
}
export function encountersFor(trip: Trip): Encounter[] {
  const journey = trip.journeys[0];
  if (!journey || trip.id === TRIPS[1].id) return [];
  const end = journey.destination.name;
  const make = (team: string, from: string, legs: Leg[], misses: number[]): Encounter => ({
    other_trip: {
      id: nextId++, trip_type: "AWAY", team_name: team, origin: from,
      destination: end,
    },
    legs, journey_ids: [journey.id],
    fan_options: [fanOption(legs, from, legs[0], 0, end),
      ...misses.map((shift) => fanOption(null, from, legs[0], shift, end))],
    coverage: { included: 1, total: misses.length + 1 },
  });
  const result = [make("FC Bayern München", "Rosenheim", journey.legs.slice(0, 1), [60])];
  if (journey.legs.length > 1) {
    result.push(make("VfB Stuttgart", "Stuttgart Hbf", journey.legs.slice(1), [30, 60, 120]));
  }
  return result;
}

export const time = (iso: string) =>
  new Date(iso).toLocaleTimeString("de-DE", { hour: "2-digit", minute: "2-digit" });
export const day = (value: string) =>
  new Date(value.length === 10 ? `${value}T12:00` : value)
    .toLocaleDateString("de-DE", { weekday: "short", day: "numeric", month: "short" });
export const minutes = (j: Journey) =>
  (new Date(j.arrival_time).getTime() - new Date(j.departure_time).getTime()) / MIN;
export const duration = (j: Journey) => `${Math.floor(minutes(j) / 60)} h ${pad(minutes(j) % 60)} min`;
export const changes = (j: Journey) =>
  j.legs.length === 1 ? "direkt" : `${j.legs.length - 1} Umstieg${j.legs.length > 2 ? "e" : ""}`;
export const trains = (j: Journey) => j.legs.map((l) => `${l.train_type} ${l.train_number}`).join(" · ");
export const departed = (j: Journey) => new Date(j.departure_time) < NOW;
export const queryText = (f: Form) =>
  `${day(f.date)}, ${f.mode === "arrival" ? "Ankunft bis" : "Abfahrt ab"} ${f.time} Uhr`;
