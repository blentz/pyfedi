const HOST = process.env.UI_TEST_HOST || 'test.piefed.local';

// The pages every check visits. Compatibility-shell pages are listed apart, so their findings are reported apart.
export const MODERN = [
  { name: 'styleguide', path: '/ui/styleguide' },
];
export const SHELL = [
  { name: 'home', path: '/' },
  { name: 'community', path: '/c/woodworking' },
  { name: 'post', path: '/post/1' },
  { name: 'profile', path: '/u/ana' },
];
export const CLASSIC = [
  { name: 'classic-home', path: '/', classic: true },
];

// A page as a visitor sees it; `classic` asks for the classic UI with the switch's cookie.
export async function visit(page, context, entry) {
  if (entry.classic) {
    await context.addCookies([{ name: 'ui', value: 'classic', domain: HOST, path: '/' }]);
  }
  const response = await page.goto(entry.path);
  if (!response || response.status() !== 200) {
    throw new Error(`${entry.path} answered ${response && response.status()}`);
  }
  await page.evaluate(() => document.fonts.ready);
}
