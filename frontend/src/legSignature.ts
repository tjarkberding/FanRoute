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
