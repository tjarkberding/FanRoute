// PROTOTYPE (#40) F: the timetable itself shows who is on board. Each Fan group is a line running
// beside the user's stops, from where they meet to where they part. Options are time tiles.
import { useState } from "react";
import { formatTime } from "../germanTime";
import { DIRECTION, first, last, locate, ms, sharedBy, type FanTrip, type RideLeg } from "./model";
import { changes, Frame, OptionLegs, span, type DetailsProps } from "./parts";

const COLOURS = ["#e11d48", "#b45309", "#0f766e", "#6d28d9", "#0369a1"];
const colour = (i: number) => COLOURS[i % COLOURS.length];
const LANE = 28;
/** Every line has the same thickness for one Encounter and grows with each one that overlaps it. */
const thickness = (count: number) => 6 * Math.min(count, 3);

interface Row {
  key: string; leg: RideLeg; name: string; time: string; isStart: boolean; isEnd: boolean;
  /** Per Fan group: how many of its Encounters cover the way from this row to the next. */
  counts: number[];
}

/** The user's stops: the ends of each Leg, and where fans board or alight in between. */
function timetable(legs: RideLeg[], groups: FanTrip[]): Row[] {
  return legs.flatMap((leg, index) => {
    const parts = groups.map((g) => g.encounters.flatMap((e) => e.legs[index - locate(legs, e.legs)] ?? []));
    const boards = new Set(parts.flat().map((p) => p.origin.id));
    const alights = new Set(parts.flat().map((p) => p.destination.id));
    const stops = leg.stops.filter((s, i) =>
      i === 0 || i === leg.stops.length - 1 || boards.has(s.station.id) || alights.has(s.station.id));
    return stops.map((stop, i): Row => {
      const isEnd = i === stops.length - 1;
      return {
        key: `${leg.id}-${stop.station.id}`, leg, name: stop.station.name, isStart: i === 0, isEnd,
        time: (isEnd || (i > 0 && !boards.has(stop.station.id)) ? stop.arrival : stop.departure)!,
        counts: groups.map((g, k) => isEnd
          // Between two trains: Encounters that continue across the change.
          ? g.encounters.filter((e) => {
              const at = index - locate(legs, e.legs);
              return e.legs[at] && e.legs[at + 1];
            }).length
          : parts[k].filter((p) =>
              ms(p.departure_time) <= ms(stop.departure!) && ms(p.arrival_time) >= ms(stops[i + 1].arrival!)).length),
      };
    });
  });
}

/** One row of a line. Its width flows from the previous row's into its own. */
function LanePiece({ from, to, fill }: { from: number; to: number; fill: string }) {
  const mid = LANE / 2, a = thickness(from) / 2, b = thickness(to) / 2;
  return (
    <svg aria-hidden viewBox={`0 0 ${LANE} 100`} preserveAspectRatio="none"
      className="absolute top-3 left-0 h-full w-full" fill={fill}>
      <path d={`M${mid - a} 0 C${mid - a} 40 ${mid - b} 40 ${mid - b} 80 V100 H${mid + b} V80 C${mid + b} 40 ${mid + a} 40 ${mid + a} 0 Z`} />
    </svg>
  );
}

function Lane({ number, before, count, faded, onOpen }: {
  number: number; before: number; count: number; faded: boolean; onOpen: () => void;
}) {
  const fill = colour(number - 1), end = thickness(before);
  if (before === 0 && count === 0) return <span style={{ width: LANE }} />;
  return (
    // The list below offers the same action to keyboards and screen readers.
    <button type="button" tabIndex={-1} aria-hidden onClick={onOpen} style={{ width: LANE }}
      className={`relative ${faded ? "opacity-35" : ""}`}>
      {count > 0 && <LanePiece from={before || count} to={count} fill={fill} />}
      {before === 0 && (
        <span style={{ background: fill }}
          className="absolute top-0 left-0.5 z-10 grid size-6 place-items-center rounded-full text-xs font-bold text-white">
          {number}
        </span>
      )}
      {count === 0 && (
        <span className="absolute top-3 rounded-b-full"
          style={{ background: fill, width: end, height: end / 2, left: (LANE - end) / 2 }} />
      )}
    </button>
  );
}

