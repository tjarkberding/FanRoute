// PROTOTYPE (#40), throwaway. Only what every variant needs: the Trip heading and an option's Legs.
import type { ComponentProps, ReactNode } from "react";
import TripDetails from "../components/TripDetails";
import { formatDay, formatTime } from "../germanTime";
import { byFanTrip, first, last, locate, type FanTrip, type RideEncounter, type RideLeg, type RideOption, sharedBy } from "./model";

export type DetailsProps = ComponentProps<typeof TripDetails>;

export function Frame({ props, children }: {
  props: DetailsProps;
  children: (legs: RideLeg[], groups: FanTrip[]) => ReactNode;
}) {
  const { trip, encounters, loading, error } = props;
  if (!trip || error) return <TripDetails {...props} />;
  const groups = byFanTrip((encounters ?? []) as RideEncounter[]);
  const count = encounters?.length ?? 0;
  return (
    <section>
      <div className="flex items-start justify-between gap-4">
        <h2 className="text-xl font-semibold text-slate-900">{trip.origin} → {trip.destination}</h2>
        <button ref={props.deleteButton} type="button" onClick={() => props.onDelete(trip)} disabled={props.deleting}
          className="shrink-0 py-1 text-sm text-slate-600 underline hover:text-slate-900 disabled:opacity-50">
          Fahrt löschen
        </button>
      </div>
      {props.confirmation}
      <p className="text-slate-600">{formatDay(`${trip.travel_date}T12:00:00Z`)}</p>
      <p role="status" className="mt-4 mb-4 text-sm text-slate-700">
        {loading && "Suche Begegnungen…"}
        {encounters && (count === 0
          ? "Keine Begegnungen für diese Fahrt gefunden."
          : `${count} mögliche ${count === 1 ? "Begegnung" : "Begegnungen"} mit ${groups.length} ${groups.length === 1 ? "Fan-Gruppe" : "Fan-Gruppen"}`)}
      </p>
      {children(first(trip.journeys).legs as RideLeg[], groups)}
    </section>
  );
}

export const span = (legs: RideLeg[]) =>
  `${formatTime(first(legs).departure_time)} – ${formatTime(last(legs).arrival_time)}`;
export const changes = (legs: RideLeg[]) =>
  legs.length === 1 ? "direkt" : `${legs.length - 1} ${legs.length === 2 ? "Umstieg" : "Umstiege"}`;

/** An option's Legs. The shared part names its own stations when it is only part of the ride. */
export function OptionLegs({ option, group, accent = "#be123c" }: { option: RideOption; group: FanTrip; accent?: string }) {
  const stretch = sharedBy(option, group)?.legs ?? [];
  const start = stretch.length ? locate(option.legs, stretch) : -1;
  return (
    <ul className="space-y-1 text-sm">
      {option.legs.map((leg, i) => {
        const part = start >= 0 ? stretch[i - start] : undefined;
        const partial = part && (part.origin.id !== leg.origin.id || part.destination.id !== leg.destination.id);
        return (
          <li key={leg.id} style={part && { borderColor: accent }} className={`border-l-4 py-1 pl-3 ${part ? "bg-white" : "border-slate-300"}`}>
            <strong className="text-slate-800">{leg.train_type} {leg.train_number}</strong>
            {part && <span style={{ color: accent }}> · {partial
              ? `gemeinsam ${part.origin.name} → ${part.destination.name}` : "gemeinsame Strecke"}</span>}
            <span className="block text-slate-700">{formatTime(leg.departure_time)} {leg.origin.name}</span>
            <span className="block text-slate-700">{formatTime(leg.arrival_time)} {leg.destination.name}</span>
          </li>
        );
      })}
    </ul>
  );
}
