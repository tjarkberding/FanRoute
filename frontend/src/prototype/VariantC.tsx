// PROTOTYPE, throwaway. C: Trips first. Each Trip unfolds into its timetable, with Encounters
// pinned to the Leg where they happen. Searching happens in a panel, on a shared time axis.
import { useState } from "react";
import type { Encounter, Trip } from "../types";
import { legSignature } from "../legSignature";
import {
  NOW, NOW_TIME, TODAY, changes, day, departed, duration, queryText, time, trains,
} from "./model";
import { searchMessage, type Planner } from "./usePlanner";

const primary =
  "rounded-full bg-indigo-600 px-5 py-2.5 font-medium text-white hover:bg-indigo-700 disabled:opacity-50";

export default function VariantC({ p }: { p: Planner }) {
  const [planning, setPlanning] = useState(p.search.kind !== "idle");
  return (
    <main className="mx-auto max-w-2xl px-4 py-8">
      <div className="mb-6 flex items-center justify-between gap-4">
        <h2 className="text-xl font-semibold text-slate-900">Deine Fahrten</h2>
        {p.trips.length > 0 && (
          <button onClick={() => setPlanning(true)} className={primary}>Fahrt planen</button>
        )}
      </div>
      {p.tripsLoad === "loading" && <p className="text-slate-500">Fahrten werden geladen…</p>}
      {p.tripsLoad === "failed" && (
        <p className="text-red-800">Fahrten konnten nicht geladen werden.{" "}
          <button onClick={p.retryTrips} className="underline">Erneut versuchen</button></p>
      )}
      {p.tripsLoad === "idle" && p.trips.length === 0 && (
        <div className="py-16 text-center">
          <p className="text-lg text-slate-800">Wohin geht deine nächste Auswärtsfahrt?</p>
          <p className="mt-1 mb-6 text-slate-600">
            Suche deine Verbindung und sieh, welche Fans mit im Zug sitzen.
          </p>
          <button onClick={() => setPlanning(true)} className={primary}>Erste Fahrt planen</button>
        </div>
      )}
      <div className="border-t border-slate-300 empty:hidden">
        {p.trips.map((trip) => <TripRow key={trip.id} p={p} trip={trip} />)}
      </div>
      {planning && (
        <Planning p={p} close={() => { p.clearSearch(); setPlanning(false); }}
          saved={() => setPlanning(false)} />
      )}
    </main>
  );
}

function TripRow({ p, trip }: { p: Planner; trip: Trip }) {
  const isOpen = trip.id === p.selectedId;
  return (
    <article className="border-b border-slate-300">
      <button onClick={() => (isOpen ? p.deselect() : p.select(trip))} aria-expanded={isOpen}
        className="flex w-full items-baseline gap-4 py-4 text-left">
        <span className="w-24 shrink-0 text-sm text-slate-500">{day(trip.travel_date)}</span>
        <span className="flex-1 font-medium text-slate-900">{trip.origin} → {trip.destination}</span>
        <span aria-hidden className="text-slate-500">{isOpen ? "−" : "+"}</span>
      </button>
      {isOpen && (
        <div className="pb-6">
          <Timetable p={p} trip={trip} />
          {p.deleteId === trip.id ? (
            <div className="flex flex-wrap items-center gap-3 text-sm">
              <span className="text-red-800">
                {p.deleting === "failed" ? "Löschen hat nicht geklappt." : "Wirklich löschen?"}
              </span>
              <button disabled={p.deleting === "loading"} onClick={() => p.confirmDelete()}
                className="rounded-full bg-red-700 px-4 py-2 font-medium text-white">
                {p.deleting === "loading" ? "Wird gelöscht…"
                  : p.deleting === "failed" ? "Erneut versuchen" : "Ja, löschen"}
              </button>
              <button onClick={() => p.askDelete(null)} className="px-2 py-2 text-slate-700">Behalten</button>
            </div>
          ) : (
            <button onClick={() => p.askDelete(trip.id)} className="text-sm text-slate-600 underline">
              Fahrt löschen
            </button>
          )}
        </div>
      )}
    </article>
  );
}

