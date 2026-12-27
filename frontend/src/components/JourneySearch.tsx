import { formatDay } from "../germanTime";
import type { JourneyQuery, SearchMode } from "../types";
import type { SearchState } from "../useJourneySearch";

const MODE_LABELS: Record<SearchMode, string> = {
  arrival: "Ankunft bis",
  departure: "Abfahrt ab",
};

const LABEL_CLASS = "flex flex-col gap-1 text-sm font-medium text-slate-700";

function inputClass(invalid = false): string {
  return `h-10 min-w-0 rounded-md border px-3 py-2 font-normal ${
    invalid ? "border-red-500 bg-red-50" : "border-slate-300"
  }`;
}

function summarize({ origin, destination, date, time, mode }: JourneyQuery): string {
  if (!origin || !destination || !date || !time) return "Verbindung suchen";
  const day = formatDay(`${date}T12:00:00Z`);
  return `Suche ändern: ${origin} → ${destination}, ${day}, ${MODE_LABELS[mode]} ${time} Uhr`;
}

interface PlaceInputProps {
  label: string;
  value: string;
  invalid: boolean;
  onChange: (value: string) => void;
}

function PlaceInput({ label, value, invalid, onChange }: PlaceInputProps) {
  return (
    <label className={`${LABEL_CLASS} md:col-span-2 lg:col-span-1`}>
      {label}
      <input
        required
        type="text"
        aria-invalid={invalid}
        value={value}
        onChange={(event) => onChange(event.target.value)}
        placeholder="Ort oder Bahnhof"
        className={inputClass(invalid)}
      />
    </label>
  );
}

interface JourneySearchProps {
  form: JourneyQuery;
  minDate: string;
  onFormChange: (form: JourneyQuery) => void;
  state: SearchState;
  onSubmit: () => void;
  /** Whether phones can fold the form to one line. */
  foldable: boolean;
  unfolded: boolean;
  onUnfoldedChange: (unfolded: boolean) => void;
}

export default function JourneySearch({
  form,
  minDate,
  onFormChange,
  state,
  onSubmit,
  foldable,
  unfolded,
  onUnfoldedChange,
}: JourneySearchProps) {
  const loading = state.status === "loading";
  const invalidFields = state.status === "error" ? state.invalidFields : [];
  const update = (changes: Partial<JourneyQuery>) =>
    onFormChange({ ...form, ...changes });

  return (
    <section
      id="journey-search"
      className="rounded-lg border border-slate-200 bg-white p-4 shadow-sm"
    >
      {foldable && (
        <button
          type="button"
          aria-expanded={unfolded}
          onClick={() => onUnfoldedChange(!unfolded)}
          className="w-full text-left font-medium text-indigo-700 md:hidden"
        >
          {unfolded ? "Suche ausblenden" : summarize(form)}
        </button>
      )}
      <form
        className={`gap-3 md:mt-0 md:grid md:grid-cols-6 lg:grid-cols-[1fr_1fr_auto_auto_auto_auto] ${
          foldable && !unfolded ? "hidden" : "grid"
        } ${foldable ? "mt-3" : ""}`}
        onSubmit={(event) => {
          event.preventDefault();
          onSubmit();
        }}
      >
        <PlaceInput
          label="Start"
          value={form.origin}
          invalid={invalidFields.includes("origin")}
          onChange={(origin) => update({ origin })}
        />
        <PlaceInput
          label="Ziel"
          value={form.destination}
          invalid={invalidFields.includes("destination")}
          onChange={(destination) => update({ destination })}
        />
        <label className={LABEL_CLASS}>
          Datum
          <input
            required
            type="date"
            aria-invalid={invalidFields.includes("date")}
            min={minDate}
            value={form.date}
            onChange={(event) => update({ date: event.target.value })}
            className={inputClass(invalidFields.includes("date"))}
          />
        </label>
        <label className={LABEL_CLASS}>
          Uhrzeit
          <input
            required
            type="time"
            value={form.time}
            onChange={(event) => update({ time: event.target.value })}
            className={inputClass()}
          />
        </label>
        <label className={`${LABEL_CLASS} md:col-span-2 lg:col-span-1`}>
          Zeitangabe
          <select
            value={form.mode}
            onChange={(event) => update({ mode: event.target.value as SearchMode })}
            className={inputClass()}
          >
            <option value="arrival">{MODE_LABELS.arrival}</option>
            <option value="departure">{MODE_LABELS.departure}</option>
          </select>
        </label>
        <div className="flex items-end md:col-span-4 lg:col-span-1">
          <button
            type="submit"
            disabled={loading}
            className="h-10 w-full rounded-md bg-indigo-600 px-4 font-medium text-white hover:bg-indigo-700 disabled:cursor-wait disabled:opacity-70"
          >
            {loading ? "Sucht…" : "Suchen"}
          </button>
        </div>
      </form>
      {loading && (
        <p role="status" className="mt-3 text-sm text-indigo-700">
          Verbindungen werden gesucht…
        </p>
      )}
      {state.status === "empty" && (
        <p role="status" className="mt-3 rounded-md bg-slate-100 p-3 text-sm text-slate-700">
          Keine Verbindungen gefunden. Versuche es mit einer anderen Uhrzeit.
        </p>
      )}
      {state.status === "error" && (
        <p role="alert" className="mt-3 rounded-md bg-red-50 p-3 text-sm text-red-800">
          {state.message}
        </p>
      )}
    </section>
  );
}
