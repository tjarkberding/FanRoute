import type { Trip } from "../types";

interface TripSelectorProps {
  trips: Trip[];
  loading: boolean;
  error: string | null;
  selectedTripId: number | null;
  onSelect: (tripId: number) => void;
  onDelete: (tripId: number, button: HTMLButtonElement) => void;
  deleting: boolean;
}

export default function TripSelector({
  trips,
  loading,
  error,
  selectedTripId,
  onSelect,
  onDelete,
  deleting,
}: TripSelectorProps) {
  if (loading) {
    return <p className="p-4 text-slate-600">Fahrten werden geladen…</p>;
  }

  const errorMessage = error && (
    <div className="rounded-lg border border-red-200 bg-red-50 p-4 text-red-800">
      Fehler beim Laden der Fahrten: {error}
    </div>
  );

  // Trips saved after a failed load are still listed below the message.
  if (errorMessage && trips.length === 0) {
    return errorMessage;
  }

  if (trips.length === 0) {
    return (
      <div className="rounded-lg border border-amber-200 bg-amber-50 p-4 text-amber-800">
        <p>Du hast noch keine Fahrten.</p>
        <a className="mt-2 inline-block font-medium underline" href="#journey-search">
          Suche nach einer Verbindung
        </a>
      </div>
    );
  }

  return (
    <div className="space-y-3">
      {errorMessage}
      <h2 tabIndex={-1} className="text-lg font-semibold text-slate-800">Deine Fahrt</h2>
      <div className="grid gap-3">
        {trips.map((trip) => {
          const isSelected = selectedTripId === trip.id;
          return (
            <div
              key={trip.id}
              className={`flex items-stretch rounded-lg border transition shadow-sm hover:shadow-md ${
                isSelected
                  ? "border-indigo-500 bg-indigo-50 ring-1 ring-indigo-500"
                  : "border-slate-200 bg-white hover:border-indigo-300"
              }`}
            >
              <button
                type="button"
                aria-pressed={isSelected}
                onClick={() => onSelect(trip.id)}
                className="min-w-0 flex-1 p-4 text-left"
              >
                <div className="flex items-center justify-between">
                  <span className="font-medium text-slate-900">
                    {trip.origin} → {trip.destination}
                  </span>
                  <span className="shrink-0 pl-2 text-sm text-slate-500">{trip.travel_date}</span>
                </div>
                <div className="mt-1 text-sm text-slate-600">
                  {trip.journeys.length} Reiseoption
                  {trip.journeys.length !== 1 ? "en" : ""}
                </div>
              </button>
              <button
                type="button"
                aria-label={`Fahrt ${trip.origin} nach ${trip.destination} löschen`}
                onClick={(event) => onDelete(trip.id, event.currentTarget)}
                disabled={deleting}
                className="shrink-0 border-l border-slate-200 px-3 font-medium text-red-700 hover:bg-red-50 disabled:opacity-50"
              >
                Löschen
              </button>
            </div>
          );
        })}
      </div>
    </div>
  );
}
