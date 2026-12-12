import { test } from '@e2e-dev/electron';
import { expect } from 'e2e';

test('app opens', { platforms: ['electron'] }, async ({ app, electron }) => {
  await app.open();
  expect(electron.windows().length).toBeGreaterThan(0);
});

// With the model key in the environment, uncomment:
// test('the agent drives a flow', { platforms: ['electron'] }, async ({ app, agent }) => {
//   await app.open();
//   await agent.act('one goal in natural language');
//   await agent.assert('one question about the window');
// });
