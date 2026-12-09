// Starts the Vite dev server, runs e2e-smoke.mjs against it, then stops the server.
import { spawn } from "node:child_process";

const HOST = "127.0.0.1";
const PORT = 5173;
const BASE_URL = process.env.BASE_URL || `http://${HOST}:${PORT}`;

const vite = spawn(
  process.execPath,
  ["node_modules/vite/bin/vite.js", "--host", HOST, "--port", String(PORT), "--strictPort"],
  { stdio: "inherit" },
);
let viteExited = false;
vite.on("exit", () => { viteExited = true; });

async function waitForServer() {
  for (let attempt = 0; attempt < 60; attempt++) {
    if (viteExited) throw new Error("Vite exited before it was ready");
    try {
      if ((await fetch(BASE_URL)).ok) return;
    } catch {
      // not listening yet
    }
    await new Promise((resolve) => setTimeout(resolve, 500));
  }
  throw new Error(`Vite did not answer at ${BASE_URL} within 30 seconds`);
}

let code = 1;
try {
  await waitForServer();
  code = await new Promise((resolve) => {
    spawn(process.execPath, ["e2e-smoke.mjs"], {
      stdio: "inherit",
      env: { ...process.env, BASE_URL },
    }).on("exit", (exitCode) => resolve(exitCode ?? 1));
  });
} catch (error) {
  console.error(error.message);
} finally {
  vite.kill();
}
process.exit(code);
