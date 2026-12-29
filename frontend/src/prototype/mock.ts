// PROTOTYPE (#40), throwaway. Invented trains, times and matches. Replaces fetch for /api, so
// neither Django nor Transitous is ever contacted.
import type { Journey, Trip } from "../types";
import {
  first, last, locate, type Direction, type RideEncounter, type RideLeg, type RideOption, type Stop,
} from "./model";

let nextId = 1;
const stationIds = new Map<string, number>();
function station(name: string) {
  if (!stationIds.has(name)) stationIds.set(name, stationIds.size + 1);
  const id = stationIds.get(name)!;
  return { id, name, ibnr: `mock:${id}` };
}

interface Train { type: string; number: string; stops: Stop[] }

/** "Dortmund Hbf 07:37 | Hamm 07:55 07:57 | München Hbf 12:52" */
function train(date: string, name: string, route: string): Train {
  const [type, number] = name.split(" ");
  let day = Date.parse(`${date}T00:00:00+01:00`);
  let previous = "";
  const at = (time: string) => {
    if (time < previous) day += 86_400_000;
    previous = time;
    const [h, m] = time.split(":").map(Number);
    return new Date(day + (h * 60 + m) * 60_000).toISOString();
  };
  const parts = route.split(" | ");
  const stops = parts.map((part, i) => {
    const [, stop, a, b] = /^(.*?) (\d\d:\d\d)(?: (\d\d:\d\d))?$/.exec(part)!;
    return {
      station: station(stop),
      arrival: i === 0 ? null : at(a),
      departure: i === parts.length - 1 ? null : at(b ?? a),
    };
  });
  return { type, number, stops };
}

function ride(t: Train, from?: string, to?: string): RideLeg {
  const a = from ? t.stops.findIndex((s) => s.station.name === from) : 0;
  const b = to ? t.stops.findIndex((s) => s.station.name === to) : t.stops.length - 1;
  if (a < 0 || b <= a) throw new Error(`${t.type} ${t.number}: ${from} → ${to}`);
  return {
    id: nextId++, sequence: 0, train_type: t.type, train_number: t.number,
    origin: t.stops[a].station, destination: t.stops[b].station,
    departure_time: t.stops[a].departure!, arrival_time: t.stops[b].arrival!,
    stops: t.stops.slice(a, b + 1),
  };
}

const clock = (minutes: number) =>
  `${String(Math.floor(minutes / 60) % 24).padStart(2, "0")}:${String(minutes % 60).padStart(2, "0")}`;

/** Options that never touch the user's train: one change at `via`. */
function others(date: string, count: number, from: string, via: string, to: string,
  start: number, every: number, [ride1, ride2]: [number, number]): RideLeg[][] {
  return Array.from({ length: count }, (_, i) => {
    const dep = start + i * every;
    const change = dep + ride1 + 11 + (i % 3) * 6;
    return [
      ride(train(date, `${i % 2 ? "IC" : "ICE"} ${540 + i * 2}`, `${from} ${clock(dep)} | ${via} ${clock(dep + ride1)}`)),
      ride(train(date, `ICE ${770 + i * 3}`, `${via} ${clock(change)} | ${to} ${clock(change + ride2)}`)),
    ];
  });
}

/** One Encounter per Shared stretch; Coverage is counted the way #41 describes. */
function fanTrip(team: string, origin: string, destination: string, direction: Direction,
  journeys: RideLeg[][], stretches: RideLeg[][], expected: string[]): RideEncounter[] {
  const id = nextId++;
  const optionIds = journeys.map(() => nextId++);
  return stretches.map((legs, k) => {
    const fan_options: RideOption[] = journeys.map((j, i) => ({
      id: optionIds[i], legs: j, departure_time: first(j).departure_time,
      includes_stretch: locate(j, legs) >= 0,
    }));
    const coverage = {
      included: fan_options.filter((o) => o.includes_stretch).length, total: fan_options.length,
    };
    if (`${coverage.included}/${coverage.total}` !== expected[k])
      throw new Error(`Mock data: ${team} ${coverage.included}/${coverage.total}, not ${expected[k]}`);
    return {
      other_trip: { id, trip_type: "AWAY", team_name: team, origin, destination },
      direction, legs, journey_ids: [], fan_options, coverage,
    };
  });
}

