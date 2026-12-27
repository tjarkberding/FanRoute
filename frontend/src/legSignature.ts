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

/** Index of the Leg where `stretch` starts within `legs`, or -1 if they do not contain it. */
export function stretchStart(legs: Leg[], stretch: Leg[]): number {
  if (stretch.length === 0) return -1;
  const signatures = legs.map(legSignature);
  const wanted = stretch.map(legSignature);
  return signatures.findIndex((_, start) =>
    wanted.every((signature, offset) => signatures[start + offset] === signature),
  );
}
