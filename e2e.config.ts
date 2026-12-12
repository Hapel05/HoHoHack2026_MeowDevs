import { existsSync } from "node:fs";
import type { E2EConfig } from "e2e";
import { web } from "@e2e-dev/web";
import { gateway } from "ai";

// e2e loads no .env file itself.
const envFile = new URL(".env.local", import.meta.url);
if (existsSync(envFile)) process.loadEnvFile(envFile);

export default {
  // AgentGate ma jeden wspólny stan (reset, zasady, skrzynka), więc testy idą po kolei (contracts/README.md, sekcja 6).
  workers: 1,
  // The Vercel AI Gateway serves the model id and reads AI_GATEWAY_API_KEY, or the OIDC token of a linked Vercel project.
  agents: {
    default: {
      model: gateway("openai/gpt-6-luna-fast"),
      system: "You are a thorough QA agent. Verify every outcome.",
      context:
        "The page is the e2e Store's support chat. Replies come from a live language model, so their wording changes between runs: judge what a reply means, not its words. While the assistant answers, an 'Answering…' line shows and Send is disabled.",
    },
  },
  targets: [
    {
      engine: web(),
      app: {
        url: process.env.APP_URL ?? "http://localhost:3000",
        // The runner starts the dev server, or reuses one already running on that URL.
        // It runs Next through node itself: on Windows, "npm" cannot be spawned without a shell.
        command: {
          executable: process.execPath,
          args: ["node_modules/next/dist/bin/next", "dev"],
          reuseExisting: true,
          log: ".e2e/logs/app.log",
        },
      },
    },
  ],
} satisfies E2EConfig;
