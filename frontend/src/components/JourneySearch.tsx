import {
  useCallback,
  useEffect,
  useState,
  type FormEvent,
  type MutableRefObject,
} from "react";
import { ApiError, searchJourneys } from "../api/client";
import type { Journey } from "../types";

interface JourneySearchProps {
  loading: boolean;
  onSearchStart: () => void;
  onSearchComplete: (journeys: Journey[] | null) => void;
  searchNowRef: MutableRefObject<(() => void) | null>;
}

function getBerlinDateTime(date: Date) {
  const parts = new Intl.DateTimeFormat("en-CA", {
    timeZone: "Europe/Berlin",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
  }).formatToParts(date);
  const value = (type: Intl.DateTimeFormatPartTypes) =>
    parts.find((part) => part.type === type)?.value ?? "";

  return {
    date: `${value("year")}-${value("month")}-${value("day")}`,
    time: `${value("hour")}:${value("minute")}`,
  };
}

function getNextFullHour() {
  const now = new Date();
  const minute = Number(
    new Intl.DateTimeFormat("de-DE", {
      timeZone: "Europe/Berlin",
      minute: "2-digit",
    })
      .formatToParts(now)
      .find((part) => part.type === "minute")?.value,
  );
  return getBerlinDateTime(new Date(now.getTime() + (60 - minute) * 60_000));
}

function getSearchError(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.status === 502) {
      return "Fahrplandienst nicht erreichbar. Bitte versuche es später erneut.";
    }

    if (error.status === 400 && error.data && typeof error.data === "object") {
      const data = error.data as {
        code?: unknown;
        fields?: Record<string, unknown>;
      };
      if (data.code === "unknown_places" && data.fields) {
        const places = Object.entries(data.fields)
          .map(([field, place]) => {
            const label = field === "origin" ? "Start" : "Ziel";
            return `${label}: ${String(place)}`;
          })
          .join(", ");
        return `Ort nicht erkannt (${places}). Bitte überprüfe deine Eingabe.`;
      }
    }
  } else if (error instanceof TypeError) {
    return "Fahrplandienst nicht erreichbar. Bitte versuche es später erneut.";
  }

  return "Die Suche ist fehlgeschlagen. Bitte versuche es erneut.";
}

