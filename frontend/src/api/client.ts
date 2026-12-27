import type { Encounter, JourneyQuery, JourneySearchResponse, Trip } from "../types";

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

async function fetchJson<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${url}`, init);
  if (!response.ok) {
    let data: unknown = null;
    try {
      data = await response.json();
    } catch {
      // The response may not contain JSON.
    }
    throw new ApiError(response.status, data, response.statusText);
  }
  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}

export async function searchJourneys(
  { origin, destination, date, time, mode }: JourneyQuery,
  signal: AbortSignal,
): Promise<JourneySearchResponse> {
  const params = new URLSearchParams({
    origin,
    destination,
    datetime: `${date}T${time}:00`,
    mode,
  });
  return fetchJson<JourneySearchResponse>(`/journeys/search/?${params}`, { signal });
}

export async function getUserTrips(): Promise<Trip[]> {
  return fetchJson<Trip[]>("/trips/");
}

export async function createTrip(journeyId: number): Promise<Trip> {
  return fetchJson<Trip>("/trips/", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ journey_id: journeyId }),
  });
}

export async function deleteTrip(tripId: number): Promise<void> {
  await fetchJson<void>(`/trips/${tripId}/`, { method: "DELETE" });
}

export interface EncountersResponse {
  encounters: Encounter[];
}

export async function getEncounters(tripId: number): Promise<Encounter[]> {
  const data = await fetchJson<EncountersResponse>(`/trips/${tripId}/encounters/`);
  return data.encounters;
}
