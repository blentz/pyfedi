// The keyboard order of the chrome (MU13): the skip link first, then the brand and the mode switch, the rail, and
// the main content; and every focused element shows a focus ring.
import { test, expect } from '@playwright/test';
import { visit } from './pages.mjs';

test('chrome focus order and focus rings', async ({ page, context }) => {
  await visit(page, context, { path: '/ui/styleguide' });
  const order = [];
  for (let i = 0; i < 12; i += 1) {
    await page.keyboard.press('Tab');
    const focused = await page.evaluate(() => {
      const el = document.activeElement;
      const style = getComputedStyle(el);
      const region = el.closest('.m-skip, .m-header, .m-modes, .m-rail, main') ;
      return {
        region: region ? (region.classList.contains('m-skip') ? 'skip' : region.classList.contains('m-modes') ? 'modes'
          : region.classList.contains('m-rail') ? 'rail' : region.tagName === 'MAIN' ? 'main' : 'header') : 'other',
        ring: style.outlineStyle !== 'none' && parseFloat(style.outlineWidth) >= 2,
      };
    });
    order.push(focused);
  }
  expect(order[0].region).toBe('skip');
  const regions = order.map((f) => f.region).filter((r, i, all) => i === 0 || r !== all[i - 1]);
  expect(regions.slice(0, 4)).toEqual(['skip', 'header', 'modes', 'rail']);
  expect(order.every((f) => f.ring), JSON.stringify(order)).toBe(true);
});

test('the skip link moves focus to the main content', async ({ page, context }) => {
  await visit(page, context, { path: '/ui/styleguide' });
  await page.keyboard.press('Tab');
  await page.keyboard.press('Enter');
  await expect(page.locator('#m-main')).toBeFocused();
});
