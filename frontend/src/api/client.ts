import type { Encounter, Trip } from "../types";

const API_BASE = "/api";

async function fetchJson<T>(url: string): Promise<T> {
  const response = await fetch(`${API_BASE}${url}`);
  if (!response.ok) {
    throw new Error(`API error: ${response.status} ${response.statusText}`);
  }
  return response.json() as Promise<T>;
}

export async function getUserTrips(): Promise<Trip[]> {
  return fetchJson<Trip[]>("/trips/");
}

export interface EncountersResponse {
  encounters: Encounter[];
}

export async function getEncounters(tripId: number): Promise<Encounter[]> {
  const data = await fetchJson<EncountersResponse>(`/trips/${tripId}/encounters/`);
  return data.encounters;
}
