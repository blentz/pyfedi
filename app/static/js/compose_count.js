// The composer's characters-left count (modern UI P2 task 6). The textarea carries data-count and maxlength; the
// count is drawn hidden and shown by this script. It is announced politely, and only at a few thresholds, so a screen
// reader is not interrupted on every key: 100, 20 and 0 characters left. The server holds the limit.
export const THRESHOLDS = [100, 20, 0];

export function left(textarea) {
    return Number(textarea.getAttribute('maxlength')) - [...textarea.value].length;
}

export function crossed(before, after) {
    return THRESHOLDS.find(mark => before > mark && after <= mark);
}

export function setupCount(document) {
    const textarea = document.querySelector('textarea[data-count]');
    const status = document.getElementById('m-note-left');
    if (!textarea || !status || !textarea.getAttribute('maxlength')) {
        return false;
    }
    const say = n => status.dataset.template.replace('{n}', String(n));
    let last = left(textarea);
    status.hidden = false;
    status.setAttribute('aria-live', 'off');
    status.textContent = say(last);
    textarea.addEventListener('input', () => {
        const now = left(textarea);
        const mark = crossed(last, now);
        status.setAttribute('aria-live', mark === undefined ? 'off' : 'polite');
        status.textContent = say(now);
        status.classList.toggle('m-count-over', now < 0);
        last = now;
    });
    return true;
}

/* node:coverage disable */
if (typeof window !== 'undefined') {
    setupCount(window.document);
    // a fresh composer after posting (htmx swaps it in) is counted too
    window.document.body.addEventListener('htmx:afterSwap', () => setupCount(window.document));
}
/* node:coverage enable */
