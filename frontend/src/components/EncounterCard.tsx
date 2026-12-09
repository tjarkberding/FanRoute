import type { Encounter, Leg, Trip } from "../types";
import { legSignature } from "../legSignature";

interface EncounterCardProps {
  encounter: Encounter;
  trip: Trip | null;
}

function formatTime(isoString: string): string {
  return new Date(isoString).toLocaleTimeString("de-DE", {
    hour: "2-digit",
    minute: "2-digit",
  });
}

function LegDisplay({ leg, shared }: { leg: Leg; shared: boolean }) {
  return (
    <div className={`rounded-md p-3 ${shared ? "bg-indigo-50 ring-1 ring-indigo-200" : "bg-slate-50"}`}>
      <div className="flex items-center justify-between">
        <span className="font-medium text-slate-800">
          {leg.train_type} {leg.train_number}
        </span>
        {shared && <span className="text-xs text-indigo-700">Gemeinsame Strecke</span>}
      </div>
      <div className="mt-2 flex items-center justify-between text-sm">
        <div className="text-slate-700">
          <div className="font-medium">{leg.origin.name}</div>
          <div className="text-slate-500">{formatTime(leg.departure_time)}</div>
        </div>
        <div className="px-4 text-slate-400">→</div>
        <div className="text-right text-slate-700">
          <div className="font-medium">{leg.destination.name}</div>
          <div className="text-slate-500">{formatTime(leg.arrival_time)}</div>
        </div>
      </div>
    </div>
  );
}

export default function EncounterCard({ encounter, trip }: EncounterCardProps) {
  const { other_trip, legs, journey_ids, fan_options, coverage } = encounter;
  const teamLabel = other_trip.team_name ? `Fans von ${other_trip.team_name}` : "Andere Fans";
  const chronologicalOptions = [...fan_options].sort(
    (first, second) =>
      new Date(first.departure_time).getTime() -
        new Date(second.departure_time).getTime() ||
      first.id - second.id,
  );
  const includedTimes = chronologicalOptions
    .filter((option) => option.includes_stretch)
    .map((option) => formatTime(option.departure_time));
  const distinctJourneys = new Set(
    trip?.journeys
      .filter((journey) => journey.legs.length > 0)
      .map((journey) => JSON.stringify(journey.legs.map(legSignature)))
  );
  const matchingTimes = trip?.journeys
    .filter((journey) => journey.legs.length > 0 && journey_ids.includes(journey.id))
    .sort(
      (first, second) =>
        new Date(first.departure_time).getTime() -
          new Date(second.departure_time).getTime() ||
        first.id - second.id,
    )
    .map((journey) => formatTime(journey.departure_time)) ?? [];
  const stretch = legs.map(legSignature);

  return (
    <div className="rounded-lg border border-slate-200 bg-white p-4 shadow-sm">
      <div className="mb-3 flex items-center justify-between">
        <h3 className="font-semibold text-slate-900">{teamLabel}</h3>
        <span className="rounded-full bg-rose-100 px-2.5 py-0.5 text-xs font-medium text-rose-700">
          AWAY
        </span>
      </div>

      <div className="text-sm text-slate-600">
        {other_trip.origin} → {other_trip.destination}
      </div>
      <p className="mt-3 text-sm text-slate-700">
        {coverage.included} von {coverage.total} Fan-Reiseoptionen enthalten diese Strecke
        {includedTimes.length > 0 && ` (Abfahrt: ${includedTimes.join(", ")} Uhr)`}.
      </p>
      {distinctJourneys.size > 1 && matchingTimes.length > 0 && (
        <p className="mt-1 text-sm text-slate-700">
          Deine passenden Reiseoptionen: Abfahrt {matchingTimes.join(", ")} Uhr
        </p>
      )}

      <div className="mt-4 space-y-3">
        {legs.map((leg, index) => (
          <LegDisplay key={`${legSignature(leg)}-${index}`} leg={leg} shared />
        ))}
      </div>

      <details className="mt-4 text-sm">
        <summary className="cursor-pointer font-medium text-indigo-700">
          Verbindungen der Fans anzeigen
        </summary>
        <div className="mt-3 space-y-4">
          {chronologicalOptions.map((option) => {
            const optionSignatures = option.legs.map(legSignature);
            const start = option.includes_stretch && stretch.length > 0
              ? optionSignatures.findIndex((_, index) =>
                  stretch.every((signature, offset) => optionSignatures[index + offset] === signature)
                )
              : -1;
            return (
              <div key={option.id}>
                <p className="mb-2 font-medium text-slate-700">
                  Abfahrt {formatTime(option.departure_time)} Uhr
                  {option.includes_stretch ? " · Enthält die gemeinsame Strecke" : " · Ohne gemeinsame Strecke"}
                </p>
                <div className="space-y-2">
                  {option.legs.map((leg, index) => (
                    <LegDisplay
                      key={leg.id}
                      leg={leg}
                      shared={start >= 0 && index >= start && index < start + stretch.length}
                    />
                  ))}
                </div>
              </div>
            );
          })}
        </div>
      </details>
    </div>
  );
}
