import { useEffect, useRef } from "react";
import type { Trip } from "../types";
import { DELETE_FAILED_MESSAGE } from "../useDeleteTrip";

interface DeleteTripConfirmationProps {
  trip: Trip;
  deleting: boolean;
  failed: boolean;
  onConfirm: () => void;
  onCancel: () => void;
}

export default function DeleteTripConfirmation({
  trip,
  deleting,
  failed,
  onConfirm,
  onCancel,
}: DeleteTripConfirmationProps) {
  const heading = useRef<HTMLHeadingElement>(null);

  useEffect(() => {
    heading.current?.focus();
  }, [trip.id]);

  return (
    <section className="mt-4 mb-6 rounded-lg border border-red-200 bg-white p-4">
      <h2 ref={heading} tabIndex={-1} className="font-semibold text-slate-900">
        Fahrt {trip.origin} nach {trip.destination} löschen?
      </h2>
      <p className="mt-1 text-sm text-slate-600">
        Diese Fahrt wird dauerhaft aus deiner Liste entfernt.
      </p>
      {failed && (
        <p role="alert" className="mt-3 rounded-md bg-red-50 p-3 text-red-800">
          {DELETE_FAILED_MESSAGE}
        </p>
      )}
      <div className="mt-4 flex gap-3">
        <button
          type="button"
          onClick={onCancel}
          disabled={deleting}
          className="rounded-md border border-slate-300 px-3 py-2 font-medium text-slate-700 disabled:opacity-50"
        >
          Abbrechen
        </button>
        <button
          type="button"
          onClick={() => {
            heading.current?.focus();
            onConfirm();
          }}
          disabled={deleting}
          className="rounded-md bg-red-700 px-3 py-2 font-medium text-white hover:bg-red-800 disabled:opacity-50"
        >
          {deleting ? "Wird gelöscht…" : "Fahrt löschen"}
        </button>
      </div>
    </section>
  );
}
