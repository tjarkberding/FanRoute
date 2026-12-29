// PROTOTYPE (#40), throwaway. Shapes the API would have after #40 and #41, plus shared look-ups.
import type { Encounter, FanOption, Leg, Station } from "../types";

export interface Stop { station: Station; arrival: string | null; departure: string | null }
/** `stops` includes the boarding and alighting stations. */
export interface RideLeg extends Leg { stops: Stop[] }
export type Direction = "there" | "back";
export interface RideOption extends FanOption { legs: RideLeg[] }
export interface RideEncounter extends Encounter {
  direction: Direction;
  legs: RideLeg[];
  fan_options: RideOption[];
}
export const DIRECTION = { there: "Hinfahrt", back: "Rückfahrt" };

export const ms = (iso: string) => new Date(iso).getTime();
export const first = <T,>(list: T[]) => list[0];
export const last = <T,>(list: T[]) => list[list.length - 1];

/** Does this ride contain the whole part, on the same train? */
function covers(ride: RideLeg, part: Leg) {
  if (ride.train_type !== part.train_type || ride.train_number !== part.train_number) return false;
  const from = ride.stops.findIndex(
    (s) => s.station.id === part.origin.id && s.departure === part.departure_time);
  const to = ride.stops.findIndex(
    (s) => s.station.id === part.destination.id && s.arrival === part.arrival_time);
  return from >= 0 && to > from;
}

/** Index of the Leg where the Shared stretch starts, or -1. */
export function locate(legs: RideLeg[], stretch: Leg[]) {
  return legs.findIndex((_, start) =>
    stretch.every((part, k) => legs[start + k] && covers(legs[start + k], part)));
}

export interface FanTrip {
  id: number;
  team: string;
  origin: string;
  destination: string;
  direction: Direction;
  options: RideOption[];
  /** One Encounter per Shared stretch, longest first. */
  encounters: RideEncounter[];
}

export const stretchTime = (e: Encounter) =>
  ms(last(e.legs).arrival_time) - ms(first(e.legs).departure_time);

/** Encounters with the same Fan group Trip, taken together for display only. */
export function byFanTrip(encounters: RideEncounter[]): FanTrip[] {
  const groups = new Map<number, FanTrip>();
  for (const e of encounters) {
    const group = groups.get(e.other_trip.id) ?? {
      id: e.other_trip.id, team: `Fans von ${e.other_trip.team_name}`,
      origin: e.other_trip.origin, destination: e.other_trip.destination,
      direction: e.direction, encounters: [],
      options: [...e.fan_options].sort((a, b) => ms(a.departure_time) - ms(b.departure_time)),
    };
    group.encounters.push(e);
    groups.set(group.id, group);
  }
  for (const g of groups.values()) g.encounters.sort((a, b) => stretchTime(b) - stretchTime(a));
  return [...groups.values()].sort((a, b) =>
    ms(first(first(a.encounters).legs).departure_time) -
    ms(first(first(b.encounters).legs).departure_time));
}

/** The longest Shared stretch this option includes. */
export const sharedBy = (option: RideOption, group: FanTrip) =>
  group.encounters.find((e) => locate(option.legs, e.legs) >= 0);