export function Timetable({ p, trip }: { p: Planner; trip: Trip }) {
  return (
    <>
      <p className="mb-4 text-sm text-slate-700" aria-live="polite">
        {p.encountersLoad === "loading" && "Suche Begegnungen…"}
        {p.encountersLoad === "failed" && (
          <span className="text-red-800">Begegnungen konnten nicht geladen werden.{" "}
            <button onClick={() => p.select(trip)} className="underline">Erneut versuchen</button>
          </span>
        )}
        {p.encounters && (p.encounters.length === 0
          ? "Keine Begegnungen mit anderen Fans gefunden."
          : `${p.encounters.length} mögliche Begegnung${p.encounters.length > 1 ? "en" : ""}:`)}
      </p>
      {trip.journeys.length === 0 && (
        <p className="text-slate-600">Zu dieser Fahrt ist keine Verbindung gespeichert.</p>
      )}
      {trip.journeys.map((journey, index) => (
        <div key={journey.id} className="mb-6">
          {trip.journeys.length > 1 && (
            <p className="mb-2 text-sm font-medium text-slate-600">Reiseoption {index + 1}</p>
          )}
          <ol>
            {journey.legs.map((leg) => (
              <li key={leg.id} className="grid grid-cols-[3.5rem_1fr] gap-x-4">
                <span className="font-medium tabular-nums text-slate-900">{time(leg.departure_time)}</span>
                <span className="font-medium text-slate-900">{leg.origin.name}</span>
                <span />
                <div className="my-1 border-l-4 border-indigo-400 py-2 pl-4">
                  <p className="text-sm text-slate-600">{leg.train_type} {leg.train_number}</p>
                  {(p.encounters ?? [])
                    .filter((e) => legSignature(e.legs[0]) === legSignature(leg))
                    .map((e) => <Meeting key={e.other_trip.id} encounter={e} />)}
                </div>
                <span className="tabular-nums text-slate-600">{time(leg.arrival_time)}</span>
                <span className="mb-3 text-slate-600">{leg.destination.name}</span>
              </li>
            ))}
          </ol>
        </div>
      ))}
    </>
  );
}

function Meeting({ encounter: e }: { encounter: Encounter }) {
  const last = e.legs[e.legs.length - 1];
  const shared = new Set(e.legs.map(legSignature));
  const options = [...e.fan_options].sort((a, b) =>
    a.departure_time.localeCompare(b.departure_time));
  const firstShared = options.find((option) => option.includes_stretch);
  return (
    <details className="mt-2 rounded-md bg-rose-50 px-3 py-2 text-sm">
      <summary className="cursor-pointer text-rose-900">
        <strong>Fans von {e.other_trip.team_name}</strong> bis {last.destination.name}
      </summary>
      <p className="mt-2 font-medium text-slate-900">
        {e.other_trip.origin} → {e.other_trip.destination}
      </p>
      <p className="text-slate-700">
        {e.coverage.included} von {e.coverage.total} Fan-Reiseoptionen enthalten diese Strecke.
      </p>
      <div className="mt-2 divide-y divide-rose-200 border-t border-rose-200">
        {options.map((option) => (
          <details key={option.id} open={option.id === firstShared?.id} className="py-2">
            <summary className="cursor-pointer text-slate-800">
              <strong>
                {time(option.departure_time)} – {time(option.legs[option.legs.length - 1].arrival_time)}
              </strong>{" "}
              {option.includes_stretch ? "mit gemeinsamer Strecke" : "ohne gemeinsame Strecke"}
            </summary>
            <ol className="mt-2 space-y-1">
              {option.legs.map((leg) => {
                const together = option.includes_stretch && shared.has(legSignature(leg));
                return (
                  <li key={leg.id} className={`border-l-4 py-1 pl-3 ${together
                    ? "border-rose-500 bg-white" : "border-slate-300"}`}>
                    <span className="flex flex-wrap justify-between gap-x-3">
                      <strong className="text-slate-800">{leg.train_type} {leg.train_number}</strong>
                      {together && <span className="pr-2 text-rose-800">Gemeinsame Strecke</span>}
                    </span>
                    <span className="block text-slate-700">
                      {time(leg.departure_time)} {leg.origin.name}
                    </span>
                    <span className="block text-slate-700">
                      {time(leg.arrival_time)} {leg.destination.name}
                    </span>
                  </li>
                );
              })}
            </ol>
          </details>
        ))}
      </div>
    </details>
  );
}

