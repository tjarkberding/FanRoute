import { formatTime } from "../germanTime";
import type { Leg } from "../types";

export default function LegDisplay({ leg, shared = false }: { leg: Leg; shared?: boolean }) {
  return (
    <div className={`rounded-md p-3 ${shared ? "bg-indigo-50 ring-1 ring-indigo-200" : "bg-slate-50"}`}>
      <div className="flex items-center justify-between">
        <span className="font-medium text-slate-800">
          {leg.train_type} {leg.train_number}
        </span>
        {shared && <span className="text-xs text-indigo-700">Gemeinsame Strecke</span>}
      </div>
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
