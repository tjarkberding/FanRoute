import { useRef, useState } from "react";
import { ApiError, deleteTrip } from "./api/client";
import type { Trip } from "./types";

export type DeleteState =
  | { status: "idle" }
  | { status: "confirming"; trip: Trip; returnToDetails: boolean }
  | { status: "deleting"; trip: Trip; returnToDetails: boolean; navigatedAway: boolean }
  | { status: "failed"; trip: Trip; returnToDetails: boolean; navigatedAway: boolean };

export const DELETE_FAILED_MESSAGE = "Die Fahrt konnte nicht gelöscht werden.";

export function useDeleteTrip(
  onDeleted: (tripId: number, returnToDetails: boolean, navigatedAway: boolean) => void,
) {
  const [state, setState] = useState<DeleteState>({ status: "idle" });
  const deleting = useRef(false);
  const navigatedAway = useRef(false);

  function request(trip: Trip, returnToDetails: boolean) {
    if (deleting.current) return;
    navigatedAway.current = false;
    setState({ status: "confirming", trip, returnToDetails });
  }

  function cancel() {
    if (state.status !== "confirming" && state.status !== "failed") return;
    setState({ status: "idle" });
    return state.returnToDetails;
  }

  function navigateAway() {
    navigatedAway.current = true;
    setState((current) => current.status === "deleting"
      ? { ...current, navigatedAway: true }
      : { status: "idle" });
  }

  async function confirm() {
    if (deleting.current || (state.status !== "confirming" && state.status !== "failed")) return;
    const { trip, returnToDetails } = state;
    deleting.current = true;
    navigatedAway.current = false;
    setState({ status: "deleting", trip, returnToDetails, navigatedAway: false });
    try {
      await deleteTrip(trip.id);
    } catch (error) {
      if (!(error instanceof ApiError && error.status === 404)) {
        setState({ status: "failed", trip, returnToDetails, navigatedAway: navigatedAway.current });
        deleting.current = false;
        return;
      }
    }
    try {
      setState({ status: "idle" });
      onDeleted(trip.id, returnToDetails, navigatedAway.current);
    } finally {
      deleting.current = false;
    }
  }

  return { state, request, cancel, confirm, navigateAway };
}
