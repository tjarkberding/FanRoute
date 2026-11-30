export interface Station {
  id: number;
  name: string;
  ibnr: string;
}

export interface Leg {
  id: number;
  origin: Station;
  destination: Station;
  departure_time: string;
  arrival_time: string;
  train_type: string;
  train_number: string;
  sequence: number;
}

export interface Journey {
  id: number;
  origin: Station;
  destination: Station;
  departure_time: string;
  arrival_time: string;
  legs: Leg[];
}

export interface Trip {
  id: number;
  trip_type: "AWAY" | "USER";
  origin: string;
  destination: string;
  travel_date: string;
  journeys: Journey[];
  team_name: string | null;
  created_at: string;
}

export interface OtherTrip {
  id: number;
  trip_type: "AWAY" | "USER";
  team_name: string | null;
  origin: string;
  destination: string;
}

export interface EncounterLeg {
  sequence: number;
  leg_a: Leg;
  leg_b: Leg;
}

export interface Encounter {
  id: number;
  other_trip: OtherTrip;
  encounter_legs: EncounterLeg[];
}
