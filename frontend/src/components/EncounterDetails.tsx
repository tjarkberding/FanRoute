import { useState } from "react";
import { formatTime } from "../germanTime";
import { legStops, sharedLegs } from "../sharedStretch";
import type { Encounter, FanOption } from "../types";

export interface EncounterGroup {
  trip: Encounter["other_trip"];
  encounters: Encounter[];
  number: number;
  colour: string;
}

function optionsFor(group: EncounterGroup): FanOption[] {
  const options = new Map<number, FanOption>();
  for (const encounter of group.encounters) {
    for (const option of encounter.fan_options) {
      const previous = options.get(option.id);
      options.set(option.id, {
        ...option,
        includes_stretch: option.includes_stretch || previous?.includes_stretch || false,
      });
    }
  }
  return [...options.values()].sort(
    (a, b) => Date.parse(a.departure_time) - Date.parse(b.departure_time) || a.id - b.id,
  );
}

function JourneyOptions({ group }: { group: EncounterGroup }) {
  const options = optionsFor(group);
  const [selectedId, setSelectedId] = useState(
    () => (options.find((option) => option.includes_stretch) ?? options[0])?.id,
  );
  const selected = options.find((option) => option.id === selectedId);
  if (!selected) return null;

  const shared = new Map<number, { start: number; end: number }[]>();
  for (const encounter of group.encounters) {
    if (!encounter.fan_options.some((option) => option.id === selected.id && option.includes_stretch)) continue;
    for (const match of sharedLegs(selected.legs, encounter.legs)) {
      const ranges = shared.get(match.legIndex) ?? [];
      if (!ranges.some((range) => range.start === match.start && range.end === match.end)) ranges.push(match);
      shared.set(match.legIndex, ranges);
    }
  }

  return (
    <div className="mt-3">
      <p className="mb-2 text-sm text-slate-700">Abfahrten der Fans. Farbig: mit gemeinsamer Strecke.</p>
      <div role="group" aria-label="Abfahrten der Fans" className="grid grid-cols-5 gap-1.5 sm:grid-cols-8">
        {options.map((option) => (
          <button
            key={option.id}
            type="button"
            aria-pressed={option.id === selected.id}
            aria-label={`${formatTime(option.departure_time)}, ${option.includes_stretch ? "mit" : "ohne"} gemeinsame Strecke`}
            onClick={() => setSelectedId(option.id)}
            style={option.includes_stretch ? { backgroundColor: group.colour } : undefined}
            className={`min-w-0 rounded py-2 text-sm tabular-nums ${option.includes_stretch ? "font-semibold text-white" : "bg-slate-200 text-slate-700"} ${option.id === selected.id ? "outline-2 outline-offset-1 outline-slate-900" : ""}`}
          >
            {formatTime(option.departure_time)}
          </button>
        ))}
      </div>
      <ul aria-label="Fahrt der Fans" className="mt-3 space-y-1">
        {selected.legs.map((leg, index) => (
          <li
            key={leg.id}
            style={{ borderColor: shared.has(index) ? group.colour : undefined }}
            className="border-l-4 border-slate-300 py-1 pl-3 text-sm text-slate-700"
          >
            <span className="flex flex-wrap justify-between gap-x-3">
              <strong>{leg.train_type} {leg.train_number}</strong>
              {shared.get(index)?.map(({ start, end }) => {
                const stops = legStops(leg);
                return <span key={`${start}-${end}`}>{start === 0 && end === stops.length - 1
                  ? "Gemeinsame Strecke"
                  : `gemeinsam ${stops[start].station.name} → ${stops[end].station.name}`}</span>;
              })}
            </span>
            <span className="block">{formatTime(leg.departure_time)} {leg.origin.name}</span>
            <span className="block">{formatTime(leg.arrival_time)} {leg.destination.name}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

/** The numbers under which the Trip details show the Encounter's Journey options, e.g. "1 und 2". */
function journeyNumbers(encounter: Encounter, journeyIds: number[]): string {
  const numbers = journeyIds.flatMap((id, index) =>
    encounter.journey_ids.includes(id) ? [String(index + 1)] : [],
  );
  return new Intl.ListFormat("de").format(numbers);
}

export default function EncounterDetails({
  group,
  journeyIds,
  open,
  onToggle,
}: {
  group: EncounterGroup;
  journeyIds: number[];
  open: boolean;
  onToggle: () => void;
}) {
  return (
    <li className="py-3">
      <button type="button" aria-expanded={open} onClick={onToggle} className="flex w-full gap-3 text-left">
        <span style={{ backgroundColor: group.colour }} className="grid size-6 shrink-0 place-items-center rounded-full text-xs font-bold text-white">
          {group.number}
        </span>
        <span className="min-w-0 flex-1">
          <strong>{group.trip.team_name ? `Fans von ${group.trip.team_name}` : "Andere Fans"}</strong>
          <span className="block text-sm text-slate-600">
            {group.trip.direction === "RETURN" ? "Rückfahrt" : "Hinfahrt"} {group.trip.origin} → {group.trip.destination}
          </span>
          {group.encounters.map((encounter, index) => (
            <span key={index} className="flex justify-between gap-3 text-sm text-slate-800">
              <span>
                ab {encounter.legs[0].origin.name} bis {encounter.legs[encounter.legs.length - 1].destination.name}
                {journeyIds.length > 1 && (
                  <span className="block text-slate-600">in Reiseoption {journeyNumbers(encounter, journeyIds)}</span>
                )}
              </span>
              <span className="shrink-0 tabular-nums">{encounter.coverage.included} von {encounter.coverage.total}</span>
            </span>
          ))}
        </span>
        <span aria-hidden="true">{open ? "▴" : "▾"}</span>
      </button>
      {open && <JourneyOptions group={group} />}
    </li>
  );
}
