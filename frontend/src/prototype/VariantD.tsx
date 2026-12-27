// PROTOTYPE, throwaway. D: the maintainer's combination. B's search bar on top, A's Trip list on
// the left, and on the right either the Journeys found or the Trip as C's timetable.
import { useState } from "react";
import { TODAY, day, queryText } from "./model";
import { searchMessage, type Planner } from "./usePlanner";
import { Board } from "./VariantB";
import { Timetable } from "./VariantC";

const field = "block w-full bg-transparent text-base font-medium text-slate-900 outline-none";
const cell = "px-4 py-2 text-xs text-slate-500 focus-within:ring-2 focus-within:ring-indigo-400";
const quiet = "rounded-md border border-slate-300 bg-white px-4 py-2 text-slate-700";

export default function VariantD({ p }: { p: Planner }) {
  // Below lg only one of list and details is visible, and the form folds while details are open.
  const [editing, setEditing] = useState(false);
  const searching = p.search.kind === "loading" || p.search.kind === "results";
  const details = p.selected !== null || searching;
  const folded = details && !editing;
  const message = searchMessage(p.search);
  const bad = p.search.kind === "unknown" ? p.search.field : null;

  return (
    <main>
      <div className="bg-slate-800 px-4 py-4 lg:py-6">
        <div className="mx-auto max-w-6xl">
          {folded && (
            <button onClick={() => setEditing(true)}
              className="flex w-full items-center justify-between gap-3 rounded-lg bg-white px-4 py-2 text-left lg:hidden">
              <span>
                <span className="block font-medium text-slate-900">
                  {searching && !p.selected
                    ? `${p.form.origin} → ${p.form.destination}` : "Neue Fahrt suchen"}
                </span>
                {searching && !p.selected && (
                  <span className="text-sm text-slate-600">{queryText(p.form)}</span>
                )}
              </span>
              <span className="text-sm text-indigo-700 underline">
                {searching && !p.selected ? "Ändern" : "Öffnen"}
              </span>
            </button>
          )}
          <form className={folded ? "hidden lg:block" : ""}
            onSubmit={(e) => { e.preventDefault(); setEditing(false); p.deselect(); p.runSearch(); }}>
            <div className="mb-3 inline-flex rounded-md bg-slate-700 p-1 text-sm">
              {(["arrival", "departure"] as const).map((mode) => (
                <button key={mode} type="button" aria-pressed={p.form.mode === mode}
                  onClick={() => p.setForm({ mode })}
                  className={`rounded px-3 py-1 ${p.form.mode === mode
                    ? "bg-white text-slate-900" : "text-slate-200"}`}>
                  {mode === "arrival" ? "Ankunft bis" : "Abfahrt ab"}
                </button>
              ))}
            </div>
            <div className="grid grid-cols-2 gap-px overflow-hidden rounded-lg lg:grid-cols-[2fr_2fr_1fr_1fr_auto]">
              {(["origin", "destination"] as const).map((name) => (
                <label key={name} className={`${cell} col-span-2 lg:col-span-1 ${
                  bad === name ? "bg-red-100" : "bg-white"}`}>
                  {name === "origin" ? "Start" : "Ziel"}
                  <input required value={p.form[name]} placeholder="Stadt oder Bahnhof"
                    aria-invalid={bad === name} className={field}
                    onChange={(e) => p.setForm({ [name]: e.target.value })} />
                </label>
              ))}
              <label className={`${cell} bg-white`}>Datum
                <input type="date" min={TODAY} required value={p.form.date} className={field}
                  onChange={(e) => p.setForm({ date: e.target.value })} />
              </label>
              <label className={`${cell} bg-white`}>Uhrzeit
                <input type="time" required value={p.form.time} className={field}
                  onChange={(e) => p.setForm({ time: e.target.value })} />
              </label>
              <button disabled={p.search.kind === "loading"}
                className="col-span-2 bg-indigo-500 px-8 py-3 font-semibold text-white hover:bg-indigo-400 lg:col-span-1">
                {p.search.kind === "loading" ? "Sucht…" : "Suchen"}
              </button>
            </div>
          </form>
          {message && (
            <p role="alert" className="mt-3 rounded-md bg-white p-3 text-slate-800">
              <strong>{message.title}.</strong> {message.text}
            </p>
          )}
        </div>
      </div>

      <div className="mx-auto max-w-6xl lg:grid lg:min-h-[65vh] lg:grid-cols-[18rem_1fr]">
        <aside className={`p-4 lg:block lg:border-r lg:border-slate-200 lg:py-8 ${
          details ? "hidden" : ""}`}>
          <h2 className="mb-2 text-lg font-semibold text-slate-900">Deine Fahrten</h2>
          {p.tripsLoad === "loading" && <p className="text-slate-500">Fahrten werden geladen…</p>}
          {p.tripsLoad === "failed" && (
            <p className="text-red-800">Fahrten konnten nicht geladen werden.{" "}
              <button onClick={p.retryTrips} className="underline">Erneut versuchen</button></p>
          )}
          {p.tripsLoad === "idle" && p.trips.length === 0 && (
            <p className="text-slate-600">
              Noch keine Fahrt gespeichert. Gib oben Start und Ziel ein und speichere eine Verbindung.
            </p>
          )}
          <ul className="divide-y divide-slate-200">
            {p.trips.map((trip) => (
              <li key={trip.id}>
                <button onClick={() => { setEditing(false); p.select(trip); }}
                  aria-pressed={trip.id === p.selectedId}
                  className={`w-full rounded-md px-3 py-3 text-left ${
                    trip.id === p.selectedId ? "bg-indigo-100" : "hover:bg-slate-100"}`}>
                  <span className="block text-sm text-slate-500">{day(trip.travel_date)}</span>
                  <span className="block font-medium text-slate-900">
                    {trip.origin} → {trip.destination}
                  </span>
                </button>
              </li>
            ))}
          </ul>
        </aside>

        <section className={`p-4 lg:block lg:px-8 lg:py-8 ${details ? "" : "hidden"}`}>
          <button onClick={() => { setEditing(false); p.deselect(); p.clearSearch(); }}
            className="mb-4 text-indigo-700 lg:hidden">
            ← Deine Fahrten
          </button>
          {p.selected ? <TripDetails p={p} />
            : p.search.kind === "loading" ? (
              <p className="py-10 text-center text-slate-600">Verbindungen werden gesucht…</p>
            ) : p.query ? (
              <div className="-mt-8"><Board p={p} onSaved={() => scrollTo({ top: 0 })} /></div>
            ) : p.trips.length > 0 && (
              <p className="py-10 text-center text-slate-600">
                Wähle eine Fahrt, um mögliche Begegnungen zu sehen, oder suche oben eine neue.
              </p>
            )}
        </section>
      </div>
    </main>
  );
}

