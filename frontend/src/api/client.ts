import type { Encounter, JourneySearchResponse, Trip } from "../types";

const API_BASE = "/api";

export class ApiError extends Error {
  readonly status: number;
  readonly data: unknown;

  constructor(
    status: number,
    data: unknown,
    statusText: string,
  ) {
    super(`API error: ${status} ${statusText}`);
    this.status = status;
    this.data = data;
  }
}

async function fetchJson<T>(url: string): Promise<T> {
  const response = await fetch(`${API_BASE}${url}`);
  if (!response.ok) {
    let data: unknown = null;
    try {
      data = await response.json();
    } catch {
      // The response may not contain JSON.
    }
    throw new ApiError(response.status, data, response.statusText);
  }
  return response.json() as Promise<T>;
}

export async function searchJourneys(
  origin: string,
  destination: string,
  datetime: string,
  mode: "arrival" | "departure",
): Promise<JourneySearchResponse> {
  const params = new URLSearchParams({ origin, destination, datetime, mode });
  return fetchJson<JourneySearchResponse>(`/journeys/search/?${params}`);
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
