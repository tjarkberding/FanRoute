import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import App from "./App.tsx";
import "./index.css";

const root = createRoot(document.getElementById("root")!);

// PROTOTYPE (#40): dev only, reached through ?variant=
if (import.meta.env.DEV && new URLSearchParams(location.search).has("variant")) {
  const { default: Prototype } = await import("./prototype/Prototype.tsx");
  root.render(<Prototype />);
} else {
  root.render(
    <StrictMode>
      <App />
    </StrictMode>
  );
}