function Planning({ p, close, saved }: { p: Planner; close: () => void; saved: () => void }) {
  const [editing, setEditing] = useState(p.query === null);
  const message = searchMessage(p.search);
  const bad = p.search.kind === "unknown" ? p.search.field : null;
  const showForm = editing || !p.query;
  const line = "w-full border-b-2 border-slate-300 bg-transparent py-2 text-xl text-slate-900 outline-none focus:border-indigo-600";
  return (
    <div className="fixed inset-0 z-10 flex justify-end bg-slate-900/40">
      <div role="dialog" aria-label="Fahrt planen" className="flex w-full max-w-xl flex-col bg-white">
        <div className="flex items-center justify-between border-b border-slate-200 px-5 py-4">
          <h2 className="font-semibold text-slate-900">Fahrt planen</h2>
          <button onClick={close} className="text-slate-600">Abbrechen</button>
        </div>
        <div className="flex-1 overflow-y-auto p-5">
          {showForm ? (
            <form className="space-y-6" onSubmit={(e) => { e.preventDefault(); setEditing(false); p.runSearch(); }}>
              {(["origin", "destination"] as const).map((name) => (
                <label key={name} className="block text-sm text-slate-600">
                  {name === "origin" ? "Wo startest du?" : "Wohin fährst du?"}
                  <input required value={p.form[name]} placeholder="Stadt oder Bahnhof"
                    aria-invalid={bad === name} className={`${line} ${bad === name ? "border-red-600" : ""}`}
                    onChange={(e) => p.setForm({ [name]: e.target.value })} />
                  {bad === name && message && (
                    <span className="mt-1 block text-red-700">{message.title}. {message.text}</span>
                  )}
                </label>
              ))}
              <div className="grid grid-cols-2 gap-4">
                <label className="col-span-2 text-sm text-slate-600">
                  Deine Uhrzeit ist die
                  <select value={p.form.mode} className={line}
                    onChange={(e) => p.setForm({ mode: e.target.value as "arrival" | "departure" })}>
                    <option value="arrival">Ankunft bis</option>
                    <option value="departure">Abfahrt ab</option>
                  </select>
                </label>
                <input type="date" aria-label="Datum" min={TODAY} required value={p.form.date} className={line}
                  onChange={(e) => p.setForm({ date: e.target.value })} />
                <input type="time" aria-label="Uhrzeit" required value={p.form.time} className={line}
                  onChange={(e) => p.setForm({ time: e.target.value })} />
              </div>
              {p.tight && (
                <p className="text-sm text-amber-800">
                  Es ist schon {NOW_TIME} Uhr. Bis {p.form.time} Uhr kommst du kaum noch an.{" "}
                  <button type="button" className="font-medium underline"
                    onClick={() => { setEditing(false); p.searchFromNow(); }}>
                    Lieber ab jetzt suchen
                  </button>
                </p>
              )}
              {message && !bad && (
                <p role="alert" className="rounded-md bg-slate-100 p-4 text-slate-800">
                  <strong className="block">{message.title}</strong>{message.text}
                </p>
              )}
              <button disabled={p.search.kind === "loading"} className={`${primary} w-full`}>
                {p.search.kind === "loading" ? "Verbindungen werden gesucht…" : "Verbindungen suchen"}
              </button>
            </form>
          ) : (
            <Axis p={p} edit={() => setEditing(true)} />
          )}
        </div>
        {!showForm && p.journeys.length > 0 && (
          <div className="border-t border-slate-200 p-5">
            {p.saving === "failed" && (
              <p className="mb-2 text-red-700">Speichern hat nicht geklappt. Versuche es noch einmal.</p>
            )}
            <button disabled={!p.chosen || p.saving === "loading"} onClick={() => p.save(saved)}
              className={`${primary} w-full`}>
              {p.saving === "loading" ? "Wird gespeichert…"
                : p.chosen ? "Als Fahrt speichern" : "Wähle eine Verbindung"}
            </button>
          </div>
        )}
      </div>
    </div>
  );
}