function userTrip(id: number, date: string, origin: string, destination: string, legs: RideLeg[]): Trip {
  const journey: Journey = {
    id: id * 10, origin: first(legs).origin, destination: last(legs).destination,
    departure_time: first(legs).departure_time, arrival_time: last(legs).arrival_time, legs,
  };
  return {
    id, trip_type: "USER", origin, destination, travel_date: date, team_name: null,
    journeys: [journey], created_at: "2026-12-29T10:00:00Z",
  };
}

const DO = "Dortmund Hbf", HAM = "Hamm (Westf) Hbf", KS = "Kassel-Wilhelmshöhe", WÜ = "Würzburg Hbf",
  N = "Nürnberg Hbf", M = "München Hbf", GE = "Gelsenkirchen Hbf", S = "Stuttgart Hbf", E = "Essen Hbf",
  WOB = "Wolfsburg Hbf", H = "Hannover Hbf", A = "Augsburg Hbf", F = "Frankfurt (Main) Hbf",
  K = "Köln Hbf", MA = "Mannheim Hbf", FRA = "Frankfurt (M) Flughafen", FR = "Freiburg (Brsg) Hbf",
  MG = "Mönchengladbach Hbf";
const SAT = "2027-01-09", SUN = "2027-01-10";

// 1. Way there, one train, three Fan groups, four Encounters.
const ice1123 = train(SAT, "ICE 1123", `${DO} 07:37 | ${HAM} 07:55 07:57 | Paderborn Hbf 08:24 08:26 | ${KS} 09:36 09:38 | Fulda 10:08 10:10 | ${WÜ} 10:43 10:45 | ${N} 11:38 11:41 | Ingolstadt Hbf 12:13 12:15 | ${M} 12:52`);
const toStuttgart = train(SAT, "RE 8", `${WÜ} 10:57 | ${S} 13:12`);
const ice373 = train(SAT, "ICE 373", `${WOB} 08:15 | ${KS} 09:24`);
const outbound = [
  ...fanTrip("Borussia Dortmund", "Dortmund", "München", "there", [
    [ride(ice1123)],
    [ride(train(SAT, "RE 1", `${DO} 07:21 | ${HAM} 07:44`)), ride(ice1123, HAM)],
    [ride(train(SAT, "ICE 513", `${DO} 06:23 | ${K} 07:49 07:55 | ${S} 10:08 10:12 | ${M} 12:28`))],
    [ride(train(SAT, "ICE 515", `${DO} 08:23 | ${K} 09:49 09:55 | ${S} 12:08 12:12 | ${M} 14:28`))],
    [ride(train(SAT, "ICE 945", `${DO} 08:48 | ${H} 10:28`)), ride(train(SAT, "ICE 587", `${H} 10:41 | ${M} 15:05`))],
  ], [[ride(ice1123)], [ride(ice1123, HAM)]], ["1/5", "2/5"]),
  ...fanTrip("FC Schalke 04", "Gelsenkirchen", "Stuttgart", "there", [
    [ride(train(SAT, "S 2", `${GE} 06:49 | ${DO} 07:14`)), ride(ice1123, DO, WÜ), ride(toStuttgart)],
    [ride(train(SAT, "RE 3", `${GE} 06:58 | ${DO} 07:25`)), ride(ice1123, DO, WÜ), ride(toStuttgart)],
    ...others(SAT, 2, GE, E, S, 482, 60, [9, 205]),
  ], [[ride(ice1123, DO, WÜ)]], ["2/4"]),
  ...fanTrip("VfL Wolfsburg", "Wolfsburg", "Augsburg", "there", [
    [ride(ice373), ride(ice1123, KS, N), ride(train(SAT, "ICE 1601", `${N} 11:58 | ${A} 13:04`))],
    [ride(ice373), ride(ice1123, KS, N), ride(train(SAT, "RE 16", `${N} 12:05 | ${A} 13:49`))],
    [ride(train(SAT, "RE 30", `${WOB} 07:02 | ${H} 08:04`)), ride(train(SAT, "ICE 75", `${H} 08:21 | ${KS} 09:17`)), ride(ice1123, KS, N), ride(train(SAT, "ICE 1601", `${N} 11:58 | ${A} 13:04`))],
    ...others(SAT, 12, WOB, H, A, 392, 21, [36, 238]),
  ], [[ride(ice1123, KS, N)]], ["3/15"]),
];

