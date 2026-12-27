// PROTOTYPE for issue #22, throwaway: never merge into main.
// Question: how should the page hold the search form, the Journeys found, the Trip list and the
// Encounters, and what happens to Journeys that have already departed?
// Variants on the existing page via ?variant=A|B|C, D combines them after feedback; every state via ?state=, the treatment
// of departed Journeys via ?departed=, phone width via ?phone=1. Run: npm run prototype
import { useEffect, useRef, useState } from "react";
import VariantA from "./VariantA";
import VariantB from "./VariantB";
import VariantC from "./VariantC";
import VariantD from "./VariantD";
import {
  DEPARTED_MODES, SCENARIOS, usePlanner, type DepartedMode, type Scenario,
} from "./usePlanner";

const VARIANTS = {
  A: { name: "Liste + Arbeitsbereich", View: VariantA },
  B: { name: "Suchleiste + Abfahrtstafel", View: VariantB },
  C: { name: "Fahrplan + Suchfenster", View: VariantC },
  D: { name: "Kombination", View: VariantD },
};
type Key = keyof typeof VARIANTS;
const KEYS = Object.keys(VARIANTS) as Key[];
interface View { variant: Key; state: Scenario; departed: DepartedMode }

function readView(): View {
  const q = new URLSearchParams(location.search);
  const pick = <T extends string>(name: string, options: object, fallback: T) => {
    const value = q.get(name);
    return (value && value in options ? value : fallback) as T;
  };
  return {
    variant: pick<Key>("variant", VARIANTS, "D"),
    state: pick<Scenario>("state", SCENARIOS, "start"),
    departed: pick<DepartedMode>("departed", DEPARTED_MODES, "mark"),
  };
}

// The page runs in an iframe, so phone width triggers the real breakpoints and the bar never
// covers the design.
export default function Prototype() {
  return new URLSearchParams(location.search).has("page") ? <Page /> : <Shell />;
}

function onArrow(event: KeyboardEvent, step: (by: number) => void) {
  const target = event.target as HTMLElement;
  if (target.closest("input, textarea, select, [contenteditable]")) return;
  if (event.key === "ArrowLeft") step(-1);
  if (event.key === "ArrowRight") step(1);
}

function Shell() {
  const [view, setView] = useState(readView);
  const [phone, setPhone] = useState(new URLSearchParams(location.search).has("phone"));
  const [reset, setReset] = useState(0);
  const frame = useRef<HTMLIFrameElement>(null);
  const [src] = useState(() => `/?${new URLSearchParams({ ...view, page: "1" })}`);
  const step = (by: number) => setView((old) => ({
    ...old, variant: KEYS[(KEYS.indexOf(old.variant) + by + KEYS.length) % KEYS.length],
  }));

  useEffect(() => {
    const q = new URLSearchParams({ ...view, ...(phone ? { phone: "1" } : {}) });
    history.replaceState(null, "", `/?${q}`);
    frame.current?.contentWindow?.postMessage({ view, reset }, location.origin);
  }, [view, phone, reset]);
  useEffect(() => {
    const key = (e: KeyboardEvent) => onArrow(e, step);
    const message = (e: MessageEvent) => {
      if (e.origin === location.origin && typeof e.data?.step === "number") step(e.data.step);
    };
    addEventListener("keydown", key);
    addEventListener("message", message);
    return () => { removeEventListener("keydown", key); removeEventListener("message", message); };
  }, []);

  const select = "max-w-52 rounded bg-slate-800 px-2 py-1.5 text-white";
  return (
    <div className="flex h-dvh flex-col bg-slate-300">
      <iframe ref={frame} src={src} title="Prototyp-Seite"
        className={`min-h-0 flex-1 bg-white ${phone
          ? "mx-auto my-3 max-h-[844px] w-[390px] rounded-xl" : "w-full"}`} />
      <div className="flex flex-wrap items-center justify-center gap-x-4 gap-y-2 bg-black px-3 py-2 text-sm text-white">
        <span className="flex items-center gap-1">
          <button onClick={() => step(-1)} aria-label="Vorherige Variante" className="px-3 py-1.5">←</button>
          <strong className="min-w-56 text-center">{view.variant} ({VARIANTS[view.variant].name})</strong>
          <button onClick={() => step(1)} aria-label="Nächste Variante" className="px-3 py-1.5">→</button>
        </span>
        <label>Zustand{" "}
          <select value={view.state} className={select}
            onChange={(e) => setView({ ...view, state: e.target.value as Scenario })}>
            {Object.entries(SCENARIOS).map(([k, label]) => <option key={k} value={k}>{label}</option>)}
          </select>
        </label>
        <button onClick={() => setReset(reset + 1)} className="underline">Zurücksetzen</button>
        <label>Abgefahrene{" "}
          <select value={view.departed} className={select}
            onChange={(e) => setView({ ...view, departed: e.target.value as DepartedMode })}>
            {Object.entries(DEPARTED_MODES).map(([k, label]) => <option key={k} value={k}>{label}</option>)}
          </select>
        </label>
        <label className="flex items-center gap-1.5">
          <input type="checkbox" checked={phone} onChange={(e) => setPhone(e.target.checked)} /> Handy
        </label>
        <span className="text-slate-300">Uhr steht auf 14:20</span>
      </div>
    </div>
  );
}

function Page() {
  const [{ view, reset }, setMessage] = useState(() => ({ view: readView(), reset: 0 }));
  useEffect(() => {
    const message = (e: MessageEvent) => {
      if (e.origin === location.origin && e.data?.view) setMessage(e.data);
    };
    const key = (e: KeyboardEvent) =>
      onArrow(e, (step) => parent.postMessage({ step }, location.origin));
    addEventListener("message", message);
    addEventListener("keydown", key);
    return () => { removeEventListener("message", message); removeEventListener("keydown", key); };
  }, []);
  return <Stage key={`${view.state}-${reset}`} view={view} />;
}

// State survives switching the variant, so the same moment can be compared across layouts.
function Stage({ view }: { view: View }) {
  const planner = usePlanner(view.state, view.departed);
  const { View } = VARIANTS[view.variant];
  return (
    <div className="flex min-h-screen flex-col bg-slate-50">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto max-w-6xl px-4 py-4">
          <h1 className="text-xl font-bold text-slate-900">FanRoute</h1>
        </div>
      </header>
      <div className="flex-1"><View p={planner} /></div>
      <footer className="border-t border-slate-200 bg-white px-4 py-4 text-center text-sm text-slate-500">
        Fahrplandaten: Transitous · Kartendaten © OpenStreetMap-Mitwirkende
      </footer>
    </div>
  );
}