function TripDetails({ p }: { p: Planner }) {
  const trip = p.selected!;
  return (
    <div className="max-w-2xl">
      {p.query && (
        <button onClick={p.deselect} className="mb-4 block text-sm text-indigo-700 underline">
          Zurück zu den Suchergebnissen
        </button>
      )}
      <div className="flex items-start justify-between gap-3">
        <div>
          <h2 className="text-xl font-semibold text-slate-900">{trip.origin} → {trip.destination}</h2>
          <p className="text-slate-600">{day(trip.travel_date)}</p>
        </div>
        {p.deleteId !== trip.id && (
          <button onClick={() => p.askDelete(trip.id)}
            className="shrink-0 py-1 text-sm text-slate-600 underline">
            Fahrt löschen
          </button>
        )}
      </div>
      {p.deleteId === trip.id && (
        <div className="mt-4 rounded-md border border-red-300 bg-red-50 p-4">
          <p className="text-red-900">
            {p.deleting === "failed" ? "Löschen hat nicht geklappt. Noch einmal versuchen?"
              : "Diese Fahrt endgültig löschen?"}
          </p>
          <div className="mt-3 flex gap-3">
            <button disabled={p.deleting === "loading"} onClick={() => p.confirmDelete()}
              className="rounded-md bg-red-700 px-4 py-2 font-medium text-white">
              {p.deleting === "loading" ? "Wird gelöscht…" : "Löschen"}
            </button>
            <button onClick={() => p.askDelete(null)} className={quiet}>Behalten</button>
          </div>
        </div>
      )}
      <div className="mt-6"><Timetable p={p} trip={trip} /></div>
    </div>
  );
}
