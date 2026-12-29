// PROTOTYPE (#40) F: the timetable itself shows who is on board. Each Fan group is a line running
// beside the user's stops, from where they meet to where they part. Options are time tiles.
import { useState } from "react";
import { formatTime } from "../germanTime";
import { DIRECTION, first, last, locate, ms, sharedBy, type FanTrip, type RideLeg } from "./model";
import { changes, Frame, OptionLegs, span, type DetailsProps } from "./parts";

const LINES = ["bg-rose-600", "bg-amber-600", "bg-teal-700", "bg-violet-700", "bg-sky-700"];
const line = (i: number) => LINES[i % LINES.length];

/** The part of the group's stretches on this Leg, as [from, to] in ms with its Coverage. */
function onLeg(group: FanTrip, legs: RideLeg[], index: number) {
  return group.encounters.flatMap((e) => {
    const part = e.legs[index - locate(legs, e.legs)];
    return part ? [{ from: ms(part.departure_time), to: ms(part.arrival_time), part, included: e.coverage.included }] : [];
  });
}

function LegRows({ legs, index, groups, open, onOpen }: {
  legs: RideLeg[]; index: number; groups: FanTrip[]; open: number | null; onOpen: (id: number) => void;
}) {
  const leg = legs[index];
  const parts = groups.map((g) => onLeg(g, legs, index));
  const ends = new Set([leg.origin.id, leg.destination.id,
    ...parts.flat().flatMap(({ part }) => [part.origin.id, part.destination.id])]);
  const stops = leg.stops.filter((s) => ends.has(s.station.id));
  return (
    <li>
      <ol>
        {stops.map((stop, row) => {
          const isLast = row === stops.length - 1;
          const isEnd = row === 0 || isLast;
          const next = stops[row + 1];
          return (
            <li key={stop.station.id} className={`flex gap-3 ${isLast ? "pb-3" : "min-h-14"}`}>
              <span className={`w-11 shrink-0 tabular-nums ${isEnd ? "font-medium text-slate-900" : "text-sm text-slate-600"}`}>
                {formatTime((isLast ? stop.arrival : stop.departure)!)}
              </span>
              <span aria-hidden className="relative w-3 shrink-0">
                {!isLast && <span className="absolute top-3 -bottom-3 left-1 w-1 bg-indigo-400" />}
                <span className={`absolute top-1.5 left-0 size-3 rounded-full border-2 border-indigo-500 ${isEnd ? "bg-indigo-500" : "bg-white"}`} />
              </span>
              <span className="min-w-0 flex-1">
                <span className={isEnd ? "font-medium text-slate-900" : "text-sm text-slate-700"}>{stop.station.name}</span>
                {row === 0 && <span className="block text-sm text-slate-600">{leg.train_type} {leg.train_number}</span>}
              </span>
              <span className="flex shrink-0">
                {groups.map((g, i) => {
                  const here = next ? parts[i].filter((p) => p.from <= ms(stop.departure!) && p.to >= ms(next.arrival!)) : [];
                  const before = row > 0 && parts[i].some((p) => p.from < ms(stop.arrival!) && p.to >= ms(stop.arrival!));
                  const most = Math.max(...g.encounters.map((e) => e.coverage.included));
                  const included = Math.max(0, ...here.map((p) => p.included));
                  const starts = here.length > 0 && !before;
                  return (
                    <button key={g.id} type="button" tabIndex={-1} aria-hidden onClick={() => onOpen(g.id)}
                      className={`relative w-7 ${open !== null && open !== g.id ? "opacity-35" : ""}`}>
                      {here.length > 0 && (
                        <span className={`absolute top-3 -bottom-3 left-1/2 -translate-x-1/2 ${line(i)} ${included < most ? "w-1" : "w-2.5"}`} />
                      )}
                      {starts && <span className={`absolute top-0.5 left-0.5 z-10 grid size-6 place-items-center rounded-full text-xs font-bold text-white ${line(i)}`}>{i + 1}</span>}
                      {before && here.length === 0 && <span className={`absolute top-2.5 left-1.5 z-10 h-1 w-4 ${line(i)}`} />}
                    </button>
                  );
                })}
              </span>
            </li>
          );
        })}
      </ol>
    </li>
  );
}

function Tiles({ group }: { group: FanTrip }) {
  const [chosen, setChosen] = useState(() => group.options.find((o) => sharedBy(o, group)) ?? group.options[0]);
  return (
    <div className="mt-3">
      <p className="mb-2 text-sm text-slate-700">Abfahrten der Fans. <span className="text-rose-800">Rot: mit gemeinsamer Strecke.</span></p>
      <div className="grid grid-cols-5 gap-1.5 sm:grid-cols-8">
        {group.options.map((o) => {
          const shared = Boolean(sharedBy(o, group));
          return (
            <button key={o.id} type="button" aria-pressed={o === chosen} onClick={() => setChosen(o)}
              aria-label={`${formatTime(o.departure_time)}, ${shared ? "mit" : "ohne"} gemeinsame Strecke`}
              className={`rounded py-2 text-sm tabular-nums ${shared ? "bg-rose-700 font-semibold text-white" : "bg-slate-200 text-slate-700"} ${o === chosen ? "outline-2 outline-offset-1 outline-slate-900" : ""}`}>
              {formatTime(o.departure_time)}
            </button>
          );
        })}
      </div>
      <p className="mt-3 mb-1 text-sm text-slate-800"><strong>{span(chosen.legs)}</strong> · {changes(chosen.legs)}</p>
      <OptionLegs option={chosen} group={group} />
    </div>
  );
}

export default function VariantF(props: DetailsProps) {
  const [open, setOpen] = useState<number | null>(null);
  const toggle = (id: number) => setOpen((old) => (old === id ? null : id));
  return (
    <Frame props={props}>
      {(legs, groups) => (
        <>
          <ol aria-label="Fahrplan">
            {legs.map((leg, i) => <LegRows key={leg.id} legs={legs} index={i} groups={groups} open={open} onOpen={toggle} />)}
          </ol>
          {groups.some((g) => g.encounters.length > 1) && (
            <p className="text-sm text-slate-600">Dünne Linie: nur bei einem Teil dieser Reiseoptionen.</p>
          )}
          <ul className="mt-3 divide-y divide-slate-200 border-y border-slate-200">
            {groups.map((g, i) => (
              <li key={g.id} className="py-3">
                <button type="button" aria-expanded={open === g.id} onClick={() => toggle(g.id)} className="flex w-full gap-3 text-left">
                  <span className={`grid size-6 shrink-0 place-items-center rounded-full text-xs font-bold text-white ${line(i)}`}>{i + 1}</span>
                  <span className="min-w-0 flex-1">
                    <strong className="text-slate-900">{g.team}</strong>
                    <span className="block text-sm text-slate-600">{DIRECTION[g.direction]} {g.origin} → {g.destination}</span>
                    {g.encounters.map((e, k) => (
                      <span key={k} className="flex justify-between gap-3 text-sm text-slate-800">
                        <span>ab {first(e.legs).origin.name} bis {last(e.legs).destination.name}</span>
                        <span className="shrink-0 tabular-nums">{e.coverage.included} von {e.coverage.total}</span>
                      </span>
                    ))}
                  </span>
                  <span aria-hidden className={open === g.id ? "rotate-180 self-start" : "self-start"}>▾</span>
                </button>
                {open === g.id && <Tiles group={g} />}
              </li>
            ))}
          </ul>
        </>
      )}
    </Frame>
  );
}
