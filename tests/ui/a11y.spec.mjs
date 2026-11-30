// WCAG 2.2 AA with axe (MU13): zero violations, nothing allow-listed. Modern pages, then shell pages, then one classic
// page as a control (its findings are the classic UI's, reported, not failed: P0 does not change classic markup).
import { test, expect } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';
import { CLASSIC, MODERN, SHELL, visit } from './pages.mjs';

const TAGS = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'];

function summary(violations) {
  return violations.map((v) => `${v.id}: ${v.help} (${v.nodes.length})\n  ${v.nodes.slice(0, 3).map((n) => n.target.join(' ')).join('\n  ')}`).join('\n');
}

for (const [group, entries, strict] of [['modern', MODERN, true], ['shell', SHELL, true], ['classic', CLASSIC, false]]) {
  test.describe(`axe: ${group}`, () => {
    for (const entry of entries) {
      test(entry.name, async ({ page, context }) => {
        await visit(page, context, entry);
        const results = await new AxeBuilder({ page }).withTags(TAGS).analyze();
        if (strict) {
          expect(results.violations, summary(results.violations)).toEqual([]);
        } else {
          test.info().annotations.push({ type: 'classic findings', description: summary(results.violations) || 'none' });
        }
      });
    }
  });
}