function Axis({ p, edit }: { p: Planner; edit: () => void }) {
  const all = p.search.kind === "results" ? p.search.journeys : [];
  const shown = p.journeys;
  const start = Math.min(...shown.map((j) => +new Date(j.departure_time)));
  const end = Math.max(...shown.map((j) => +new Date(j.arrival_time)));
  const at = (iso: string | Date) => ((+new Date(iso) - start) / (end - start)) * 100;
  const now = at(NOW);
  return (
    <div>
      <button onClick={edit} className="mb-5 w-full text-left">
        <span className="block font-semibold text-slate-900">
          {all[0].origin.name} → {all[0].destination.name}
        </span>
        <span className="text-sm text-slate-600">
          {p.query && queryText(p.query)} · <span className="text-indigo-700 underline">Ändern</span>
        </span>
      </button>
      {p.departedCount > 0 && p.departedMode !== "warn" && (
        <p className="mb-4 text-sm text-slate-700">
          {p.allDeparted ? "Alle Verbindungen" : `${p.departedCount} Verbindungen`} sind schon
          abgefahren{p.departedMode === "hide" && !p.allDeparted ? " und ausgeblendet" : ""}.{" "}
          <button onClick={p.searchFromNow} className="font-medium text-indigo-700 underline">
            Ab jetzt suchen
          </button>
        </p>
      )}
      <div className="relative space-y-2">
        {shown.map((j) => (
          <button key={j.id} onClick={() => p.choose(j.id)} aria-pressed={p.chosenId === j.id}
            className={`block w-full rounded-md py-3 text-left ${p.chosenId === j.id
              ? "bg-indigo-50 outline-2 outline-indigo-600" : "hover:bg-slate-50"}`}>
            <span className="flex justify-between px-2 text-sm">
              <strong className={departed(j) ? "text-slate-500" : "text-slate-900"}>
                {time(j.departure_time)} – {time(j.arrival_time)}
              </strong>
              <span className="text-slate-600">{duration(j)}, {changes(j)}</span>
            </span>
            <span className="relative my-2 block h-5">
              {j.legs.map((leg) => (
                <span key={leg.id} className={`absolute h-5 rounded-sm ${
                  departed(j) ? "bg-slate-300" : "bg-indigo-500"}`}
                  style={{ left: `${at(leg.departure_time)}%`,
                    width: `${at(leg.arrival_time) - at(leg.departure_time)}%` }} />
              ))}
              {now > 0 && now < 100 && (
                <span className="absolute -inset-y-1 border-l-2 border-rose-600"
                  style={{ left: `${now}%` }} />
              )}
            </span>
            <span className="block px-2 text-sm text-slate-600">
              {trains(j)}{departed(j) && " · schon abgefahren"}
            </span>
          </button>
        ))}
        {shown.length > 0 && now > 0 && now < 100 && (
          <div className="pointer-events-none absolute bottom-0"
            style={{ left: `${now}%` }}>
            <span className="absolute -bottom-6 -translate-x-1/2 text-xs whitespace-nowrap text-rose-700">
              jetzt {NOW_TIME}
            </span>
          </div>
        )}
      </div>
      {shown.length > 0 && <div className="h-6" />}
    </div>
  );
}
