import { useState, type ReactNode, type RefObject } from "react";
import { formatDay, formatTime } from "../germanTime";
import { legStops, sharedLegs } from "../sharedStretch";
import type { Encounter, Journey, Trip } from "../types";
import EncounterDetails, { type EncounterGroup } from "./EncounterDetails";

const colours = [
  "#be123c", "#92400e", "#0f766e", "#6d28d9", "#0369a1", "#9d174d",
  "#3f6212", "#4338ca", "#a21caf", "#0e7490", "#b91c1c", "#854d0e",
  "#047857", "#7e22ce", "#1d4ed8", "#9a3412", "#4d7c0f", "#475569",
];

function groupEncounters(encounters: Encounter[]): EncounterGroup[] {
  const groups = new Map<number, EncounterGroup>();
  for (const encounter of encounters) {
    let group = groups.get(encounter.other_trip.id);
    if (!group) {
      const number = groups.size + 1;
      group = { trip: encounter.other_trip, encounters: [], number, colour: colours[(number - 1) % colours.length] };
      groups.set(encounter.other_trip.id, group);
    }
    group.encounters.push(encounter);
  }
  return [...groups.values()];
}

function Timetable({ journey, groups, open, onToggle }: {
  journey: Journey;
  groups: EncounterGroup[];
  open: number | null;
  onToggle: (id: number) => void;
}) {
  const matches = groups.map((group) => group.encounters
    .filter((encounter) => encounter.journey_ids.includes(journey.id))
    .map((encounter) => sharedLegs(journey.legs, encounter.legs))
    .filter((match) => match.length > 0));
  const rows = journey.legs.flatMap((leg, legIndex) => {
    const stops = legStops(leg);
    return stops.flatMap((stop, stopIndex) => {
      const boundaries = matches.flat(2).filter((match) =>
        match.legIndex === legIndex && (match.start === stopIndex || match.end === stopIndex));
      if (stopIndex !== 0 && stopIndex !== stops.length - 1 && !boundaries.length) return [];
      const boarding = stopIndex === 0 || boundaries.some((match) => match.start === stopIndex);
      return [{
        key: `${legIndex}-${stopIndex}`, legIndex, stopIndex,
        time: (boarding ? stop.departure_time ?? stop.arrival_time : stop.arrival_time ?? stop.departure_time)!,
        station: stop.station.name,
        train: stopIndex === 0 ? `${leg.train_type} ${leg.train_number}` : null,
      }];
    });
  });
  // Count each Encounter in every interval it spans, including changes between Legs.
  const overlaps = matches.map((groupMatches) => {
    const intervals = Array<number>(rows.length).fill(0);
    for (const match of groupMatches) {
      const first = match[0];
      const last = match[match.length - 1];
      const start = rows.findIndex((row) => row.legIndex === first.legIndex && row.stopIndex === first.start);
      const end = rows.findIndex((row) => row.legIndex === last.legIndex && row.stopIndex === last.end);
      for (let index = start; index < end; index++) intervals[index]++;
    }
    return intervals;
  });

  return (
    <ol aria-label="Fahrplan">
      {rows.map((row, index) => (
        <li key={row.key} className={`flex gap-3 ${row.train ? "min-h-16" : "min-h-10"}`}>
          <span className="w-12 shrink-0 font-medium tabular-nums text-slate-900">
            {formatTime(row.time)}
          </span>
          <div className="min-w-0 flex-1 border-l-4 border-indigo-400 pl-3">
            <span className="font-medium text-slate-900">{row.station}</span>
            {row.train && <span className="block text-sm text-slate-600">{row.train}</span>}
          </div>
          <div aria-hidden="true" className="flex shrink-0" style={{ width: `${groups.length * 24}px`, maxWidth: "45%" }}>
            {groups.map((group, groupIndex) => {
              const before = index ? overlaps[groupIndex][index - 1] : 0;
              const after = overlaps[groupIndex][index];
              if (!before && !after) return <span key={group.trip.id} className="flex-1" />;
              const from = Math.min(before || after, 3) * 3;
              const to = Math.min(after || before, 3) * 3;
              return (
                <button key={group.trip.id} type="button" tabIndex={-1} onClick={() => onToggle(group.trip.id)}
                  className={`relative min-w-0 flex-1 [container-type:inline-size] ${open !== null && open !== group.trip.id ? "opacity-30" : ""}`}>
                  {after > 0 && (
                    <svg className="absolute top-3 left-0 h-full w-full" viewBox="0 0 24 100" preserveAspectRatio="none">
                      <path fill={group.colour} d={`M ${12 - from} 0 C ${12 - from} 16 ${12 - to} 16 ${12 - to} 32 V 100 H ${12 + to} V 32 C ${12 + to} 16 ${12 + from} 16 ${12 + from} 0 Z`} />
                    </svg>
                  )}
                  {!before && (
                    <span style={{ backgroundColor: group.colour, fontSize: "clamp(7px, 50cqw, 12px)" }} className="absolute top-0 left-1/2 z-10 grid aspect-square w-full max-w-6 -translate-x-1/2 place-items-center rounded-full font-bold text-white">
                      {group.number}
                    </span>
                  )}
                  {!after && before > 0 && (
                    <span style={{ backgroundColor: group.colour, width: `${(to * 2 / 24) * 100}%` }}
                      className="absolute top-3 left-1/2 aspect-2/1 -translate-x-1/2 rounded-b-full" />
                  )}
                </button>
              );
            })}
          </div>
        </li>
      ))}
    </ol>
  );
}

