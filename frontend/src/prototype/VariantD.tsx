// PROTOTYPE (#40): the baseline. TripDetails and EncounterDetails are the built ones, unchanged.
// They only place an Encounter whose Legs equal the user's, so a partial ride would be counted but
// never shown. #41 has to fix that anyway; here the data is bent to it: same Leg as the user's, but
// named after the station where the stretch ends.
import TripDetails from "../components/TripDetails";
import type { Encounter } from "../types";
import { locate, type RideLeg } from "./model";
import type { DetailsProps } from "./parts";

export default function VariantD(props: DetailsProps) {
  const mine = (props.trip?.journeys[0]?.legs ?? []) as RideLeg[];
  const bent = props.encounters?.map((e, i): Encounter => {
    const start = locate(mine, e.legs);
    return {
      ...e,
      other_trip: { ...e.other_trip, id: e.other_trip.id * 100 + i },
      legs: e.legs.map((part, k) => {
        const leg = mine[start + k];
        return { ...leg, destination: { ...leg.destination, name: part.destination.name } };
      }),
    };
  });
  return <TripDetails {...props} encounters={bent ?? null} />;
}
