// "Find a setting" on the settings page (usability M12). The page has five sections and some 40 settings; typing
// narrows it to the settings whose label or hint holds every word typed, hiding the rest and any section left
// empty, and says how many match. A hint (`.field_hint`) goes with the field before it. The box is drawn hidden and
// only this script shows it, and Enter in it does not send the settings form.
export function groupsOf(section) {
    const groups = [];
    for (const child of section.children) {
        if (/^H[1-6]$/.test(child.tagName)) {
            continue;
        }
        if (child.classList.contains('field_hint') && groups.length) {
            groups[groups.length - 1].push(child);
        } else {
            groups.push([child]);
        }
    }
    return groups;
}

export function matches(group, words) {
    const text = group.map(element => element.textContent).join(' ').toLowerCase();
    return words.every(word => text.includes(word));
}

export function applyQuery(sections, query) {
    const words = query.toLowerCase().split(/\s+/).filter(Boolean);
    let shown = 0;
    for (const section of sections) {
        let any = false;
        for (const group of groupsOf(section)) {
            const visible = matches(group, words);
            group.forEach(element => { element.hidden = !visible; });
            if (visible) {
                shown += 1;
                any = true;
            }
        }
        section.hidden = !any;
    }
    return { words: words.length, shown };
}

export function describe(status, result) {
    if (!result.words) {
        return '';
    }
    if (!result.shown) {
        return status.dataset.none;
    }
    return (result.shown === 1 ? status.dataset.one : status.dataset.many).replace('{n}', String(result.shown));
}

export function setupSettingsSearch(document) {
    const box = document.querySelector('.settings_search');
    if (!box) {
        return false;
    }
    const input = box.querySelector('input');
    const status = box.querySelector('[aria-live]');
    const sections = [...document.querySelectorAll('form section[id]')];
    box.hidden = false;
    input.addEventListener('input', () => {
        status.textContent = describe(status, applyQuery(sections, input.value));
    });
    input.addEventListener('keydown', event => {
        if (event.key === 'Enter') {
            event.preventDefault();
        }
    });
    return true;
}

/* node:coverage disable */
if (typeof window !== 'undefined') {
    setupSettingsSearch(window.document);
}
/* node:coverage enable */
