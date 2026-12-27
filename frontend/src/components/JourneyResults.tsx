import { Fragment, useState } from "react";
import type { Journey } from "../types";

function formatGermanTime(value: string): string {
  return `${new Date(value).toLocaleString("de-DE", {
    timeZone: "Europe/Berlin",
    weekday: "short",
    day: "2-digit",
    month: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  })} Uhr`;
}

function formatDuration(journey: Journey): string {
  const minutes = Math.max(
    0,
    Math.round(
      (new Date(journey.arrival_time).getTime() -
        new Date(journey.departure_time).getTime()) /
        60_000,
    ),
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

interface JourneyResultsProps {
  journeys: Journey[];
  onSearchFromNow: () => void;
}

export default function JourneyResults({
  journeys,
  onSearchFromNow,
}: JourneyResultsProps) {
  const [expandedId, setExpandedId] = useState<number | null>(null);
  const [now] = useState(() => Date.now());

  if (journeys.length === 0) return null;

  const departedCount = journeys.filter(
    (journey) => new Date(journey.departure_time).getTime() < now,
  ).length;

  return (
    <section className="overflow-hidden rounded-lg border border-slate-200 bg-white shadow-sm">
      <div className="border-b border-slate-200 px-4 py-3">
        <h2 className="font-semibold text-slate-900">Gefundene Journeys</h2>
      </div>
      {departedCount > 0 && (
        <div className="flex flex-wrap items-center gap-3 border-b border-slate-200 bg-amber-50 px-4 py-3 text-sm text-amber-900">
          <span>
            {departedCount}{" "}
            {departedCount === 1 ? "Journey ist" : "Journeys sind"} bereits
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
      <div className="overflow-x-auto">
        <table className="w-full min-w-[760px] border-collapse text-left text-sm">
          <thead className="bg-slate-50 text-slate-600">
            <tr>
              <th className="px-4 py-3 font-medium">Journey</th>
              <th className="px-4 py-3 font-medium">Abfahrt</th>
              <th className="px-4 py-3 font-medium">Ankunft</th>
              <th className="px-4 py-3 font-medium">Dauer</th>
              <th className="px-4 py-3 font-medium">Umstiege</th>
              <th className="px-4 py-3 font-medium">Züge</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-200">
            {journeys.map((journey) => {
              const expanded = expandedId === journey.id;
              const changes = Math.max(0, journey.legs.length - 1);
              const departed =
                new Date(journey.departure_time).getTime() < now;
              return (
                <Fragment key={journey.id}>
                  <tr
                    className={`align-top ${
                      departed ? "text-slate-400" : "text-slate-700"
                    }`}
                  >
                    <td
                      className={`px-4 py-3 font-medium ${
                        departed ? "text-slate-500" : "text-slate-900"
                      }`}
                    >
                      <button
                        type="button"
                        aria-expanded={expanded}
                        onClick={() =>
                          setExpandedId(expanded ? null : journey.id)
                        }
                        className="text-left hover:text-indigo-700"
                      >
                        {journey.origin.name} → {journey.destination.name}
                        {departed && (
                          <span className="ml-2 text-xs font-normal text-slate-500">
                            schon abgefahren
                          </span>
                        )}
                      </button>
                    </td>
                    <td className="px-4 py-3">
                      {formatGermanTime(journey.departure_time)}
                    </td>
                    <td className="px-4 py-3">
                      {formatGermanTime(journey.arrival_time)}
                    </td>
                    <td className="px-4 py-3">{formatDuration(journey)}</td>
                    <td className="px-4 py-3">
                      {changes} {changes === 1 ? "Umstieg" : "Umstiege"}
                    </td>
                    <td className="px-4 py-3">{trainLabel(journey)}</td>
                  </tr>
                  {expanded && (
                    <tr className="bg-slate-50">
                      <td colSpan={6} className="px-4 py-3">
                        <div className="space-y-2">
                          {journey.legs.map((leg) => (
                            <div
                              key={leg.id}
                              className="flex flex-wrap items-center gap-x-2 text-sm text-slate-700"
                            >
                              <span className="font-medium">
                                {leg.train_type} {leg.train_number}
                              </span>
                              <span>{leg.origin.name}</span>
                              <span>{formatGermanTime(leg.departure_time)}</span>
                              <span>→</span>
                              <span>{leg.destination.name}</span>
                              <span>{formatGermanTime(leg.arrival_time)}</span>
                            </div>
                          ))}
                        </div>
                      </td>
                    </tr>
                  )}
                </Fragment>
              );
            })}
          </tbody>
        </table>
      </div>
    </section>
  );
}
