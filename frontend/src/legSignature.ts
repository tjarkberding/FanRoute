import type { Leg } from "./types";

export function legSignature(leg: Leg): string {
  return JSON.stringify([
    leg.origin.id,
    leg.destination.id,
    leg.departure_time,
    leg.arrival_time,
    leg.train_type,
    leg.train_number,
  ]);
}

/** Indices of the Legs in `legs` that `stretch` covers, or none if they do not contain it. */
export function sharedLegIndices(legs: Leg[], stretch: Leg[]): number[] {
  const signatures = legs.map(legSignature);
  const wanted = stretch.map(legSignature);
  const start = signatures.findIndex((_, index) =>
    wanted.every((signature, offset) => signatures[index + offset] === signature),
  );
  return start < 0 ? [] : stretch.map((_, offset) => start + offset);
}
