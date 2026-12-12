import type { E2EConfig } from 'e2e';
import { web } from '@e2e-dev/web';
import { mobile } from '@e2e-dev/mobile';
import { electron } from '@e2e-dev/electron';
import { gateway } from 'ai';

export default {
  // The Vercel AI Gateway serves the model id and reads AI_GATEWAY_API_KEY, or the OIDC token of a linked Vercel project.
  agents: {
    default: {
      model: gateway('openai/gpt-6-luna-fast'),
      system: 'You are a thorough QA agent. Verify every outcome.',
    },
  },
  targets: [
    {
      engine: web(),
      app: {
        url: process.env.APP_URL ?? 'http://localhost:3000',
        // Or let the runner start the dev server:
        // command: { executable: 'npm', args: ['run', 'dev'] },
      },
    },
    // Replace com.android.settings with your app's package name.
    { name: 'android', engine: mobile({ platform: 'android' }), app: { bundleId: 'com.android.settings' } },
    // appPath is your app's directory or main script.
    { name: 'electron', engine: electron(), app: { appPath: '.' } },
  ],
  workers: 1,
} satisfies E2EConfig;
