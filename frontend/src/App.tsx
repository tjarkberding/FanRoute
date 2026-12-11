import { useCallback, useEffect, useState } from "react";
import { getEncounters, getUserTrips } from "./api/client";
import EncounterPanel from "./components/EncounterPanel";
import TripSelector from "./components/TripSelector";
import type { Encounter, Trip } from "./types";

function App() {
  const [trips, setTrips] = useState<Trip[]>([]);
  const [tripsLoading, setTripsLoading] = useState(true);
  const [tripsError, setTripsError] = useState<string | null>(null);
  const [selectedTripId, setSelectedTripId] = useState<number | null>(null);
  const [encounters, setEncounters] = useState<Encounter[] | null>(null);
  const [encountersLoading, setEncountersLoading] = useState(false);
  const [encountersError, setEncountersError] = useState<string | null>(null);

  useEffect(() => {
    getUserTrips()
      .then((data) => {
        setTrips(data);
        setTripsLoading(false);
      })
      .catch((error) => {
        setTripsError(error instanceof Error ? error.message : String(error));
        setTripsLoading(false);
      });
  }, []);

  const loadEncounters = useCallback(async (tripId: number) => {
    setSelectedTripId(tripId);
    setEncountersLoading(true);
    setEncountersError(null);
    setEncounters(null);

    try {
      const data = await getEncounters(tripId);
      setEncounters(data);
    } catch (error) {
      setEncountersError(
        error instanceof Error ? error.message : String(error)
      );
    } finally {
      setEncountersLoading(false);
    }
  }, []);

  if (tripsLoading) {
    return (
      <div className="flex min-h-screen items-center justify-center text-slate-600">
        Fahrten werden geladen…
      </div>
    );
  }

  if (tripsError) {
    return (
      <div className="flex min-h-screen items-center justify-center px-4">
        <div className="rounded-lg border border-red-200 bg-red-50 p-6 text-red-800">
          Fehler beim Laden der Fahrten: {tripsError}
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-slate-50">
      <header className="border-b border-slate-200 bg-white shadow-sm">
        <div className="mx-auto max-w-5xl px-4 py-6">
          <h1 className="text-2xl font-bold text-slate-900">FanRoute</h1>
          <p className="mt-1 text-slate-600">
            Plane deine Auswärtsfahrt und entdecke mögliche Begegnungen.
          </p>
        </div>
      </header>

      <main className="mx-auto max-w-5xl px-4 py-8">
        <div className="grid gap-8 md:grid-cols-3">
          <div className="md:col-span-1">
            <TripSelector
              trips={trips}
              selectedTripId={selectedTripId}
              onSelect={loadEncounters}
            />
          </div>

          <div className="md:col-span-2">
            <EncounterPanel
              encounters={encounters}
              loading={encountersLoading}
              error={encountersError}
              trip={trips.find((trip) => trip.id === selectedTripId) ?? null}
            />
          </div>
        </div>
      </main>

      <footer className="border-t border-slate-200 bg-white">
        <div className="mx-auto max-w-5xl px-4 py-4 text-sm text-slate-500">
          Fahrplandaten:{" "}
          <a
            href="https://transitous.org/sources/"
            target="_blank"
            rel="noopener noreferrer"
            className="underline hover:text-slate-700"
          >
            Transitous
          </a>
          {" · Kartendaten © "}
          <a
            href="https://www.openstreetmap.org/copyright"
            target="_blank"
            rel="noopener noreferrer"
            className="underline hover:text-slate-700"
          >
            OpenStreetMap-Mitwirkende
          </a>
        </div>
      </footer>
    </div>
  );
}

export default App;
