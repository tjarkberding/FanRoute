export interface Station {
  id: number;
  name: string;
  ibnr: string;
}

export interface LegStop {
  station: Station;
  arrival_time: string | null;
  departure_time: string | null;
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
  stops?: LegStop[];
  stops_loaded?: boolean;
}

export interface Journey {
  id: number;
  origin: Station;
  destination: Station;
  departure_time: string;
  arrival_time: string;
  legs: Leg[];
}

export type SearchMode = "arrival" | "departure";

/** Date and time are German local time, formatted as in date and time inputs. */
export interface JourneyQuery {
  origin: string;
  destination: string;
  date: string;
  time: string;
  mode: SearchMode;
}

export interface JourneySearchResponse {
  journeys: Journey[];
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
  direction: "OUTBOUND" | "RETURN";
  team_name: string | null;
  origin: string;
  destination: string;
}

export interface FanOption {
  id: number;
  departure_time: string;
  legs: Leg[];
  includes_stretch: boolean;
}

export interface Encounter {
  other_trip: OtherTrip;
  legs: Leg[];
  journey_ids: number[];
  fan_options: FanOption[];
  coverage: { included: number; total: number };
}
