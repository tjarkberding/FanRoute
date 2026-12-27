import { useRef, useState } from "react";
import { createTrip } from "./api/client";
import type { Trip } from "./types";

export type SaveState =
  | { status: "idle" }
  | { status: "saving" }
  | { status: "failed"; journeyId: number };

/** `onSaved` learns whether the fan is still where they saved the Trip from. */
export function useSaveTrip(onSaved: (trip: Trip, stillThere: boolean) => void) {
  const [state, setState] = useState<SaveState>({ status: "idle" });
  // Refs, because a second click can arrive before the next render.
  const saving = useRef(false);
  const left = useRef(false);

  async function save(journeyId: number) {
    if (saving.current) return;
    saving.current = true;
    left.current = false;
    setState({ status: "saving" });
    try {
      const trip = await createTrip(journeyId);
      setState({ status: "idle" });
      onSaved(trip, !left.current);
    } catch {
      setState({ status: "failed", journeyId });
    } finally {
      saving.current = false;
    }
  }

  return {
    state,
    save,
    leave: () => {
      left.current = true;
    },
    clearFailure: () =>
      setState((current) => (current.status === "failed" ? { status: "idle" } : current)),
  };
}
