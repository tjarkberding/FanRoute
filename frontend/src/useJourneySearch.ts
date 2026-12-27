import { useRef, useState } from "react";
import { ApiError, searchJourneys } from "./api/client";
import { nextFullHour, toDateTimeInputs } from "./germanTime";
import type { Journey, JourneyQuery } from "./types";

export type InvalidField = "origin" | "destination" | "date";

interface SearchError {
  message: string;
  invalidFields: InvalidField[];
}

export type SearchState =
  | { status: "idle" }
  | { status: "loading" }
  | { status: "found"; query: JourneyQuery; journeys: Journey[] }
  | { status: "empty" }
  | ({ status: "error" } & SearchError);

function describeError(error: unknown): SearchError {
  // fetch rejects with a TypeError when the server cannot be reached.
  if (error instanceof TypeError || (error instanceof ApiError && error.status === 502)) {
    return {
      message: "Fahrplandienst nicht erreichbar. Bitte versuche es später erneut.",
      invalidFields: [],
    };
  }

  if (error instanceof ApiError && error.status === 400) {
    const data = error.data as {
      code?: string;
      fields?: { origin?: string; destination?: string };
    } | null;
    if (data?.code === "unknown_places" && data.fields) {
      const { origin, destination } = data.fields;
      const places: string[] = [];
      const invalidFields: InvalidField[] = [];
      if (origin !== undefined) {
        places.push(`Start: ${origin}`);
        invalidFields.push("origin");
      }
      if (destination !== undefined) {
        places.push(`Ziel: ${destination}`);
        invalidFields.push("destination");
      }
      return {
        message: `Ort nicht erkannt (${places.join(", ")}). Bitte überprüfe deine Eingabe.`,
        invalidFields,
      };
    }
  }

  return {
    message: "Die Suche ist fehlgeschlagen. Bitte versuche es erneut.",
    invalidFields: [],
  };
}

/** `onFinished` is not called for a search that was cancelled or replaced. */
export function useJourneySearch(onFinished: (found: boolean) => void) {
  const [form, setForm] = useState<JourneyQuery>(() => ({
    origin: "",
    destination: "",
    ...toDateTimeInputs(nextFullHour()),
    mode: "arrival",
  }));
  const [minDate, setMinDate] = useState(() => toDateTimeInputs(new Date()).date);
  const [state, setState] = useState<SearchState>({ status: "idle" });
  const running = useRef<AbortController | null>(null);

  function cancel() {
    running.current?.abort();
    running.current = null;
    setState({ status: "idle" });
  }

  async function search(query: JourneyQuery) {
    cancel();
    setForm(query);

    // minDate is outdated in a tab left open past midnight.
    const today = toDateTimeInputs(new Date()).date;
    setMinDate(today);
    if (query.date < today) {
      setState({
        status: "error",
        message: "Das Datum liegt in der Vergangenheit. Bitte wähle ein anderes.",
        invalidFields: ["date"],
      });
      onFinished(false);
      return;
    }

    const controller = new AbortController();
    running.current = controller;
    setState({ status: "loading" });

    let result: SearchState;
    try {
      const { journeys } = await searchJourneys(query, controller.signal);
      result = journeys.length > 0
        ? { status: "found", query, journeys }
        : { status: "empty" };
    } catch (error) {
      result = { status: "error", ...describeError(error) };
    }
    if (controller.signal.aborted) return;
    setState(result);
    onFinished(result.status === "found");
  }

  return {
    form,
    setForm,
    minDate,
    state,
    submit: () => void search(form),
    /** Repeats the search whose results are shown, ignoring later form edits. */
    searchFromNow: () => {
      if (state.status !== "found") return;
      void search({
        ...state.query,
        ...toDateTimeInputs(new Date()),
        mode: "departure",
      });
    },
    cancel,
  };
}
