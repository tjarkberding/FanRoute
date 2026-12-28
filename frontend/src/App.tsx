import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { getEncounters, getUserTrips } from "./api/client";
import DeleteTripConfirmation from "./components/DeleteTripConfirmation";
import JourneyResults from "./components/JourneyResults";
import JourneySearch from "./components/JourneySearch";
import TripDetails from "./components/TripDetails";
import TripSelector from "./components/TripSelector";
import type { Encounter, Trip } from "./types";
import { DELETE_FAILED_MESSAGE, useDeleteTrip } from "./useDeleteTrip";
import { useJourneySearch } from "./useJourneySearch";
import { SAVE_FAILED_MESSAGE, useSaveTrip } from "./useSaveTrip";

function App() {
  const [trips, setTrips] = useState<Trip[]>([]);
  const [tripsLoading, setTripsLoading] = useState(true);
  const [tripsError, setTripsError] = useState<string | null>(null);
  const [selectedTripId, setSelectedTripId] = useState<number | null>(null);
  const [encounters, setEncounters] = useState<Encounter[] | null>(null);
  const [encountersLoading, setEncountersLoading] = useState(false);
  const [encountersError, setEncountersError] = useState<string | null>(null);
  // Phones show either the Trip list or the details; wider screens show both.
  const [detailsOpen, setDetailsOpen] = useState(false);
  const [searchUnfolded, setSearchUnfolded] = useState(false);
  const deleteButton = useRef<HTMLButtonElement | null>(null);
  const confirmationArea = useRef<HTMLDivElement>(null);
  const listArea = useRef<HTMLDivElement>(null);
  const [focusTarget, setFocusTarget] = useState<{ target: "delete" | "list" } | null>(null);
  const search = useJourneySearch(showDetails);
  const saving = useSaveTrip((trip, navigatedAway) => {
    setTrips((current) => [trip, ...current.filter(({ id }) => id !== trip.id)]);
    if (!navigatedAway) void selectTrip(trip.id);
  });
  const deleting = useDeleteTrip((tripId, navigatedAway) => {
    const focusWasInConfirmation = confirmationArea.current?.contains(document.activeElement);
    setTrips((current) => current.filter(({ id }) => id !== tripId));
    if (selectedTrip.current === tripId) {
      encounterRequest.current += 1;
      selectedTrip.current = null;
      setSelectedTripId(null);
      setEncounters(null);
      setEncountersLoading(false);
      setEncountersError(null);
    }
    if (!navigatedAway) showDetails(false);
    if (!navigatedAway && focusWasInConfirmation) setFocusTarget({ target: "list" });
  });
  // Only the response for the Trip selected last may be shown.
  const encounterRequest = useRef(0);
  const selectedTrip = useRef<number | null>(null);

  function showDetails(open: boolean) {
    setDetailsOpen(open);
    setSearchUnfolded(false);
  }

  useLayoutEffect(() => {
    if (!focusTarget) return;
    if (focusTarget.target === "delete") {
      deleteButton.current?.focus();
    } else if (focusTarget.target === "list") {
      listArea.current?.focus();
    }
  }, [focusTarget]);

  useEffect(() => {
    getUserTrips()
      .then((data) => {
        // A Trip saved while the list was loading is not necessarily in it.
        setTrips((saved) => [
          ...saved.filter((trip) => data.every(({ id }) => id !== trip.id)),
          ...data,
        ]);
        setTripsLoading(false);
      })
      .catch((error) => {
        setTripsError(error instanceof Error ? error.message : String(error));
        setTripsLoading(false);
      });
  }, []);

  async function selectTrip(tripId: number) {
    saving.navigateAway();
    deleting.navigateAway();
    const request = ++encounterRequest.current;
    search.cancel();
    selectedTrip.current = tripId;
    setSelectedTripId(tripId);
    showDetails(true);
    setEncountersLoading(true);
    setEncountersError(null);
    setEncounters(null);

    try {
      const data = await getEncounters(tripId);
      if (request === encounterRequest.current) setEncounters(data);
    } catch (error) {
      if (request !== encounterRequest.current) return;
      setEncountersError(
        error instanceof Error ? error.message : String(error)
      );
    } finally {
      if (request === encounterRequest.current) setEncountersLoading(false);
    }
  }

  function requestDeleteTrip(tripId: number) {
    const trip = trips.find(({ id }) => id === tripId);
    if (!trip) return;
    deleting.request(trip);
  }

  function cancelDeleteTrip() {
    deleting.cancel();
    setFocusTarget({ target: "delete" });
  }

  const showsTrip = search.state.status !== "loading" && search.state.status !== "found";
  const confirmation = deleting.state.status === "confirming" ||
    ((deleting.state.status === "deleting" || deleting.state.status === "failed") &&
      !deleting.state.navigatedAway)
    ? deleting.state
    : null;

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
        <JourneySearch
          form={search.form}
          minDate={search.minDate}
          onFormChange={search.setForm}
          state={search.state}
          onSubmit={() => {
            saving.navigateAway();
            deleting.navigateAway();
            search.submit();
          }}
          foldable={detailsOpen}
          unfolded={searchUnfolded}
          onUnfoldedChange={setSearchUnfolded}
        />
        {saving.state.status === "failed" && saving.state.navigatedAway && (
          <p role="alert" className="mt-3 rounded-md bg-red-50 p-3 text-sm text-red-800">
            {SAVE_FAILED_MESSAGE}
          </p>
        )}
        {deleting.state.status === "failed" && deleting.state.navigatedAway && (
          <p role="alert" className="mt-3 rounded-md bg-red-50 p-3 text-sm text-red-800">
            {DELETE_FAILED_MESSAGE}
          </p>
        )}
        <div className="mt-8 grid gap-8 md:grid-cols-3">
          <div ref={listArea} tabIndex={-1} aria-label="Deine Fahrt" className={`md:col-span-1 md:block ${detailsOpen ? "hidden" : ""}`}>
            <TripSelector
              trips={trips}
              loading={tripsLoading}
              error={tripsError}
              selectedTripId={showsTrip ? selectedTripId : null}
              onSelect={selectTrip}
            />
          </div>

          <div className={`min-w-0 md:col-span-2 md:block ${detailsOpen ? "" : "hidden"}`}>
            <button
              type="button"
              onClick={() => {
                saving.navigateAway();
                deleting.navigateAway();
                showDetails(false);
              }}
              className="mb-4 font-medium text-indigo-700 md:hidden"
            >
              ← Deine Fahrten
            </button>
            {search.state.status === "found" && (
                <JourneyResults
                  journeys={search.state.journeys}
                  onSearchFromNow={() => {
                    saving.navigateAway();
                    deleting.navigateAway();
                    search.searchFromNow();
                  }}
                  saveState={saving.state}
                  onSave={saving.save}
                  onChoose={saving.clearFailure}
                />
            )}
            {showsTrip && (
              <TripDetails
                key={selectedTripId}
                encounters={encounters}
                loading={encountersLoading}
                error={encountersError}
                trip={trips.find((trip) => trip.id === selectedTripId) ?? null}
                deleteButton={deleteButton}
                onDelete={() => {
                  if (selectedTripId !== null) requestDeleteTrip(selectedTripId);
                }}
                deleting={deleting.state.status === "deleting"}
                confirmation={confirmation && (
                  <div ref={confirmationArea}>
                    <DeleteTripConfirmation
                      trip={confirmation.trip}
                      deleting={confirmation.status === "deleting"}
                      failed={confirmation.status === "failed"}
                      onConfirm={() => void deleting.confirm()}
                      onCancel={cancelDeleteTrip}
                    />
                  </div>
                )}
              />
            )}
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
