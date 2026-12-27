import { formatTime } from "../germanTime";
import type { Leg } from "../types";

export default function LegDisplay({ leg }: { leg: Leg }) {
  return (
    <div className="rounded-md bg-slate-50 p-3">
      <span className="font-medium text-slate-800">
        {leg.train_type} {leg.train_number}
      </span>
      <div className="mt-2 flex items-center justify-between text-sm">
        <div className="text-slate-700">
          <div className="font-medium">{leg.origin.name}</div>
          <div className="text-slate-500">{formatTime(leg.departure_time)}</div>
        </div>
        <div className="px-4 text-slate-400">→</div>
        <div className="text-right text-slate-700">
          <div className="font-medium">{leg.destination.name}</div>
          <div className="text-slate-500">{formatTime(leg.arrival_time)}</div>
        </div>
      </div>
    </div>
  );
}
