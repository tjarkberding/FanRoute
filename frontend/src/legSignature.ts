import type { Leg, LegStop } from "./types";

export function legStops(leg: Leg): LegStop[] {
  return [
    { station: leg.origin, arrival_time: null, departure_time: leg.departure_time },
    ...(leg.stops ?? []),
    { station: leg.destination, arrival_time: leg.arrival_time, departure_time: null },
  ];
}

export interface SharedLeg {
  legIndex: number;
  start: number;
  end: number;
}

/** Match consecutive Legs and ordered boundary stops, without relying on Leg IDs. */
export function sharedLegs(legs: Leg[], stretch: Leg[]): SharedLeg[] {
  if (!stretch.length) return [];
  for (let first = 0; first + stretch.length <= legs.length; first++) {
    const matches: SharedLeg[] = [];
    for (let offset = 0; offset < stretch.length; offset++) {
      const leg = legs[first + offset];
      const shared = stretch[offset];
      const stops = legStops(leg);
      if (leg.train_type !== shared.train_type || leg.train_number !== shared.train_number) break;
      let start = -1;
      let end = -1;
      const sharedStops = legStops(shared);
      for (let i = 0; i < stops.length - 1 && start < 0; i++) {
        if ((offset > 0 && i !== 0) ||
            stops[i].station.id !== shared.origin.id || stops[i].departure_time !== shared.departure_time) continue;
        for (let j = i + 1; j < stops.length; j++) {
          if ((offset < stretch.length - 1 && j !== stops.length - 1) ||
              stops[j].station.id !== shared.destination.id || stops[j].arrival_time !== shared.arrival_time) continue;
          const legacyWholeLeg = i === 0 && j === stops.length - 1 &&
            (!leg.stops_loaded || !shared.stops_loaded);
          if (!legacyWholeLeg && shared.stops && (j - i + 1 !== sharedStops.length ||
              sharedStops.some((stop, index) =>
                stop.station.id !== stops[i + index].station.id ||
                (index > 0 && stop.arrival_time !== stops[i + index].arrival_time) ||
                (index < sharedStops.length - 1 && stop.departure_time !== stops[i + index].departure_time)))) continue;
          start = i;
          end = j;
          break;
        }
      }
      if (start < 0 || end < 0) break;
      matches.push({ legIndex: first + offset, start, end });
    }
    if (matches.length === stretch.length) return matches;
  }
  return [];
}
