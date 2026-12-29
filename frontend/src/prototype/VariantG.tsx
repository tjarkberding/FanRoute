// PROTOTYPE (#40) G: Fan groups first. A list under "Hinfahrt" and "Rückfahrt", each stretch drawn
// on a bar that stands for the user's whole Journey. A group opens its own page, where the options
// lie on a common time axis.
import { useState } from "react";
import { formatTime } from "../germanTime";
import { DIRECTION, first, last, locate, ms, sharedBy, type Direction, type FanTrip, type RideLeg } from "./model";
import { changes, Frame, OptionLegs, span, type DetailsProps } from "./parts";

const HOUR = 3_600_000;
const place = (from: number, to: number, start: number, end: number) => ({
  left: `${((from - start) / (end - start)) * 100}%`, width: `${((to - from) / (end - start)) * 100}%`,
});

function StretchBar({ mine, stretch }: { mine: RideLeg[]; stretch: RideLeg[] }) {
  const start = ms(first(mine).departure_time), end = ms(last(mine).arrival_time);
  return (
    <span aria-hidden className="relative mt-1 block h-2 rounded bg-indigo-200">
      <span className="absolute inset-y-0 rounded bg-rose-600"
        style={place(ms(first(stretch).departure_time), ms(last(stretch).arrival_time), start, end)} />
    </span>
  );
}

function Detail({ group, onBack }: { group: FanTrip; onBack: () => void }) {
  const [open, setOpen] = useState<number | null>(null);
  const start = Math.floor(Math.min(...group.options.map((o) => ms(o.departure_time))) / HOUR) * HOUR;
  const end = Math.ceil(Math.max(...group.options.map((o) => ms(last(o.legs).arrival_time))) / HOUR) * HOUR;
  const ticks: number[] = [];
  for (let t = start; t <= end; t += 2 * HOUR) ticks.push(t);
  return (
    <div>
      <button type="button" onClick={onBack} className="mb-3 font-medium text-indigo-700">← Alle Begegnungen</button>
      <h3 className="text-lg font-semibold text-slate-900">{group.team}</h3>
      <p className="text-slate-600">{DIRECTION[group.direction]} {group.origin} → {group.destination}</p>
      <ul className="mt-2 text-sm text-slate-800">
        {group.encounters.map((e, i) => (
          <li key={i}>{e.coverage.included} von {e.coverage.total} Reiseoptionen: gemeinsam {first(e.legs).origin.name} → {last(e.legs).destination.name}</li>
        ))}
      </ul>
      <div className="mt-5 grid grid-cols-[2.75rem_minmax(0,1fr)] gap-x-2 text-xs text-slate-600">
        <span>Ab</span>
        <span className="relative h-5">
          {ticks.map((t) => (
            <span key={t} className="absolute whitespace-nowrap tabular-nums" style={{ left: `${((t - start) / (end - start)) * 100}%`, transform: t === start ? "" : t === end ? "translateX(-100%)" : "translateX(-50%)" }}>
              {formatTime(new Date(t).toISOString()).slice(0, 2)} Uhr
            </span>
          ))}
        </span>
      </div>
      <ul className="divide-y divide-slate-200 border-y border-slate-200">
        {group.options.map((o) => {
          const shared = sharedBy(o, group);
          return (
            <li key={o.id}>
              <button type="button" aria-expanded={open === o.id} onClick={() => setOpen(open === o.id ? null : o.id)}
                aria-label={`${span(o.legs)}, ${shared ? "mit" : "ohne"} gemeinsame Strecke`}
                className="grid w-full grid-cols-[2.75rem_minmax(0,1fr)] items-center gap-x-2 py-2.5 text-left hover:bg-slate-100">
                <span className={`text-sm tabular-nums ${shared ? "font-semibold text-slate-900" : "text-slate-600"}`}>{formatTime(o.departure_time)}</span>
                <span className="relative h-3">
                  <span className="absolute inset-y-0 rounded bg-slate-300" style={place(ms(o.departure_time), ms(last(o.legs).arrival_time), start, end)} />
                  {shared && <span className="absolute inset-y-0 rounded bg-rose-600" style={place(ms(first(shared.legs).departure_time), ms(last(shared.legs).arrival_time), start, end)} />}
                </span>
              </button>
              {open === o.id && (
                <div className="pb-3">
                  <p className="mb-1 text-sm text-slate-800"><strong>{span(o.legs)}</strong> · {changes(o.legs)}</p>
                  <OptionLegs option={o} group={group} />
                </div>
              )}
            </li>
          );
        })}
      </ul>
      <p className="mt-2 text-sm text-slate-600"><span className="mr-1 inline-block h-2.5 w-5 rounded bg-rose-600" />gemeinsam mit dir</p>
    </div>
  );
}

export default function VariantG(props: DetailsProps) {
  const [openId, setOpenId] = useState<number | null>(null);
  return (
    <Frame props={props}>
      {(legs, groups) => {
        const chosen = groups.find((g) => g.id === openId);
        if (chosen) return <Detail group={chosen} onBack={() => setOpenId(null)} />;
        return (
          <>
            <ol aria-label="Fahrplan" className="space-y-2 rounded-md border border-slate-200 bg-white p-3 text-sm">
              {legs.map((leg, i) => {
                const count = groups.filter((g) => g.encounters.some((e) => locate(legs, e.legs) === i)).length;
                return (
                  <li key={leg.id} className="border-l-4 border-indigo-400 pl-3 text-slate-800">
                    <strong className="tabular-nums">{formatTime(leg.departure_time)}</strong> {leg.origin.name}
                    <span className="block text-slate-600">
                      {leg.train_type} {leg.train_number}
                      {count > 0 && ` · ${count} ${count === 1 ? "Fan-Gruppe" : "Fan-Gruppen"}`}
                    </span>
                    <strong className="tabular-nums">{formatTime(leg.arrival_time)}</strong> {leg.destination.name}
                  </li>
                );
              })}
            </ol>
            {(["there", "back"] as Direction[]).map((direction) => {
              const some = groups.filter((g) => g.direction === direction);
              return some.length > 0 && (
                <section key={direction} className="mt-6">
                  <h3 className="font-semibold text-slate-900">Fans auf der {DIRECTION[direction]}</h3>
                  <ul className="mt-1 divide-y divide-slate-200 border-y border-slate-200">
                    {some.map((g) => (
                      <li key={g.id}>
                        <button type="button" onClick={() => setOpenId(g.id)} className="w-full py-3 text-left hover:bg-slate-100">
                          <span className="flex justify-between gap-3"><strong className="text-slate-900">{g.team}</strong><span aria-hidden>›</span></span>
                          {g.encounters.map((e, i) => (
                            <span key={i} className="mt-2 block text-sm text-slate-800">
                              <span className="flex justify-between gap-3">
                                <span>{first(e.legs).origin.name} → {last(e.legs).destination.name}</span>
                                <span className="shrink-0 tabular-nums">{e.coverage.included} von {e.coverage.total}</span>
                              </span>
                              <StretchBar mine={legs} stretch={e.legs} />
                            </span>
                          ))}
                        </button>
                      </li>
                    ))}
                  </ul>
                </section>
              );
            })}
          </>
        );
      }}
    </Frame>
  );
}
