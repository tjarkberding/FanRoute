// PROTOTYPE, throwaway. In-memory state for the page; every variant renders the same state.
import { useRef, useState } from "react";
import type { Encounter, Journey, Trip } from "../types";
import {
  DEFAULT_FORM, FILLED_FORM, MANY_TRIPS, NOW, NOW_TIME, TODAY, TRIPS, dayFromNow, departed,
  encountersFor, findJourneys, resolvePlace, tripFrom, type Form, type SearchState,
} from "./model";

export const SCENARIOS = {
  start: "Start",
  "trips-empty": "Noch keine Fahrten",
  "trips-many": "Viele Fahrten (auch alte)",
  "trips-loading": "Fahrten laden",
  "trips-failed": "Fahrten: Fehler",
  searching: "Suche läuft",
  results: "Ergebnisse (in 6 Tagen)",
  "departed-all": "Heute, Standardzeit: alle abgefahren",
  "departed-some": "Heute, bis 20:15: teils abgefahren",
  "unknown-origin": "Start nicht erkannt",
  "unknown-destination": "Ziel nicht erkannt",
  "no-journeys": "Keine Verbindungen",
  unavailable: "Fahrplandienst gestört",
  chosen: "Verbindung gewählt",
  saving: "Speichern läuft",
  "save-failed": "Speichern: Fehler",
  saved: "Gespeichert, mit Begegnungen",
  "encounters-loading": "Begegnungen laden",
  "encounters-none": "Keine Begegnungen",
  "encounters-failed": "Begegnungen: Fehler",
  "delete-confirm": "Löschen bestätigen",
  "delete-failed": "Löschen: Fehler",
} as const;
export type Scenario = keyof typeof SCENARIOS;

export const DEPARTED_MODES = {
  mark: "markieren",
  hide: "ausblenden",
  warn: "vorab warnen",
} as const;
export type DepartedMode = keyof typeof DEPARTED_MODES;

type Load = "idle" | "loading" | "failed";
interface State {
  form: Form;
  search: SearchState;
  chosenId: number | null;
  saving: Load;
  trips: Trip[];
  tripsLoad: Load;
  selectedId: number | null;
  encounters: Encounter[] | null;
  encountersLoad: Load;
  deleteId: number | null;
  deleting: Load;
}

function initial(scenario: Scenario): State {
  const state: State = {
    form: DEFAULT_FORM, search: { kind: "idle" }, chosenId: null, saving: "idle", trips: TRIPS,
    tripsLoad: "idle", selectedId: null, encounters: null, encountersLoad: "idle",
    deleteId: null, deleting: "idle",
  };
  const withResults = (patch: Partial<Form>): State => {
    const form = { ...FILLED_FORM, ...patch };
    return { ...state, form, search: { kind: "results", journeys: findJourneys(form), query: form } };
  };
  const later = { date: dayFromNow(6), time: "14:30" };
  const withChoice = (saving: Load): State => {
    const next = withResults(later);
    return {
      ...next, saving,
      chosenId: next.search.kind === "results" ? next.search.journeys[2].id : null,
    };
  };
  const selected = (trip: Trip): State =>
    ({ ...state, selectedId: trip.id, encounters: encountersFor(trip) });
  switch (scenario) {
    case "start": return state;
    case "trips-empty": return { ...state, trips: [] };
    case "trips-many": return { ...state, trips: MANY_TRIPS };
    case "trips-loading": return { ...state, trips: [], tripsLoad: "loading" };
    case "trips-failed": return { ...state, trips: [], tripsLoad: "failed" };
    case "searching": return { ...state, form: { ...FILLED_FORM, ...later }, search: { kind: "loading" } };
    case "results": return withResults(later);
    case "departed-all": return withResults({});
    case "departed-some": return withResults({ time: "20:15" });
    case "unknown-origin": return {
      ...state, form: { ...FILLED_FORM, origin: "Münchhen" },
      search: { kind: "unknown", field: "origin", text: "Münchhen" },
    };
    case "unknown-destination": return {
      ...state, form: { ...FILLED_FORM, destination: "Dortmnd" },
      search: { kind: "unknown", field: "destination", text: "Dortmnd" },
    };
    case "no-journeys": return {
      ...state, form: { ...FILLED_FORM, ...later, time: "03:00" }, search: { kind: "none" },
    };
    case "unavailable": return {
      ...state, form: { ...FILLED_FORM, ...later }, search: { kind: "unavailable" },
    };
    case "chosen": return withChoice("idle");
    case "saving": return withChoice("loading");
    case "save-failed": return withChoice("failed");
    case "saved": return selected(TRIPS[0]);
    case "encounters-loading": return {
      ...state, selectedId: TRIPS[0].id, encountersLoad: "loading",
    };
    case "encounters-none": return selected(TRIPS[1]);
    case "encounters-failed": return {
      ...state, selectedId: TRIPS[0].id, encountersLoad: "failed",
    };
    case "delete-confirm": return { ...selected(TRIPS[0]), deleteId: TRIPS[0].id };
    case "delete-failed": return {
      ...selected(TRIPS[0]), deleteId: TRIPS[0].id, deleting: "failed",
    };
  }
}

