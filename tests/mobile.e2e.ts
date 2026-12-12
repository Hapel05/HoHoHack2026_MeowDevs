import { test } from '@e2e-dev/mobile';
import { expect } from 'e2e';

test('Settings opens', { platforms: ['android'] }, async ({ app, screen }) => {
  await app.open();
  await expect(screen.getByText('Network & internet')).toBeVisible();
});

// With the model key in the environment, uncomment:
// test('the agent opens Network settings', { platforms: ['android'] }, async ({ agent, app, device }) => {
//   await app.open();
//   await agent.act('open Network & internet settings');
//   await expect(device.locator('id=com.android.settings:id/collapsing_toolbar')).toHaveText('Network & internet');
// });
