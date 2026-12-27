import { useState } from "react";
import { formatDay, formatTime } from "../germanTime";
import type { Journey } from "../types";
import { SAVE_FAILED_MESSAGE, type SaveState } from "../useSaveTrip";
import LegDisplay from "./LegDisplay";

function formatDuration(journey: Journey): string {
  const minutes = Math.round(
    (new Date(journey.arrival_time).getTime() -
      new Date(journey.departure_time).getTime()) /
      60_000,
  );
  const hours = Math.floor(minutes / 60);
  const remainingMinutes = minutes % 60;
  if (hours && remainingMinutes) return `${hours} Std. ${remainingMinutes} Min.`;
  if (hours) return `${hours} Std.`;
  return `${remainingMinutes} Min.`;
}

function trainLabel(journey: Journey): string {
  return (
    journey.legs
      .map((leg) => `${leg.train_type} ${leg.train_number}`.trim())
      .filter(Boolean)
      .join(", ") || "Keine Angaben"
  );
}

function TimeCell({ value }: { value: string }) {
  return (
    <td className="px-2 pb-3 md:px-4">
      <div className="font-medium">{formatTime(value)}</div>
      <div className="text-xs">{formatDay(value)}</div>
    </td>
  );
}

interface JourneyResultsProps {
  journeys: Journey[];
  onSearchFromNow: () => void;
  saveState: SaveState;
  onSave: (journeyId: number) => void;
  onChoose: () => void;
}

export default function JourneyResults({
  journeys,
  onSearchFromNow,
  saveState,
  onSave,
  onChoose,
}: JourneyResultsProps) {
  const [chosenId, setChosenId] = useState<number | null>(null);
  const saving = saveState.status === "saving";
  const [now] = useState(() => Date.now());

  const hasDeparted = (journey: Journey) =>
    new Date(journey.departure_time).getTime() < now;
  const departedCount = journeys.filter(hasDeparted).length;

  return (
    <section className="overflow-hidden rounded-lg border border-slate-200 bg-white shadow-sm">
      <div className="border-b border-slate-200 px-4 py-3">
        <h2 className="font-semibold text-slate-900">Gefundene Verbindungen</h2>
      </div>
      {departedCount > 0 && (
        <div className="flex flex-wrap items-center gap-3 border-b border-slate-200 bg-amber-50 px-4 py-3 text-sm text-amber-900">
          <span>
            {departedCount}{" "}
            {departedCount === 1 ? "Verbindung ist" : "Verbindungen sind"} schon
            abgefahren.
          </span>
          <button
            type="button"
            onClick={onSearchFromNow}
            className="font-semibold underline"
          >
            Ab jetzt suchen
          </button>
        </div>
      )}
      <table className="w-full border-collapse text-left text-sm">
        <thead className="bg-slate-50 text-xs text-slate-600 md:text-sm">
          <tr>
            {["Abfahrt", "Ankunft", "Dauer", "Umstiege", "Züge"].map((heading) => (
              <th key={heading} scope="col" className="px-2 py-3 font-medium md:px-4">
                {heading}
              </th>
            ))}
          </tr>
        </thead>
        {journeys.map((journey) => {
          const chosen = chosenId === journey.id;
          const departed = hasDeparted(journey);
          return (
            <tbody
              key={journey.id}
              className={`border-t border-slate-200 align-top ${
                departed ? "text-slate-500" : "text-slate-700"
              }`}
            >
              <tr>
                <th scope="rowgroup" colSpan={5} className="px-2 pt-3 pb-1 font-medium md:px-4">
                  <button
                    type="button"
                    aria-expanded={chosen}
                    disabled={saving}
                    onClick={() => {
                      setChosenId(chosen ? null : journey.id);
                      onChoose();
                    }}
                    className={`text-left hover:text-indigo-700 ${
                      departed ? "" : "text-slate-900"
                    }`}
                  >
                    {journey.origin.name} → {journey.destination.name}
                    {departed && (
                      <span className="ml-2 text-xs font-normal">schon abgefahren</span>
                    )}
                  </button>
                </th>
              </tr>
              <tr>
                <TimeCell value={journey.departure_time} />
                <TimeCell value={journey.arrival_time} />
                <td className="px-2 pb-3 md:px-4">{formatDuration(journey)}</td>
                <td className="px-2 pb-3 md:px-4">{Math.max(0, journey.legs.length - 1)}</td>
                <td className="px-2 pb-3 md:px-4">{trainLabel(journey)}</td>
              </tr>
              {chosen && (
                <tr>
                  <td colSpan={5} className="space-y-2 px-2 pb-3 md:px-4">
                    {journey.legs.map((leg) => (
                      <LegDisplay key={leg.id} leg={leg} />
                    ))}
                    {saveState.status === "failed" &&
                      !saveState.navigatedAway &&
                      saveState.journeyId === journey.id && (
                      <p role="alert" className="rounded-md bg-red-50 p-3 text-red-800">
                        {SAVE_FAILED_MESSAGE}
                      </p>
                    )}
                    <button
                      type="button"
                      disabled={saving}
                      onClick={() => onSave(journey.id)}
                      className="w-full rounded-md bg-indigo-600 px-4 py-2 font-medium text-white hover:bg-indigo-700 disabled:cursor-wait disabled:opacity-70 md:w-auto"
                    >
                      {saving ? "Wird gespeichert…" : "Als Fahrt speichern"}
                    </button>
                  </td>
                </tr>
              )}
            </tbody>
          );
        })}
      </table>
    </section>
  );
}
