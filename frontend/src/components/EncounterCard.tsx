import type { Encounter } from "../types";

interface EncounterCardProps {
  encounter: Encounter;
}

function formatTime(isoString: string): string {
  const date = new Date(isoString);
  return date.toLocaleTimeString("de-DE", {
    hour: "2-digit",
    minute: "2-digit",
  });
}

export default function EncounterCard({ encounter }: EncounterCardProps) {
  const { other_trip, encounter_legs } = encounter;
  const teamLabel = other_trip.team_name
    ? `${other_trip.team_name} fans`
    : "Other fans";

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

      <div className="mt-4 space-y-3">
        {encounter_legs.map((encounterLeg) => {
          const leg = encounterLeg.leg_b;
          return (
            <div
              key={encounterLeg.sequence}
              className="rounded-md bg-slate-50 p-3"
            >
              <div className="flex items-center justify-between">
                <span className="font-medium text-slate-800">
                  {leg.train_type} {leg.train_number}
                </span>
                <span className="text-xs text-slate-500">
                  Gemeinsames Segment
                </span>
              </div>
              <div className="mt-2 flex items-center justify-between text-sm">
                <div className="text-slate-700">
                  <div className="font-medium">{leg.origin.name}</div>
                  <div className="text-slate-500">
                    {formatTime(leg.departure_time)}
                  </div>
                </div>
                <div className="px-4 text-slate-400">→</div>
                <div className="text-right text-slate-700">
                  <div className="font-medium">{leg.destination.name}</div>
                  <div className="text-slate-500">
                    {formatTime(leg.arrival_time)}
                  </div>
                </div>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
