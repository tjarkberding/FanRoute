import { formatTime } from "../germanTime";
import { stretchStart } from "../legSignature";
import type { Encounter, FanOption, Leg } from "../types";

function FanOptionDetails({
  option,
  stretch,
  open,
}: {
  option: FanOption;
  stretch: Leg[];
  open: boolean;
}) {
  const start = option.includes_stretch ? stretchStart(option.legs, stretch) : -1;
  const lastLeg = option.legs[option.legs.length - 1];

  return (
    <details open={open} className="py-2">
      <summary className="cursor-pointer text-slate-800">
        <strong>
          {formatTime(option.departure_time)}
          {lastLeg && ` – ${formatTime(lastLeg.arrival_time)}`}
        </strong>{" "}
        {option.includes_stretch ? "mit gemeinsamer Strecke" : "ohne gemeinsame Strecke"}
      </summary>
      <ul className="mt-2 space-y-1">
        {option.legs.map((leg, index) => {
          const shared = start >= 0 && index >= start && index < start + stretch.length;
          return (
            <li
              key={leg.id}
              className={`border-l-4 py-1 pr-2 pl-3 ${
                shared ? "border-rose-500 bg-white" : "border-slate-300"
              }`}
            >
              <span className="flex flex-wrap justify-between gap-x-3">
                <strong className="text-slate-800">
                  {leg.train_type} {leg.train_number}
                </strong>
                {shared && <span className="text-rose-800">Gemeinsame Strecke</span>}
              </span>
              <span className="block text-slate-700">
                {formatTime(leg.departure_time)} {leg.origin.name}
              </span>
              <span className="block text-slate-700">
                {formatTime(leg.arrival_time)} {leg.destination.name}
              </span>
            </li>
          );
        })}
      </ul>
    </details>
  );
}

export default function EncounterDetails({ encounter }: { encounter: Encounter }) {
  const { other_trip, legs, fan_options, coverage } = encounter;
  const teamLabel = other_trip.team_name ? `Fans von ${other_trip.team_name}` : "Andere Fans";
  const options = [...fan_options].sort(
    (first, second) =>
      new Date(first.departure_time).getTime() -
        new Date(second.departure_time).getTime() || first.id - second.id,
  );
  const firstShared = options.find((option) => option.includes_stretch);

  return (
    <details className="mt-2 rounded-md bg-rose-50 px-3 py-2 text-sm">
      <summary className="cursor-pointer text-rose-900">
        <strong>{teamLabel}</strong> bis {legs[legs.length - 1].destination.name}
      </summary>
      <p className="mt-2 font-medium text-slate-900">
        {other_trip.origin} → {other_trip.destination}
      </p>
      <p className="text-slate-700">
        {coverage.included} von {coverage.total} Fan-Reiseoptionen enthalten diese Strecke.
      </p>
      <div className="mt-2 divide-y divide-rose-200 border-t border-rose-200">
        {options.map((option) => (
          <FanOptionDetails
            key={option.id}
            option={option}
            stretch={legs}
            open={option.id === firstShared?.id}
          />
        ))}
      </div>
    </details>
  );
}