export function usePlanner(scenario: Scenario, departedMode: DepartedMode) {
  const [state, setState] = useState(() => initial(scenario));
  const searchRun = useRef(0);
  const encounterRun = useRef(0);
  const patch = (next: Partial<State>) => setState((old) => ({ ...old, ...next }));

  const runSearch = (override: Partial<Form> = {}) => {
    const form = { ...state.form, ...override };
    const run = ++searchRun.current;
    patch({ form, search: { kind: "loading" }, chosenId: null, saving: "idle" });
    setTimeout(() => {
      if (run !== searchRun.current) return;
      const unknown = (["origin", "destination"] as const).find((f) => !resolvePlace(form[f]));
      patch({
        search: unknown
          ? { kind: "unknown", field: unknown, text: form[unknown] }
          : { kind: "results", journeys: findJourneys(form), query: form },
      });
    }, 1200);
  };

  const select = (trip: Trip) => {
    const run = ++encounterRun.current;
    patch({
      selectedId: trip.id, encounters: null, encountersLoad: "loading", deleteId: null,
      deleting: "idle",
    });
    setTimeout(() => {
      if (run === encounterRun.current) {
        patch({ encounters: encountersFor(trip), encountersLoad: "idle" });
      }
    }, 700);
  };
  const deselect = () => {
    encounterRun.current++;
    patch({ selectedId: null, encounters: null, encountersLoad: "idle", deleteId: null });
  };

  const all: Journey[] = state.search.kind === "results" ? state.search.journeys : [];
  const departedCount = all.filter(departed).length;
  const journeys = departedMode === "hide" ? all.filter((j) => !departed(j)) : all;
  const wanted = new Date(`${state.form.date}T${state.form.time}`).getTime();

  return {
    ...state,
    departedMode,
    journeys,
    departedCount,
    allDeparted: all.length > 0 && departedCount === all.length,
    query: state.search.kind === "results" ? state.search.query : null,
    // "vorab warnen": the form speaks up while the arrival is less than two hours away
    tight: departedMode === "warn" && state.form.mode === "arrival" &&
      wanted - NOW.getTime() < 2 * 3_600_000,
    selected: state.trips.find((t) => t.id === state.selectedId) ?? null,
    chosen: all.find((j) => j.id === state.chosenId) ?? null,
    setForm: (form: Partial<Form>) => patch({ form: { ...state.form, ...form } }),
    runSearch: () => runSearch(),
    searchFromNow: () => runSearch({ mode: "departure", date: TODAY, time: NOW_TIME }),
    clearSearch: () => {
      searchRun.current++;
      patch({ search: { kind: "idle" }, chosenId: null, saving: "idle" });
    },
    choose: (id: number | null) => patch({ chosenId: id, saving: "idle" }),
    save: (onSaved: () => void) => {
      const journey = all.find((j) => j.id === state.chosenId);
      if (!journey) return;
      patch({ saving: "loading" });
      setTimeout(() => {
        const trip = tripFrom([journey]);
        setState((old) => ({
          ...old, trips: [trip, ...old.trips], saving: "idle", chosenId: null,
          search: { kind: "idle" },
        }));
        select(trip);
        onSaved();
      }, 700);
    },
    select,
    deselect,
    retryTrips: () => patch({ tripsLoad: "idle", trips: TRIPS }),
    askDelete: (id: number | null) => patch({ deleteId: id, deleting: "idle" }),
    confirmDelete: (onDeleted?: () => void) => {
      const id = state.deleteId;
      patch({ deleting: "loading" });
      setTimeout(() => {
        if (id === state.selectedId) encounterRun.current++;
        setState((old) => ({
          ...old, trips: old.trips.filter((t) => t.id !== id), deleteId: null, deleting: "idle",
          ...(old.selectedId === id
            ? { selectedId: null, encounters: null, encountersLoad: "idle" as const } : {}),
        }));
        onDeleted?.();
      }, 600);
    },
  };
}
export type Planner = ReturnType<typeof usePlanner>;

export function searchMessage(search: SearchState): { title: string; text: string } | null {
  switch (search.kind) {
    case "unknown": return {
      title: `${search.field === "origin" ? "Start" : "Ziel"} „${search.text}“ nicht erkannt`,
      text: "Prüfe die Schreibweise oder gib die Stadt ohne Zusätze ein.",
    };
    case "none": return {
      title: "Keine Verbindungen gefunden",
      text: "Start und Ziel sind bekannt, aber in den vier Stunden um deine Uhrzeit fährt nichts. " +
        "Versuche eine andere Zeit.",
    };
    case "unavailable": return {
      title: "Fahrplandienst nicht erreichbar",
      text: "Das liegt nicht an deiner Eingabe. Versuche es in ein paar Minuten noch einmal.",
    };
    default: return null;
  }
}
