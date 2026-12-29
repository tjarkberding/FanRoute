// PROTOTYPE for issue #40 (partial rides: #41), throwaway: never merge into main.
// Question: how should Encounters look with real data (up to 15 options, the same Fan group twice,
// partial rides, Hinfahrt/Rückfahrt)? Four variants of the Trip details inside the real page:
// ?variant=D|E|F|G, ?trip=1..4, ?phone=1. Mock data only. Run: npm run prototype
import { useEffect, useRef, useState } from "react";
import App from "../App";
import { installMockApi } from "./mock";
import VariantD from "./VariantD";
import VariantE from "./VariantE";
import VariantF from "./VariantF";
import VariantG from "./VariantG";

const VARIANTS = {
  D: { name: "Layout D, wie gebaut", View: VariantD },
  E: { name: "Karte je Fan-Gruppe", View: VariantE },
  F: { name: "Linien im Fahrplan", View: VariantF },
  G: { name: "Fan-Gruppen zuerst", View: VariantG },
};
type Key = keyof typeof VARIANTS;
const KEYS = Object.keys(VARIANTS) as Key[];
const TRIPS = ["Hinfahrt, 3 Fan-Gruppen", "Rückfahrt mit Umstieg", "Hin- und Rückfahrt gemischt", "Keine Begegnungen"];
interface View { variant: Key; trip: number }

function readView(): View {
  const q = new URLSearchParams(location.search);
  const variant = q.get("variant") as Key, trip = Number(q.get("trip"));
  return { variant: KEYS.includes(variant) ? variant : "D", trip: TRIPS[trip - 1] ? trip : 1 };
}

const isPage = new URLSearchParams(location.search).has("page");
if (isPage) installMockApi();

// The page runs in an iframe, so phone width triggers the real breakpoints and the bar never
// covers the design.
export default function Prototype() {
  return isPage ? <Page /> : <Shell />;
}

function onArrow(event: KeyboardEvent, step: (by: number) => void) {
  if ((event.target as HTMLElement).closest("input, textarea, select, [contenteditable]")) return;
  if (event.key === "ArrowLeft") step(-1);
  if (event.key === "ArrowRight") step(1);
}

function Shell() {
  const [view, setView] = useState(readView);
  const [phone, setPhone] = useState(new URLSearchParams(location.search).has("phone"));
  const frame = useRef<HTMLIFrameElement>(null);
  const [src] = useState(() => `/?variant=${view.variant}&trip=${view.trip}&page=1`);
  const [ready, setReady] = useState(0);
  const step = (by: number) => setView((old) => ({
    ...old, variant: KEYS[(KEYS.indexOf(old.variant) + by + KEYS.length) % KEYS.length],
  }));

  useEffect(() => {
    history.replaceState(null, "", `/?variant=${view.variant}&trip=${view.trip}${phone ? "&phone=1" : ""}`);
    frame.current?.contentWindow?.postMessage({ view }, location.origin);
  }, [view, phone, ready]);
  useEffect(() => {
    const key = (e: KeyboardEvent) => onArrow(e, step);
    const message = (e: MessageEvent) => {
      if (e.origin !== location.origin) return;
      // Changes made while the page was still loading are sent again.
      if (e.data?.ready) setReady((n) => n + 1);
      if (typeof e.data?.step === "number") step(e.data.step);
      if (typeof e.data?.trip === "number")
        setView((old) => (old.trip === e.data.trip ? old : { ...old, trip: e.data.trip }));
    };
    addEventListener("keydown", key);
    addEventListener("message", message);
    return () => { removeEventListener("keydown", key); removeEventListener("message", message); };
  }, []);

  return (
    <div className="flex h-dvh flex-col bg-slate-300">
      <iframe ref={frame} src={src} title="Prototyp-Seite"
        className={`min-h-0 flex-1 bg-white ${phone ? "mx-auto my-3 max-h-[844px] w-[390px] max-w-full rounded-xl" : "w-full"}`} />
      <div className="flex flex-wrap items-center justify-center gap-x-4 gap-y-1 bg-black px-3 py-2 text-sm text-white">
        <span className="flex items-center gap-1">
          <button onClick={() => step(-1)} aria-label="Vorherige Variante" className="px-3 py-1.5">←</button>
          <strong className="min-w-52 text-center">{view.variant} ({VARIANTS[view.variant].name})</strong>
          <button onClick={() => step(1)} aria-label="Nächste Variante" className="px-3 py-1.5">→</button>
        </span>
        <label>Fahrt{" "}
          <select value={view.trip} className="rounded bg-slate-800 px-2 py-1.5 text-white"
            onChange={(e) => setView({ ...view, trip: Number(e.target.value) })}>
            {TRIPS.map((name, i) => <option key={name} value={i + 1}>{name}</option>)}
          </select>
        </label>
        <label className="flex items-center gap-1.5">
          <input type="checkbox" checked={phone} onChange={(e) => setPhone(e.target.checked)} /> Handy
        </label>
      </div>
    </div>
  );
}

const LIST = '[aria-label="Deine Fahrt"] button[aria-pressed]';
const listButtons = () => [...document.querySelectorAll<HTMLButtonElement>(LIST)];
// Deleting a Trip shifts the list, so a Trip is found by its route, not its position.
const ROUTES = ["Dortmund → München", "München → Dortmund", "Mannheim → Dortmund", "Münster → Bremen"];

function Page() {
  const [view, setView] = useState(readView);
  useEffect(() => {
    const message = (e: MessageEvent) => {
      if (e.origin === location.origin && e.data?.view) setView(e.data.view);
    };
    const key = (e: KeyboardEvent) => onArrow(e, (step) => parent.postMessage({ step }, location.origin));
    const click = (e: MouseEvent) => {
      const button = (e.target as HTMLElement).closest(LIST);
      const trip = ROUTES.findIndex((route) => button?.textContent?.includes(route)) + 1;
      if (e.isTrusted && trip) parent.postMessage({ trip }, location.origin);
    };
    addEventListener("message", message);
    addEventListener("keydown", key);
    addEventListener("click", click);
    parent.postMessage({ ready: true }, location.origin);
    return () => {
      removeEventListener("message", message);
      removeEventListener("keydown", key);
      removeEventListener("click", click);
    };
  }, []);
  // The real App has no way to preselect a Trip, so press its button once the list is there.
  useEffect(() => {
    const timer = setInterval(() => {
      if (listButtons().length === 0) return;
      clearInterval(timer);
      const button = listButtons().find((b) => b.textContent?.includes(ROUTES[view.trip - 1]));
      if (button?.getAttribute("aria-pressed") === "false") button.click();
    }, 50);
    return () => clearInterval(timer);
  }, [view.trip]);
  return <App Details={VARIANTS[view.variant].View} />;
}
