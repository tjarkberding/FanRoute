import { useRef, useState } from "react";
import { createTrip } from "./api/client";
import type { Trip } from "./types";

export type SaveState =
  | { status: "idle" }
  | { status: "saving" }
  | { status: "failed"; journeyId: number; navigatedAway: boolean };

export const SAVE_FAILED_MESSAGE =
  "Die Fahrt konnte nicht gespeichert werden. Bitte versuche es erneut.";

/** `onSaved` learns whether the fan has meanwhile navigated away from the results. */
export function useSaveTrip(onSaved: (trip: Trip, navigatedAway: boolean) => void) {
  const [state, setState] = useState<SaveState>({ status: "idle" });
  // Refs, because a second click can arrive before the next render.
  const saving = useRef(false);
  const navigatedAway = useRef(false);

  async function save(journeyId: number) {
    if (saving.current) return;
    saving.current = true;
    navigatedAway.current = false;
    setState({ status: "saving" });
    try {
      const trip = await createTrip(journeyId);
      setState({ status: "idle" });
      onSaved(trip, navigatedAway.current);
    } catch {
      setState({ status: "failed", journeyId, navigatedAway: navigatedAway.current });
    } finally {
      saving.current = false;
    }
  }

  const clearFailure = () =>
    setState((current) => (current.status === "failed" ? { status: "idle" } : current));

  return {
    state,
    save,
    /** For every navigation away from the results. An earlier failure has been seen by then. */
    navigateAway: () => {
      navigatedAway.current = true;
      clearFailure();
    },
    clearFailure,
  };
}
