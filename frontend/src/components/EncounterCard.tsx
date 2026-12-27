import type { Encounter, Trip } from "../types";
import { formatTime } from "../germanTime";
import { legSignature } from "../legSignature";
import LegDisplay from "./LegDisplay";

interface EncounterCardProps {
  encounter: Encounter;
  trip: Trip | null;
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
