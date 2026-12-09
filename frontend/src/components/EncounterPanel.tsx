import type { Encounter, Trip } from "../types";
import { legSignature } from "../legSignature";
import EncounterCard from "./EncounterCard";

interface EncounterPanelProps {
  encounters: Encounter[] | null;
  loading: boolean;
  error: string | null;
  trip: Trip | null;
}

export default function EncounterPanel({
  encounters,
  loading,
  error,
  trip,
}: EncounterPanelProps) {
  if (loading) {
    return (
      <div className="rounded-lg border border-slate-200 bg-white p-8 text-center text-slate-600">
        Suche Begegnungen…
      </div>
    );
  }

  if (error) {
    return (
      <div className="rounded-lg border border-red-200 bg-red-50 p-4 text-red-800">
        Fehler beim Laden: {error}
      </div>
    );
  }

  if (encounters === null || encounters === undefined) {
    return (
      <div className="rounded-lg border border-slate-200 bg-white p-8 text-center text-slate-500">
        Wähle eine Fahrt aus, um mögliche Begegnungen zu sehen.
      </div>
    );
  }

  if (encounters.length === 0) {
    return (
      <div className="rounded-lg border border-slate-200 bg-white p-8 text-center text-slate-600">
        Keine Begegnungen für diese Fahrt gefunden.
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h2 className="text-lg font-semibold text-slate-800">
          Mögliche Begegnungen
        </h2>
        <span className="rounded-full bg-indigo-100 px-2.5 py-0.5 text-sm font-medium text-indigo-700">
          {encounters.length}
        </span>
      </div>

      <div className="grid gap-4">
        {encounters.map((encounter) => (
          <EncounterCard
            key={JSON.stringify([encounter.other_trip.id, encounter.legs.map(legSignature)])}
            encounter={encounter}
            trip={trip}
          />
        ))}
      </div>
    </div>
  );
}
