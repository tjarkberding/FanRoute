// PROTOTYPE, throwaway. A: Trip list beside one work area that shows a search OR a Trip.
import { useState } from "react";
import EncounterPanel from "../components/EncounterPanel";
import { NOW_TIME, TODAY, changes, day, departed, duration, queryText, time, trains } from "./model";
import { searchMessage, type Planner } from "./usePlanner";

const input = "mt-1 w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-slate-900";
const primary =
  "rounded-md bg-indigo-600 px-4 py-2 font-medium text-white hover:bg-indigo-700 disabled:opacity-50";
const quiet = "rounded-md border border-slate-300 bg-white px-4 py-2 text-slate-700 hover:bg-slate-50";

export default function VariantA({ p }: { p: Planner }) {
  // Phones show either the list or the work area, never both.
  const [open, setOpen] = useState(p.search.kind !== "idle" || p.selected !== null);
  const startSearch = () => { p.deselect(); setOpen(true); };

  return (
    <main className="mx-auto max-w-6xl md:grid md:min-h-[80vh] md:grid-cols-[18rem_1fr]">
      <aside className={`border-slate-200 p-4 md:block md:border-r ${open ? "hidden" : ""}`}>
        <button onClick={startSearch} className={`${primary} w-full`}>+ Neue Fahrt suchen</button>
        <h2 className="mt-6 mb-2 text-sm font-semibold text-slate-500">Deine Fahrten</h2>
        {p.tripsLoad === "loading" && <p className="text-slate-500">Fahrten werden geladen…</p>}
        {p.tripsLoad === "failed" && (
          <div className="text-sm text-red-800">
            Fahrten konnten nicht geladen werden.{" "}
            <button onClick={p.retryTrips} className="underline">Erneut versuchen</button>
          </div>
        )}
        {p.tripsLoad === "idle" && p.trips.length === 0 && (
          <p className="text-sm text-slate-600">
            Noch keine Fahrt gespeichert. Suche oben eine Verbindung, um zu starten.
          </p>
        )}
        <ul className="divide-y divide-slate-200">
          {p.trips.map((trip) => (
            <li key={trip.id}>
              <button
                onClick={() => { p.select(trip); setOpen(true); }}
                className={`w-full rounded-md px-3 py-3 text-left ${
                  trip.id === p.selectedId ? "bg-indigo-100" : "hover:bg-slate-100"}`}
              >
                <div className="text-sm text-slate-500">{day(trip.travel_date)}</div>
                <div className="font-medium text-slate-900">{trip.origin} → {trip.destination}</div>
              </button>
            </li>
          ))}
        </ul>
      </aside>

      <section className={`p-4 md:block md:p-8 ${open ? "" : "hidden"}`}>
        <button onClick={() => setOpen(false)} className="mb-4 text-indigo-700 md:hidden">
          ← Deine Fahrten
        </button>
        {p.selected ? <TripView p={p} close={() => setOpen(false)} /> : <SearchView p={p} />}
      </section>
    </main>
  );
}

function SearchView({ p }: { p: Planner }) {
  const message = searchMessage(p.search);
  const bad = p.search.kind === "unknown" ? p.search.field : null;
  return (
    <div>
      <h2 className="text-xl font-semibold text-slate-900">Neue Fahrt</h2>
      <form
        className="mt-4 grid grid-cols-2 gap-4"
        onSubmit={(e) => { e.preventDefault(); p.runSearch(); }}
      >
        {(["origin", "destination"] as const).map((field) => (
          <label key={field} className="col-span-2 text-sm text-slate-600 sm:col-span-1">
            {field === "origin" ? "Start" : "Ziel"}
            <input
              required value={p.form[field]} aria-invalid={bad === field}
              onChange={(e) => p.setForm({ [field]: e.target.value })}
              placeholder="Stadt oder Bahnhof"
              className={`${input} ${bad === field ? "border-red-500 ring-1 ring-red-500" : ""}`}
            />
            {bad === field && message && (
              <span className="mt-1 block text-red-700">{message.title}. {message.text}</span>
            )}
          </label>
        ))}
        <label className="text-sm text-slate-600">
          Datum
          <input type="date" min={TODAY} required value={p.form.date} className={input}
            onChange={(e) => p.setForm({ date: e.target.value })} />
        </label>
        <label className="text-sm text-slate-600">
          Uhrzeit
          <input type="time" required value={p.form.time} className={input}
            onChange={(e) => p.setForm({ time: e.target.value })} />
        </label>
        <div className="col-span-2 flex flex-wrap items-center gap-4">
          {(["arrival", "departure"] as const).map((mode) => (
            <label key={mode} className="flex items-center gap-2 text-slate-800">
              <input type="radio" name="mode-a" checked={p.form.mode === mode}
                onChange={() => p.setForm({ mode })} />
              {mode === "arrival" ? "Ankunft bis" : "Abfahrt ab"}
            </label>
          ))}
          <button disabled={p.search.kind === "loading"} className={`${primary} w-full sm:ml-auto sm:w-auto`}>
            {p.search.kind === "loading" ? "Suche läuft…" : "Verbindungen suchen"}
          </button>
        </div>
        {p.tight && (
          <p className="col-span-2 rounded-md bg-amber-50 p-3 text-sm text-amber-900">
            Es ist schon {NOW_TIME} Uhr. Bis {p.form.time} Uhr kommst du kaum noch an.{" "}
            <button type="button" onClick={p.searchFromNow} className="font-medium underline">
              Lieber ab jetzt suchen
            </button>
          </p>
        )}
      </form>

      <div className="mt-8" aria-live="polite">
        {p.search.kind === "loading" && (
          <div className="space-y-2">
            {[0, 1, 2].map((i) => <div key={i} className="h-16 rounded-md bg-slate-200" />)}
          </div>
        )}
        {message && !bad && (
          <div className="rounded-md border border-slate-300 bg-white p-4">
            <p className="font-medium text-slate-900">{message.title}</p>
            <p className="mt-1 text-slate-600">{message.text}</p>
            {p.search.kind === "unavailable" && (
              <button onClick={p.runSearch} className={`${quiet} mt-3`}>Erneut versuchen</button>
            )}
          </div>
        )}
        {p.query && <Results p={p} />}
      </div>
    </div>
  );
}

