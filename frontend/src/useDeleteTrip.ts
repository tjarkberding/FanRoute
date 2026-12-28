import { useRef, useState } from "react";
import { ApiError, deleteTrip } from "./api/client";
import type { Trip } from "./types";

export type DeleteState =
  | { status: "idle" }
  | { status: "confirming"; trip: Trip }
  | { status: "deleting"; trip: Trip; navigatedAway: boolean }
  | { status: "failed"; trip: Trip; navigatedAway: boolean };

export const DELETE_FAILED_MESSAGE = "Die Fahrt konnte nicht gelöscht werden.";

export function useDeleteTrip(
  onDeleted: (tripId: number, navigatedAway: boolean) => void,
) {
  const [state, setState] = useState<DeleteState>({ status: "idle" });
  const deleting = useRef(false);
  const navigatedAway = useRef(false);

  function request(trip: Trip) {
    if (deleting.current) return;
    navigatedAway.current = false;
    setState({ status: "confirming", trip });
  }

  function cancel() {
    if (state.status !== "confirming" && state.status !== "failed") return;
    setState({ status: "idle" });
  }

  function navigateAway() {
    navigatedAway.current = true;
    setState((current) => current.status === "deleting"
      ? { ...current, navigatedAway: true }
      : { status: "idle" });
  }

  async function confirm() {
    if (deleting.current || (state.status !== "confirming" && state.status !== "failed")) return;
    const { trip } = state;
    deleting.current = true;
    navigatedAway.current = false;
    setState({ status: "deleting", trip, navigatedAway: false });
    try {
      await deleteTrip(trip.id);
    } catch (error) {
      if (!(error instanceof ApiError && error.status === 404)) {
        setState({ status: "failed", trip, navigatedAway: navigatedAway.current });
        deleting.current = false;
        return;
      }
    }
    try {
      setState({ status: "idle" });
      onDeleted(trip.id, navigatedAway.current);
    } finally {
      deleting.current = false;
    }
  }

  return { state, request, cancel, confirm, navigateAway };
}