interface TripDetailsProps {
  trip: Trip | null;
  encounters: Encounter[] | null;
  loading: boolean;
  error: string | null;
  deleteButton: RefObject<HTMLButtonElement | null>;
  onDelete: (trip: Trip) => void;
  deleting: boolean;
  confirmation: ReactNode;
}

function encounterSummary(encounters: Encounter[]): string {
  if (encounters.length === 0) return "Keine Begegnungen für diese Fahrt gefunden.";
  const noun = encounters.length === 1 ? "Begegnung" : "Begegnungen";
  return `${encounters.length} mögliche ${noun}:`;
}

export default function TripDetails({
  trip,
  encounters,
  loading,
  error,
  deleteButton,
  onDelete,
  deleting,
  confirmation,
}: TripDetailsProps) {
  const [openGroup, setOpenGroup] = useState<number | null>(null);
  if (!trip) {
    return (
      <div className="rounded-lg border border-slate-200 bg-white p-8 text-center text-slate-500">
        Wähle eine Fahrt aus, um mögliche Begegnungen zu sehen.
      </div>
    );
  }

  const groups = groupEncounters(encounters ?? []);
  const toggleGroup = (id: number) => setOpenGroup((open) => open === id ? null : id);

  return (
    <section>
      <div className="flex items-start justify-between gap-4">
        <h2 className="text-xl font-semibold text-slate-900">
          {trip.origin} → {trip.destination}
        </h2>
        <button
          ref={deleteButton}
          type="button"
          onClick={() => onDelete(trip)}
          disabled={deleting}
          className="shrink-0 py-1 text-sm text-slate-600 underline hover:text-slate-900 disabled:opacity-50"
        >
          Fahrt löschen
        </button>
      </div>
      {confirmation}
      {/* Noon UTC is the same day in Germany. */}
      <p className="text-slate-600">{formatDay(`${trip.travel_date}T12:00:00Z`)}</p>
      {error ? (
        <p role="alert" className="mt-4 rounded-md bg-red-50 p-3 text-red-800">
          Fehler beim Laden: {error}
        </p>
      ) : (
        <p role="status" className="mt-4 text-sm text-slate-700">
          {loading && "Suche Begegnungen…"}
          {encounters && encounterSummary(encounters)}
        </p>
      )}
      {trip.journeys.length === 0 && (
        <p className="mt-4 text-slate-600">Zu dieser Fahrt ist keine Verbindung gespeichert.</p>
      )}
      {trip.journeys.map((journey, index) => (
        <div key={journey.id} className="mt-4">
          {trip.journeys.length > 1 && (
            <h3 className="mb-2 text-sm font-medium text-slate-600">Reiseoption {index + 1}</h3>
          )}
          <Timetable journey={journey} groups={groups} open={openGroup} onToggle={toggleGroup} />
        </div>
      ))}
      {groups.length > 0 && (
        <ul aria-label="Begegnungen" className="mt-3 divide-y divide-slate-200 border-y border-slate-200">
          {groups.map((group) => (
            <EncounterDetails key={group.trip.id} group={group} journeyIds={trip.journeys.map(({ id }) => id)} open={openGroup === group.trip.id} onToggle={() => toggleGroup(group.trip.id)} />
          ))}
        </ul>
      )}
    </section>
  );
}