function Results({ p }: { p: Planner }) {
  const first = p.search.kind === "results" ? p.search.journeys[0] : null;
  if (!first || !p.query) return null;
  return (
    <div>
      <h3 className="font-semibold text-slate-900">{first.origin.name} → {first.destination.name}</h3>
      <p className="text-sm text-slate-600">{queryText(p.query)}</p>
      {p.departedCount > 0 && p.departedMode !== "warn" && (
        <p className="mt-3 text-sm text-slate-700">
          {p.allDeparted ? "Alle Verbindungen" : `${p.departedCount} Verbindungen`} sind schon
          abgefahren{p.departedMode === "hide" && !p.allDeparted ? " und ausgeblendet" : ""}.{" "}
          <button onClick={p.searchFromNow} className="font-medium text-indigo-700 underline">
            Ab jetzt suchen
          </button>
        </p>
      )}
      <div className="mt-3 divide-y divide-slate-200 rounded-md border border-slate-200 bg-white empty:hidden">
        {p.journeys.map((j) => (
          <label key={j.id} className={`flex cursor-pointer gap-4 p-4 ${
            p.chosenId === j.id ? "bg-indigo-50" : ""}`}>
            <input type="radio" name="journey-a" checked={p.chosenId === j.id}
              onChange={() => p.choose(j.id)} />
            <span className={`flex-1 ${departed(j) ? "text-slate-500" : "text-slate-900"}`}>
              <span className="flex flex-wrap justify-between gap-x-4">
                <strong>{time(j.departure_time)} – {time(j.arrival_time)}</strong>
                <span>{duration(j)}, {changes(j)}</span>
              </span>
              <span className="block text-sm text-slate-600">
                {trains(j)}{departed(j) && " · schon abgefahren"}
              </span>
            </span>
          </label>
        ))}
      </div>
      {p.journeys.length > 0 && (
        <div className="sticky bottom-0 -mx-4 mt-4 border-t border-slate-200 bg-slate-50 p-4 md:mx-0 md:px-0">
          {p.saving === "failed" && (
            <p className="mb-2 text-red-700">Speichern hat nicht geklappt. Versuche es noch einmal.</p>
          )}
          <button disabled={!p.chosen || p.saving === "loading"} onClick={() => p.save(() => {})}
            className={`${primary} w-full sm:w-auto`}>
            {p.saving === "loading" ? "Wird gespeichert…"
              : p.chosen ? `Fahrt um ${time(p.chosen.departure_time)} Uhr speichern`
                : "Wähle eine Verbindung"}
          </button>
        </div>
      )}
    </div>
  );
}

function TripView({ p, close }: { p: Planner; close: () => void }) {
  const trip = p.selected!;
  return (
    <div>
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="text-xl font-semibold text-slate-900">{trip.origin} → {trip.destination}</h2>
          <p className="text-slate-600">{day(trip.travel_date)}</p>
        </div>
        {p.deleteId !== trip.id && (
          <button onClick={() => p.askDelete(trip.id)} className={quiet}>Fahrt löschen</button>
        )}
      </div>
      {p.deleteId === trip.id && (
        <div className="mt-4 rounded-md border border-red-300 bg-red-50 p-4">
          <p className="text-red-900">
            {p.deleting === "failed" ? "Löschen hat nicht geklappt. Noch einmal versuchen?"
              : "Diese Fahrt endgültig löschen?"}
          </p>
          <div className="mt-3 flex gap-3">
            <button disabled={p.deleting === "loading"} onClick={() => p.confirmDelete(close)}
              className="rounded-md bg-red-700 px-4 py-2 font-medium text-white">
              {p.deleting === "loading" ? "Wird gelöscht…" : "Löschen"}
            </button>
            <button onClick={() => p.askDelete(null)} className={quiet}>Behalten</button>
          </div>
        </div>
      )}
      <ul className="my-6 space-y-1 text-slate-700">
        {trip.journeys.map((j) => (
          <li key={j.id}>
            <strong>{time(j.departure_time)} – {time(j.arrival_time)}</strong> · {changes(j)} · {trains(j)}
          </li>
        ))}
        {trip.journeys.length === 0 && <li>Zu dieser Fahrt ist keine Verbindung gespeichert.</li>}
      </ul>
      <EncounterPanel encounters={p.encounters} loading={p.encountersLoad === "loading"}
        error={p.encountersLoad === "failed" ? "Dienst antwortet nicht" : null} trip={trip} />
    </div>
  );
}