// 2. Way home with a change: one stretch runs across both trains.
const ice628 = train(SAT, "ICE 628", `${M} 18:20 | ${N} 19:24 19:27 | ${WÜ} 20:21 20:23 | ${F} 21:33`);
const ice818 = train(SAT, "ICE 818", `${F} 21:52 | ${K} 23:05 23:10 | Düsseldorf Hbf 23:32 23:34 | ${E} 23:58 00:00 | ${DO} 00:22`);
const home = [
  ...fanTrip("Borussia Dortmund", "München", "Dortmund", "back", [
    [ride(ice628), ride(ice818)],
    [ride(ice628), ride(train(SAT, "ICE 1558", `${F} 22:06 | ${H} 00:21`)), ride(train(SUN, "ICE 940", `${H} 00:40 | ${DO} 02:19`))],
    [ride(ice628), ride(train(SAT, "IC 2220", `${F} 22:17 | ${DO} 01:34`))],
    ...others(SAT, 11, M, WÜ, DO, 1085, 20, [121, 214]),
  ], [[ride(ice628), ride(ice818)], [ride(ice628)]], ["1/14", "3/14"]),
  ...fanTrip("FC Schalke 04", "Stuttgart", "Gelsenkirchen", "back", [
    [ride(train(SAT, "ICE 690", `${S} 20:05 | ${F} 21:28`)), ride(ice818, F, E), ride(train(SUN, "RE 2", `${E} 00:09 | ${GE} 00:18`))],
    ...others(SAT, 3, S, K, GE, 1095, 50, [135, 65]),
  ], [[ride(ice818, F, E)]], ["1/4"]),
];

// 3. Sunday evening: one Fan group on its way there, one on its way home, on the same train.
const ice512 = train(SUN, "ICE 512", `${MA} 17:50 | ${FRA} 18:21 18:24 | ${K} 19:20`);
const mixed = [
  ...fanTrip("SC Freiburg", "Freiburg", "Köln", "there", [
    [ride(train(SUN, "ICE 72", `${FR} 15:57 | ${MA} 17:23`)), ride(ice512)],
    [ride(train(SUN, "ICE 208", `${FR} 16:09 | ${MA} 17:36`)), ride(ice512)],
    ...others(SUN, 4, FR, MA, K, 735, 41, [86, 92]),
  ], [[ride(ice512)]], ["2/6"]),
  ...fanTrip("Borussia Mönchengladbach", "Frankfurt", "Mönchengladbach", "back", [
    [ride(train(SUN, "S 8", `${F} 18:01 | ${FRA} 18:12`)), ride(ice512, FRA), ride(train(SUN, "RE 8", `${K} 19:32 | ${MG} 20:28`))],
    [ride(train(SUN, "S 9", `${F} 18:04 | ${FRA} 18:16`)), ride(ice512, FRA), ride(train(SUN, "RB 27", `${K} 19:46 | ${MG} 20:55`))],
    ...others(SUN, 5, F, K, MG, 1105, 38, [78, 58]),
  ], [[ride(ice512, FRA)]], ["2/7"]),
];

let trips = [
  userTrip(1, SAT, "Dortmund", "München", [ride(ice1123)]),
  userTrip(2, SAT, "München", "Dortmund", [ride(ice628), ride(ice818)]),
  userTrip(3, SUN, "Mannheim", "Dortmund", [ride(ice512), ride(train(SUN, "RE 1", `${K} 19:33 | ${E} 20:28 20:30 | ${DO} 20:55`))]),
  userTrip(4, SAT, "Münster", "Bremen", [ride(train(SAT, "IC 2310", "Münster (Westf) Hbf 10:03 | Osnabrück Hbf 10:26 10:28 | Bremen Hbf 11:20"))]),
];
const encounters: Record<number, RideEncounter[]> = { 1: outbound, 2: home, 3: mixed, 4: [] };

export function installMockApi() {
  const real = window.fetch.bind(window);
  window.fetch = async (input, init) => {
    const url = new URL(input instanceof Request ? input.url : input, location.href);
    if (!url.pathname.startsWith("/api/")) return real(input, init);
    const id = Number(/^\/api\/trips\/(\d+)\//.exec(url.pathname)?.[1]);
    if (url.pathname.endsWith("/encounters/")) return Response.json({ encounters: encounters[id] ?? [] });
    if (id && init?.method === "DELETE") {
      trips = trips.filter((trip) => trip.id !== id);
      return new Response(null, { status: 204 });
    }
    if (url.pathname === "/api/trips/" && !init?.method) return Response.json(trips);
    if (url.pathname === "/api/journeys/search/") return Response.json({ journeys: [] });
    return Response.json({ detail: "Im Prototyp nicht verfügbar" }, { status: 501 });
  };
}
