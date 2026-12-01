// Text size buttons on the modern settings page (classic's "Increase font size" and "Decrease font size"). The size
// is a multiple of the browser's default, kept in the `fontSize` cookie that the server reads back for every page
// (app/ui.py viewer_font_scale, which ignores anything outside 0.5 to 3). The buttons are drawn hidden and only this
// script shows them: without it the browser's own zoom does the same job.
export const STEP = 0.1;
export const MIN = 0.5;
export const MAX = 3;
const YEAR = 60 * 60 * 24 * 365;

export function current(document, getComputedStyle) {
    const px = parseFloat(getComputedStyle(document.documentElement).fontSize);
    return Number.isFinite(px) && px > 0 ? px / 16 : 1;
}

export function next(size, direction) {
    const stepped = Math.round((size + direction * STEP) * 100) / 100;
    return Math.min(MAX, Math.max(MIN, stepped));
}

export function apply(document, size) {
    if (size === null) {
        document.documentElement.style.fontSize = '';
        document.cookie = 'fontSize=; max-age=0; path=/; SameSite=Lax';
        return;
    }
    document.documentElement.style.fontSize = `${Math.round(size * 10000) / 100}%`;
    document.cookie = `fontSize=${size}; max-age=${YEAR}; path=/; SameSite=Lax`;
}

export function describe(status, size) {
    return status.dataset.template.replace('{n}', String(Math.round(size * 100)));
}

export function setupFontSize(document, getComputedStyle) {
    const box = document.querySelector('.font_size');
    if (!box) {
        return false;
    }
    const status = box.querySelector('[aria-live]');
    box.hidden = false;
    for (const button of box.querySelectorAll('button[data-step]')) {
        button.addEventListener('click', () => {
            const step = Number(button.dataset.step);
            const size = step === 0 ? null : next(current(document, getComputedStyle), step);
            apply(document, size);
            status.textContent = describe(status, size === null ? 1 : size);
        });
    }
    return true;
}

/* node:coverage disable */
if (typeof window !== 'undefined') {
    setupFontSize(window.document, window.getComputedStyle.bind(window));
}
/* node:coverage enable */