function Timetable({ legs, groups, open, onOpen }: {
  legs: RideLeg[]; groups: FanTrip[]; open: number | null; onOpen: (id: number) => void;
}) {
  const rows = timetable(legs, groups);
  return (
    <ol aria-label="Fahrplan">
      {rows.map((row, r) => {
        const main = row.isStart || row.isEnd;
        return (
          <li key={row.key} className={`flex gap-3 ${row.isEnd ? "min-h-9" : "min-h-14"}`}>
            <span className={`w-11 shrink-0 tabular-nums ${main ? "font-medium text-slate-900" : "text-sm leading-6 text-slate-600"}`}>
              {formatTime(row.time)}
            </span>
            <span aria-hidden className="relative w-3 shrink-0">
              {!row.isEnd && <span className="absolute top-3 -bottom-3 left-1 w-1 bg-indigo-400" />}
              <span className={`absolute top-1.5 left-0 size-3 rounded-full border-2 border-indigo-500 ${main ? "bg-indigo-500" : "bg-white"}`} />
            </span>
            <span className="min-w-0 flex-1">
              <span className={main ? "font-medium text-slate-900" : "text-sm leading-6 text-slate-700"}>{row.name}</span>
              {row.isStart && <span className="block text-sm text-slate-600">{row.leg.train_type} {row.leg.train_number}</span>}
            </span>
            <span className="flex shrink-0">
              {groups.map((g, i) => (
                <Lane key={g.id} number={i + 1} before={rows[r - 1]?.counts[i] ?? 0} count={row.counts[i]}
                  faded={open !== null && open !== g.id} onOpen={() => onOpen(g.id)} />
              ))}
            </span>
          </li>
        );
      })}
    </ol>
  );
}

function Tiles({ group, accent }: { group: FanTrip; accent: string }) {
  const [chosen, setChosen] = useState(() => group.options.find((o) => sharedBy(o, group)) ?? group.options[0]);
  return (
    <div className="mt-3">
      <p className="mb-2 text-sm text-slate-700">Abfahrten der Fans. <span style={{ color: accent }}>Farbig: mit gemeinsamer Strecke.</span></p>
      <div className="grid grid-cols-5 gap-1.5 sm:grid-cols-8">
        {group.options.map((o) => {
          const shared = Boolean(sharedBy(o, group));
          return (
            <button key={o.id} type="button" aria-pressed={o === chosen} onClick={() => setChosen(o)}
              aria-label={`${formatTime(o.departure_time)}, ${shared ? "mit" : "ohne"} gemeinsame Strecke`}
              style={shared ? { background: accent } : undefined}
              className={`rounded py-2 text-sm tabular-nums ${shared ? "font-semibold text-white" : "bg-slate-200 text-slate-700"} ${o === chosen ? "outline-2 outline-offset-1 outline-slate-900" : ""}`}>
              {formatTime(o.departure_time)}
            </button>
          );
        })}
      </div>
      <p className="mt-3 mb-1 text-sm text-slate-800"><strong>{span(chosen.legs)}</strong> · {changes(chosen.legs)}</p>
      <OptionLegs option={chosen} group={group} accent={accent} />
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
          <Timetable legs={legs} groups={groups} open={open} onOpen={toggle} />
          {groups.some((g) => g.encounters.length > 1) && (
            <p className="text-sm text-slate-600">Wo eine Linie dicker ist, fahren mehr Reiseoptionen derselben Fan-Gruppe mit.</p>
          )}
          <ul className="mt-3 divide-y divide-slate-200 border-y border-slate-200">
            {groups.map((g, i) => (
              <li key={g.id} className="py-3">
                <button type="button" aria-expanded={open === g.id} onClick={() => toggle(g.id)} className="flex w-full gap-3 text-left">
                  <span style={{ background: colour(i) }} className="grid size-6 shrink-0 place-items-center rounded-full text-xs font-bold text-white">{i + 1}</span>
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
                {open === g.id && <Tiles group={g} accent={colour(i)} />}
              </li>
            ))}
          </ul>
        </>
      )}
    </Frame>
  );
}
