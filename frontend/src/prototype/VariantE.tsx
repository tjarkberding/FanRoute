// PROTOTYPE (#40) E: layout D developed further. One card per Fan group on the Leg, one line per
// Shared stretch; options with a stretch first, the rest folded away.
import { formatTime } from "../germanTime";
import { DIRECTION, first, last, locate, sharedBy, type FanTrip, type RideOption } from "./model";
import { changes, Frame, OptionLegs, span, type DetailsProps } from "./parts";

function Option({ option, group }: { option: RideOption; group: FanTrip }) {
  const shared = sharedBy(option, group);
  return (
    <details>
      <summary className="cursor-pointer py-2 text-slate-800">
        <strong className="tabular-nums">{span(option.legs)}</strong> · {changes(option.legs)}
        {shared && group.encounters.length > 1 && (
          <span className="block pl-4 text-rose-800">
            gemeinsam {first(shared.legs).origin.name} → {last(shared.legs).destination.name}
          </span>
        )}
      </summary>
      <div className="pb-3"><OptionLegs option={option} group={group} /></div>
    </details>
  );
}

function Card({ group }: { group: FanTrip }) {
  const meeting = group.options.filter((o) => sharedBy(o, group));
  const rest = group.options.filter((o) => !sharedBy(o, group));
  return (
    <details className="group/card mt-2 rounded-md bg-rose-50 px-3 py-2 text-sm">
      <summary className="cursor-pointer list-none [&::-webkit-details-marker]:hidden">
        <span className="flex items-start justify-between gap-2">
          <strong className="text-rose-900">{group.team}</strong>
          <span className="flex shrink-0 items-center gap-2">
            <span className="rounded-full border border-rose-300 bg-white px-2 text-rose-900">{DIRECTION[group.direction]}</span>
            <span aria-hidden className="text-rose-900 group-open/card:rotate-180">▾</span>
          </span>
        </span>
        {group.encounters.map((e, i) => (
          <span key={i} className="mt-1.5 flex items-baseline justify-between gap-3 text-slate-800">
            <span>
              {first(e.legs).origin.name} <span className="text-slate-600 tabular-nums">{formatTime(first(e.legs).departure_time)}</span>
              {" → "}
              {last(e.legs).destination.name} <span className="text-slate-600 tabular-nums">{formatTime(last(e.legs).arrival_time)}</span>
            </span>
            <span className="shrink-0 font-medium tabular-nums">{e.coverage.included} von {e.coverage.total}</span>
          </span>
        ))}
      </summary>
      <p className="mt-3 border-t border-rose-200 pt-2 text-slate-700">
        Die Fans fahren {group.origin} → {group.destination}. Mit gemeinsamer Strecke:
      </p>
      <div className="divide-y divide-rose-200">
        {meeting.map((o) => <Option key={o.id} option={o} group={group} />)}
      </div>
      {rest.length > 0 && (
        <details className="border-t border-rose-200">
          <summary className="cursor-pointer py-2 text-slate-700">
            {rest.length} weitere ohne gemeinsame Strecke
          </summary>
          <div className="divide-y divide-rose-200 pl-4">
            {rest.map((o) => <Option key={o.id} option={o} group={group} />)}
          </div>
        </details>
      )}
    </details>
  );
}

export default function VariantE(props: DetailsProps) {
  return (
    <Frame props={props}>
      {(legs, groups) => (
        <ol aria-label="Fahrplan">
          {legs.map((leg, i) => (
            <li key={leg.id} className="grid grid-cols-[3rem_minmax(0,1fr)] gap-x-3">
              <span className="font-medium tabular-nums text-slate-900">{formatTime(leg.departure_time)}</span>
              <span className="font-medium text-slate-900">{leg.origin.name}</span>
              <div className="col-start-2 my-1 border-l-4 border-indigo-400 py-2 pl-3">
                <p className="text-sm text-slate-600">{leg.train_type} {leg.train_number}</p>
                {groups
                  .filter((g) => Math.min(...g.encounters.map((e) => locate(legs, e.legs))) === i)
                  .map((g) => <Card key={g.id} group={g} />)}
              </div>
              <span className="mb-3 tabular-nums text-slate-600">{formatTime(leg.arrival_time)}</span>
              <span className="mb-3 text-slate-600">{leg.destination.name}</span>
            </li>
          ))}
        </ol>
      )}
    </Frame>
  );
}
