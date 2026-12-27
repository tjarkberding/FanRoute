import { formatDay, formatTime } from "../germanTime";
import { legSignature, stretchStart } from "../legSignature";
import type { Encounter, Journey, Trip } from "../types";
import EncounterDetails from "./EncounterDetails";

function Timetable({ journey, encounters }: { journey: Journey; encounters: Encounter[] }) {
  const encountersWithStart = encounters.map((encounter) => ({
    encounter,
    start: stretchStart(journey.legs, encounter.legs),
  }));

  return (
    <ol aria-label="Fahrplan">
      {journey.legs.map((leg, index) => (
        <li key={leg.id} className="grid grid-cols-[3.5rem_minmax(0,1fr)] gap-x-4">
          <span className="font-medium tabular-nums text-slate-900">
            {formatTime(leg.departure_time)}
          </span>
          <span className="font-medium text-slate-900">{leg.origin.name}</span>
          <div className="col-start-2 my-1 border-l-4 border-indigo-400 py-2 pl-4">
            <p className="text-sm text-slate-600">
              {leg.train_type} {leg.train_number}
            </p>
            {encountersWithStart
              .filter(({ start }) => start === index)
              .map(({ encounter }) => (
                <EncounterDetails
                  key={JSON.stringify([encounter.other_trip.id, encounter.legs.map(legSignature)])}
                  encounter={encounter}
                />
              ))}
          </div>
          <span className="mb-3 tabular-nums text-slate-600">{formatTime(leg.arrival_time)}</span>
          <span className="mb-3 text-slate-600">{leg.destination.name}</span>
        </li>
      ))}
    </ol>
  );
}

interface TripDetailsProps {
  trip: Trip | null;
  encounters: Encounter[] | null;
  loading: boolean;
  error: string | null;
  tripToDelete: Trip | null;
  deleteError: string | null;
  deleting: boolean;
  onDeleteConfirm: () => void;
  onDeleteCancel: () => void;
}

function encounterSummary(encounters: Encounter[]): string {
  if (encounters.length === 0) return "Keine Begegnungen für diese Fahrt gefunden.";
  const noun = encounters.length === 1 ? "Begegnung" : "Begegnungen";
  return `${encounters.length} mögliche ${noun}:`;
}

export default function TripDetails({
  trip,
  encounters,
  loading,
  error,
  tripToDelete,
  deleteError,
  deleting,
  onDeleteConfirm,
  onDeleteCancel,
}: TripDetailsProps) {
  return (
    <div className="space-y-6">
      {trip ? (
        <section>
          <h2 className="text-xl font-semibold text-slate-900">
            {trip.origin} → {trip.destination}
          </h2>
          {/* Noon UTC is the same day in Germany. */}
          <p className="text-slate-600">{formatDay(`${trip.travel_date}T12:00:00Z`)}</p>
          {error ? (
            <p role="alert" className="mt-4 rounded-md bg-red-50 p-3 text-red-800">
              Fehler beim Laden: {error}
            </p>
          ) : (
            <p role="status" className="mt-4 text-sm text-slate-700">
              {loading && "Suche Begegnungen…"}
              {encounters && encounterSummary(encounters)}
            </p>
          )}
          {trip.journeys.length === 0 && (
            <p className="mt-4 text-slate-600">Zu dieser Fahrt ist keine Verbindung gespeichert.</p>
          )}
          {trip.journeys.map((journey, index) => (
            <div key={journey.id} className="mt-4">
              {trip.journeys.length > 1 && (
                <h3 className="mb-2 text-sm font-medium text-slate-600">Reiseoption {index + 1}</h3>
              )}
              <Timetable journey={journey} encounters={encounters ?? []} />
            </div>
          ))}
        </section>
      ) : (
        <div className="rounded-lg border border-slate-200 bg-white p-8 text-center text-slate-500">
          Wähle eine Fahrt aus, um mögliche Begegnungen zu sehen.
        </div>
      )}

      {tripToDelete && (
        <section className="rounded-lg border border-red-200 bg-white p-4">
          <h2 className="font-semibold text-slate-900">
            Fahrt {tripToDelete.origin} nach {tripToDelete.destination} löschen?
          </h2>
          <p className="mt-1 text-sm text-slate-600">
            Diese Fahrt wird dauerhaft aus deiner Liste entfernt.
          </p>
          {deleteError && (
            <p role="alert" className="mt-3 rounded-md bg-red-50 p-3 text-red-800">
              {deleteError}
            </p>
          )}
          <div className="mt-4 flex gap-3">
            <button
              type="button"
              onClick={onDeleteCancel}
              disabled={deleting}
              className="rounded-md border border-slate-300 px-3 py-2 font-medium text-slate-700 disabled:opacity-50"
            >
              Abbrechen
            </button>
            <button
              type="button"
              onClick={onDeleteConfirm}
              disabled={deleting}
              className="rounded-md bg-red-700 px-3 py-2 font-medium text-white hover:bg-red-800 disabled:opacity-50"
            >
              {deleting ? "Wird gelöscht…" : "Fahrt löschen"}
            </button>
          </div>
        </section>
      )}
    </div>
  );
}
