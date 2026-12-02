// The keyboard order of the chrome (MU13): the skip link first, then the brand and the mode switch, the header's
// scheme button and site menu, the rail, and the main content; and every focused element shows a focus ring.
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
  expect(regions.slice(0, 5)).toEqual(['skip', 'header', 'modes', 'header', 'rail']);
  expect(order.every((f) => f.ring), JSON.stringify(order)).toBe(true);
});

test('the skip link moves focus to the main content', async ({ page, context }) => {
  await visit(page, context, { path: '/ui/styleguide' });
  await page.keyboard.press('Tab');
  await page.keyboard.press('Enter');
  await expect(page.locator('#m-main')).toBeFocused();
});

// WCAG 2.4.11 on a phone: the sticky tab bar never hides what has focus (scroll-padding-bottom scrolls it clear).
test('focus is never hidden under the phone tab bar', async ({ page, context }) => {
  test.skip(!test.info().project.name.startsWith('phone'), 'the tab bar is a phone layout');
  await visit(page, context, { path: '/post/1' });
  for (let i = 0; i < 40; i += 1) {
    await page.keyboard.press('Tab');
    const hidden = await page.evaluate(() => {
      const el = document.activeElement;
      const rail = document.querySelector('.m-rail');
      // past the page's last link focus leaves the document (the body is active): nothing is focused to hide
      if (!el || el === document.body || !rail || rail.contains(el)) return false;
      const a = el.getBoundingClientRect();
      const b = rail.getBoundingClientRect();
      return a.bottom > b.top + 1 && a.top < b.bottom && a.height > 0;
    });
    expect(hidden, `tab stop ${i} is under the tab bar`).toBe(false);
  }
});

// Microblog mode's Live (modern UI spec §4.2): reached and turned on and off by keyboard alone, its state announced.
test('a timeline goes live and back by keyboard', async ({ page, context }) => {
  await visit(page, context, { path: '/timeline/local', signedIn: true });
  const live = page.locator('#live_link');
  await expect(live).toHaveAccessibleName(/^Live/);
  for (let i = 0; i < 60 && !(await live.evaluate((el) => el === document.activeElement)); i += 1) {
    await page.keyboard.press('Tab');
  }
  await expect(live).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(page).toHaveURL(/\/timeline\/local\?live=1$/);
  await expect(page.locator('#live_status')).toHaveText('Live');
  await expect(page.locator('#live_status')).toHaveAttribute('role', 'status');
  const stop = page.locator('#live_stop');
  for (let i = 0; i < 60 && !(await stop.evaluate((el) => el === document.activeElement)); i += 1) {
    await page.keyboard.press('Tab');
  }
  await expect(stop).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(page).toHaveURL(/\/timeline\/local$/);
  await expect(page.locator('#live_link')).toBeVisible();
});