export default function JourneySearch({
  loading,
  onSearchStart,
  onSearchComplete,
  searchNowRef,
}: JourneySearchProps) {
  const [dateTime] = useState(getNextFullHour);
  const [origin, setOrigin] = useState("");
  const [destination, setDestination] = useState("");
  const [date, setDate] = useState(dateTime.date);
  const [time, setTime] = useState(dateTime.time);
  const [today] = useState(() => getBerlinDateTime(new Date()).date);
  const [mode, setMode] = useState<"arrival" | "departure">("arrival");
  const [error, setError] = useState<string | null>(null);
  const [invalidFields, setInvalidFields] = useState<string[]>([]);
  const [expanded, setExpanded] = useState(true);

  const performSearch = useCallback(
    async (
      searchOrigin: string,
      searchDestination: string,
      searchDate: string,
      searchTime: string,
      searchMode: "arrival" | "departure",
    ) => {
      setError(null);
      setInvalidFields([]);
      onSearchStart();

      try {
        const result = await searchJourneys(
          searchOrigin,
          searchDestination,
          `${searchDate}T${searchTime}:00`,
          searchMode,
        );
        if (result.journeys.length > 0) setExpanded(false);
        onSearchComplete(result.journeys);
      } catch (searchError) {
        setError(getSearchError(searchError));
        if (
          searchError instanceof ApiError &&
          searchError.data &&
          typeof searchError.data === "object" &&
          "fields" in searchError.data &&
          searchError.data.fields &&
          typeof searchError.data.fields === "object"
        ) {
          setInvalidFields(Object.keys(searchError.data.fields));
        }
        onSearchComplete(null);
      }
    },
    [onSearchComplete, onSearchStart],
  );

  const searchFromNow = useCallback(() => {
    const current = getBerlinDateTime(new Date());
    setDate(current.date);
    setTime(current.time);
    setMode("departure");
    void performSearch(
      origin,
      destination,
      current.date,
      current.time,
      "departure",
    );
  }, [destination, origin, performSearch]);

  useEffect(() => {
    searchNowRef.current = searchFromNow;
    return () => {
      searchNowRef.current = null;
    };
  }, [searchFromNow, searchNowRef]);

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void performSearch(origin, destination, date, time, mode);
  }

  return (
    <section
      id="journey-search"
      className="rounded-lg border border-slate-200 bg-white p-4 shadow-sm"
    >
      <button
        type="button"
        aria-expanded={expanded}
        onClick={() => setExpanded(!expanded)}
        className="mb-3 w-full text-left font-medium text-indigo-700 md:hidden"
      >
        {expanded
          ? "Suche ausblenden"
          : `Suche ändern: ${origin} → ${destination}, ${date} ${time}`}
      </button>
      <div className={`${expanded ? "block" : "hidden"} md:block`}>
        <form className="grid gap-3 md:grid-cols-6" onSubmit={handleSubmit}>
          <label className="flex flex-col gap-1 text-sm font-medium text-slate-700 md:col-span-2">
            Start
            <input
              required
              type="text"
              aria-invalid={invalidFields.includes("origin")}
              value={origin}
              onChange={(event) => setOrigin(event.target.value)}
              placeholder="Ort oder Bahnhof"
              className={`rounded-md border px-3 py-2 font-normal ${
                invalidFields.includes("origin")
                  ? "border-red-500 bg-red-50"
                  : "border-slate-300"
              }`}
            />
          </label>
          <label className="flex flex-col gap-1 text-sm font-medium text-slate-700 md:col-span-2">
            Ziel
            <input
              required
              type="text"
              aria-invalid={invalidFields.includes("destination")}
              value={destination}
              onChange={(event) => setDestination(event.target.value)}
              placeholder="Ort oder Bahnhof"
              className={`rounded-md border px-3 py-2 font-normal ${
                invalidFields.includes("destination")
                  ? "border-red-500 bg-red-50"
                  : "border-slate-300"
              }`}
            />
          </label>
          <label className="flex flex-col gap-1 text-sm font-medium text-slate-700">
            Datum
            <input
              required
              type="date"
              min={today}
              value={date}
              onChange={(event) => setDate(event.target.value)}
              className="rounded-md border border-slate-300 px-3 py-2 font-normal"
            />
          </label>
          <label className="flex flex-col gap-1 text-sm font-medium text-slate-700">
            Uhrzeit
            <input
              required
              type="time"
              value={time}
              onChange={(event) => setTime(event.target.value)}
              className="rounded-md border border-slate-300 px-3 py-2 font-normal"
            />
          </label>
          <label className="flex flex-col gap-1 text-sm font-medium text-slate-700 md:col-span-2">
            Zeitangabe
            <select
              value={mode}
              onChange={(event) =>
                setMode(event.target.value as "arrival" | "departure")
              }
              className="rounded-md border border-slate-300 px-3 py-2 font-normal"
            >
              <option value="arrival">Ankunft bis</option>
              <option value="departure">Abfahrt ab</option>
            </select>
          </label>
          <div className="flex items-end md:col-span-4">
            <button
              type="submit"
              disabled={loading}
              className="w-full rounded-md bg-indigo-600 px-4 py-2 font-medium text-white hover:bg-indigo-700 disabled:cursor-wait disabled:opacity-70"
            >
              {loading ? "Suche läuft…" : "Journeys suchen"}
            </button>
          </div>
        </form>
      </div>
      {loading && (
        <p role="status" className="mt-3 text-sm text-indigo-700">
          Journeys werden gesucht…
        </p>
      )}
      {error && (
        <p role="alert" className="mt-3 rounded-md bg-red-50 p-3 text-sm text-red-800">
          {error}
        </p>
      )}
    </section>
  );
}
