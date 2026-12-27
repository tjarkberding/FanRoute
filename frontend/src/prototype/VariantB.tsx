// PROTOTYPE, throwaway. B: one scrolling page. Search bar on top, departure board, Trip tabs,
// Encounters. Choosing a Journey opens its row, and the save button sits inside that row.
import { useEffect, useRef } from "react";
import EncounterCard from "../components/EncounterCard";
import { NOW_TIME, TODAY, changes, day, departed, duration, queryText, time, trains } from "./model";
import { searchMessage, type Planner } from "./usePlanner";

const field = "block w-full bg-transparent text-base font-medium text-slate-900 outline-none";
const cell = "px-4 py-2 text-xs text-slate-500 focus-within:ring-2 focus-within:ring-indigo-400";

export default function VariantB({ p }: { p: Planner }) {
  const tripsRef = useRef<HTMLElement>(null);
  const message = searchMessage(p.search);
  const bad = p.search.kind === "unknown" ? p.search.field : null;
  return (
    <main>
      <form className="bg-slate-800 px-4 py-6" onSubmit={(e) => { e.preventDefault(); p.runSearch(); }}>
        <div className="mx-auto max-w-6xl">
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
          <div className="grid grid-cols-2 gap-px overflow-hidden rounded-lg md:grid-cols-[2fr_2fr_1fr_1fr_auto]">
            {(["origin", "destination"] as const).map((name) => (
              <label key={name} className={`${cell} col-span-2 md:col-span-1 ${
                bad === name ? "bg-red-100" : "bg-white"}`}>
                {name === "origin" ? "Von" : "Nach"}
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
              className="col-span-2 bg-indigo-500 px-8 py-3 font-semibold text-white hover:bg-indigo-400 md:col-span-1">
              {p.search.kind === "loading" ? "Sucht…" : "Suchen"}
            </button>
          </div>
          {p.tight && (
            <p className="mt-3 text-sm text-amber-200">
              Es ist schon {NOW_TIME} Uhr. Bis {p.form.time} Uhr kommst du kaum noch an.{" "}
              <button type="button" onClick={p.searchFromNow} className="font-medium underline">
                Lieber ab jetzt suchen
              </button>
            </p>
          )}
          {message && (
            <p role="alert" className="mt-3 rounded-md bg-white p-3 text-slate-800">
              <strong>{message.title}.</strong> {message.text}
            </p>
          )}
        </div>
      </form>

      <div className="mx-auto max-w-6xl px-4">
        {p.search.kind === "loading" && (
          <p className="border-b border-slate-200 py-10 text-center text-slate-600">
            Verbindungen werden gesucht…
          </p>
        )}
        {p.query && <Board p={p} onSaved={() =>
          setTimeout(() => tripsRef.current?.scrollIntoView({ behavior: "smooth" }), 50)} />}

        <section ref={tripsRef} className="py-8">
          <h2 className="mb-3 text-lg font-semibold text-slate-900">Deine Fahrten</h2>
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
          <div className="flex gap-1 overflow-x-auto border-b border-slate-300">
            {p.trips.map((trip) => (
              <button key={trip.id} onClick={() => p.select(trip)}
                aria-pressed={trip.id === p.selectedId}
                className={`shrink-0 border-b-4 px-4 py-2 text-left ${trip.id === p.selectedId
                  ? "border-indigo-600 bg-white" : "border-transparent hover:bg-slate-100"}`}>
                <span className="block text-xs text-slate-500">{day(trip.travel_date)}</span>
                <span className="block font-medium text-slate-900">
                  {trip.origin.replace(" Hbf", "")} → {trip.destination.replace(" Hbf", "")}
                </span>
              </button>
            ))}
          </div>
          <Meetings p={p} />
        </section>
      </div>
      {p.deleteId !== null && <DeleteDialog p={p} />}
    </main>
  );
}

export function Board({ p, onSaved }: { p: Planner; onSaved: () => void }) {
  const first = p.search.kind === "results" ? p.search.journeys[0] : null;
  if (!first || !p.query) return null;
  const columns = "md:grid-cols-[5rem_5rem_7rem_7rem_1fr_auto]";
  return (
    <section className="border-b border-slate-200 py-8">
      <div className="flex justify-between gap-4">
        <div>
          <h2 className="text-lg font-semibold text-slate-900">
            {first.origin.name} → {first.destination.name}
          </h2>
          <p className="text-sm text-slate-600">{queryText(p.query)}</p>
        </div>
        <button onClick={p.clearSearch} className="self-start text-sm text-slate-600 underline">
          Schließen
        </button>
      </div>
      {p.departedCount > 0 && p.departedMode !== "warn" && (
        <p className="mt-3 text-slate-700">
          {p.allDeparted ? "Alle Verbindungen" : `${p.departedCount} Verbindungen`} sind schon
          abgefahren{p.departedMode === "hide" && !p.allDeparted ? " und ausgeblendet" : ""}.{" "}
          <button onClick={p.searchFromNow} className="font-medium text-indigo-700 underline">
            Ab jetzt suchen
          </button>
        </p>
      )}
      {p.journeys.length > 0 && (
        <div className={`mt-4 hidden gap-4 px-3 text-sm text-slate-500 md:grid ${columns}`}>
          <span>Ab</span><span>An</span><span>Dauer</span><span>Umstiege</span><span>Züge</span>
        </div>
      )}
      {p.journeys.map((j) => {
        const isOpen = p.chosenId === j.id;
        return (
          <div key={j.id} className={`border-t border-slate-200 ${isOpen ? "bg-white" : ""}`}>
            <button onClick={() => p.choose(isOpen ? null : j.id)} aria-expanded={isOpen}
              className={`grid w-full grid-cols-[4rem_4rem_1fr_auto] items-baseline gap-x-4 px-3 py-3 text-left tabular-nums hover:bg-white ${columns} ${
                departed(j) ? "text-slate-400" : "text-slate-900"}`}>
              <strong className="text-lg">{time(j.departure_time)}</strong>
              <strong className="text-lg">{time(j.arrival_time)}</strong>
              <span>{duration(j)}</span>
              <span className="text-right text-sm md:text-left md:text-base">{changes(j)}</span>
              <span className="col-span-3 text-sm text-slate-600 md:col-span-1">
                {trains(j)}{departed(j) && " · schon abgefahren"}
              </span>
              <span className="text-right text-sm text-indigo-700">{isOpen ? "Zuklappen" : "Wählen"}</span>
            </button>
            {isOpen && (
              <div className="px-3 pb-5">
                <ol className="mb-4 space-y-2 border-l-2 border-indigo-300 pl-4 text-sm text-slate-700">
                  {j.legs.map((leg) => (
                    <li key={leg.id}>
                      <strong>{leg.train_type} {leg.train_number}</strong>{" "}
                      {time(leg.departure_time)} {leg.origin.name} → {time(leg.arrival_time)} {leg.destination.name}
                    </li>
                  ))}
                </ol>
                {p.saving === "failed" && (
                  <p className="mb-2 text-red-700">Speichern hat nicht geklappt. Versuche es noch einmal.</p>
                )}
                <button disabled={p.saving === "loading"} onClick={() => p.save(onSaved)}
                  className="w-full rounded-md bg-indigo-600 px-5 py-2 font-medium text-white disabled:opacity-50 md:w-auto">
                  {p.saving === "loading" ? "Wird gespeichert…" : "Als Fahrt speichern"}
                </button>
              </div>
            )}
          </div>
        );
      })}
    </section>
  );
}

function Meetings({ p }: { p: Planner }) {
  const trip = p.selected;
  if (!trip) {
    return p.trips.length > 0
      ? <p className="py-8 text-slate-600">Wähle eine Fahrt, um mögliche Begegnungen zu sehen.</p>
      : null;
  }
  return (
    <div className="py-5">
      <div className="mb-5 flex flex-wrap items-baseline justify-between gap-2 text-slate-700">
        <div>
          {trip.journeys.map((j) => (
            <p key={j.id}>{time(j.departure_time)} – {time(j.arrival_time)} · {trains(j)}</p>
          ))}
          {trip.journeys.length === 0 && <p>Zu dieser Fahrt ist keine Verbindung gespeichert.</p>}
        </div>
        <button onClick={() => p.askDelete(trip.id)} className="text-sm text-red-700 underline">
          Fahrt löschen
        </button>
      </div>
      {p.encountersLoad === "loading" && <p className="text-slate-600">Suche Begegnungen…</p>}
      {p.encountersLoad === "failed" && (
        <p className="text-red-800">Begegnungen konnten nicht geladen werden.{" "}
          <button onClick={() => p.select(trip)} className="underline">Erneut versuchen</button></p>
      )}
      {p.encounters?.length === 0 && (
        <p className="text-slate-600">Auf dieser Fahrt triffst du voraussichtlich keine anderen Fans.</p>
      )}
      {p.encounters && p.encounters.length > 0 && (
        <>
          <h3 className="mb-3 font-semibold text-slate-900">
            {p.encounters.length} mögliche Begegnung{p.encounters.length > 1 ? "en" : ""}
          </h3>
          <div className="grid items-start gap-4 md:grid-cols-2">
            {p.encounters.map((e) => <EncounterCard key={e.other_trip.id} encounter={e} trip={trip} />)}
          </div>
        </>
      )}
    </div>
  );
}

function DeleteDialog({ p }: { p: Planner }) {
  const ref = useRef<HTMLDialogElement>(null);
  const trip = p.trips.find((t) => t.id === p.deleteId);
  useEffect(() => { if (!ref.current?.open) ref.current?.showModal(); }, []);
  return (
    <dialog ref={ref} onClose={() => p.askDelete(null)}
      className="m-auto w-[min(24rem,90vw)] rounded-lg p-6 backdrop:bg-slate-900/50">
      <h2 className="text-lg font-semibold text-slate-900">Fahrt löschen?</h2>
      <p className="mt-2 text-slate-600">
        {trip?.origin} → {trip?.destination}, {trip && day(trip.travel_date)}
      </p>
      {p.deleting === "failed" && (
        <p className="mt-3 text-red-700">Löschen hat nicht geklappt. Versuche es noch einmal.</p>
      )}
      <div className="mt-5 flex justify-end gap-3">
        <button onClick={() => p.askDelete(null)} className="rounded-md px-4 py-2 text-slate-700">Behalten</button>
        <button disabled={p.deleting === "loading"} onClick={() => p.confirmDelete()}
          className="rounded-md bg-red-700 px-4 py-2 font-medium text-white">
          {p.deleting === "loading" ? "Wird gelöscht…" : "Löschen"}
        </button>
      </div>
    </dialog>
  );
}
