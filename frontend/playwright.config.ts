import { defineConfig } from "@playwright/test";

const env = { PEERLENS_TEST: "1", NEXT_TELEMETRY_DISABLED: "1" };
const py =
  process.platform === "win32"
    ? ".venv\\Scripts\\python.exe"
    : ".venv/bin/python";
export default defineConfig({
  testDir: "tests/e2e",
  workers: 1,
  timeout: 180_000,
  expect: { timeout: 25000 },
  use: {
    baseURL: "http://127.0.0.1:3100",
    viewport: { width: 1440, height: 900 },
  },
  webServer: [
    {
      cwd: "../backend",
      command: `${py} -m uvicorn app.main:app --port 8100 --no-access-log`,
      url: "http://127.0.0.1:8100/api/v1/health",
      env,
      timeout: 120_000,
    },
    {
      command: "npm run dev -- --port 3100",
      url: "http://127.0.0.1:3100",
      env,
      timeout: 180_000,
    },
  ],
});
