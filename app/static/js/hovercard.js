// Person hover cards on modern pages. Each name carries an empty `.m-hovercard` that htmx fills from the person's
// preview the first time the pointer rests on the name, and CSS shows it while the pointer is over the name or the
// card (where the device can hover). This module makes it dismissible (WCAG 1.4.13): Escape hides every card until
// the pointer next comes onto a name. Without it the card still shows and hides with the pointer.
export function dismissAll(document) {
    let hidden = 0;
    for (const card of document.querySelectorAll('.m-hovercard')) {
        card.dataset.dismissed = '';
        hidden += 1;
    }
    return hidden;
}

export function restore(target) {
    const name = target && target.closest ? target.closest('.m-name') : null;
    const card = name ? name.querySelector(':scope > .m-hovercard') : null;
    if (!card || !('dismissed' in card.dataset)) {
        return false;
    }
    delete card.dataset.dismissed;
    return true;
}

export function setupHovercards(document) {
    document.addEventListener('keydown', event => {
        if (event.key === 'Escape') {
            dismissAll(document);
        }
    });
    document.addEventListener('mouseover', event => restore(event.target));
}

/* node:coverage disable */
if (typeof window !== 'undefined') {
    setupHovercards(window.document);
}
/* node:coverage enable */
