// The modern chrome's controls that need a script: the colour scheme button, the button that collapses the side
// menu to icons, and closing the site menu. Both buttons are drawn hidden and shown here, so with scripts off the
// page has no control that does nothing (MU1); the site menu is a <details>, which opens and closes without this.
// The choices are kept in localStorage and applied before paint by modern_prefs.js.

export const SCHEMES = ['auto', 'light', 'dark'];

// The stored scheme: `theme`, shared with the classic UI. Anything but light or dark follows the system.
export function storedScheme(storage) {
    try {
        const scheme = storage.getItem('theme');
        return scheme === 'light' || scheme === 'dark' ? scheme : 'auto';
    } catch (e) {
        return 'auto';
    }
}

export function nextScheme(scheme) {
    return SCHEMES[(SCHEMES.indexOf(scheme) + 1) % SCHEMES.length];
}

function store(storage, key, value) {
    try {
        storage.setItem(key, value);
    } catch (e) {
        // storage blocked: the choice holds for this page only
    }
}

export function applyScheme(root, scheme) {
    if (scheme === 'light' || scheme === 'dark') {
        root.setAttribute('data-scheme', scheme);
    } else {
        root.removeAttribute('data-scheme');
    }
}

// The button names the scheme in use; its label is in data-<scheme>.
function showScheme(button, scheme) {
    const label = button.dataset[scheme];
    button.dataset.choice = scheme;
    button.setAttribute('title', label);
    button.querySelector('.m-visually-hidden').textContent = label;
}

export function setupScheme(document, storage) {
    const button = document.getElementById('m-scheme');
    if (!button) {
        return false;
    }
    showScheme(button, storedScheme(storage));
    button.hidden = false;
    button.addEventListener('click', () => {
        const scheme = nextScheme(button.dataset.choice);
        store(storage, 'theme', scheme);   // 'auto' too: the classic UI reads it as "follow the system"
        applyScheme(document.documentElement, scheme);
        showScheme(button, scheme);
    });
    return true;
}

export function railCollapsed(storage) {
    try {
        return storage.getItem('m-rail') === 'collapsed';
    } catch (e) {
        return false;
    }
}

// Collapsed, each link's name is only in its visually hidden text, so a pointer gets it as a tooltip.
export function applyRail(document, button, collapsed) {
    const root = document.documentElement;
    if (collapsed) {
        root.setAttribute('data-rail', 'collapsed');
    } else {
        root.removeAttribute('data-rail');
    }
    const label = collapsed ? button.dataset.expand : button.dataset.collapse;
    button.querySelector('span').textContent = label;
    button.dataset.collapsed = String(collapsed);
    for (const link of document.querySelectorAll('.m-rail .m-nav')) {
        if (link === button) {
            continue;
        }
        const name = link.querySelector('span');
        if (collapsed && name) {
            link.setAttribute('title', name.textContent.trim());
        } else {
            link.removeAttribute('title');
        }
    }
    if (collapsed) {
        button.setAttribute('title', label);
    } else {
        button.removeAttribute('title');
    }
}

export function setupRail(document, storage) {
    const button = document.getElementById('m-rail-toggle');
    if (!button) {
        return false;
    }
    applyRail(document, button, railCollapsed(storage));
    button.hidden = false;
    button.addEventListener('click', () => {
        const collapsed = button.dataset.collapsed !== 'true';
        store(storage, 'm-rail', collapsed ? 'collapsed' : 'expanded');
        applyRail(document, button, collapsed);
    });
    return true;
}

// The site menu closes on Escape (focus back on its button) and on a click or focus anywhere outside it.
export function setupMenu(document) {
    const menu = document.getElementById('m-site-menu');
    if (!menu) {
        return false;
    }
    menu.addEventListener('keydown', event => {
        if (event.key === 'Escape' && menu.open) {
            menu.open = false;
            menu.querySelector('summary').focus();
            event.preventDefault();
        }
    });
    const outside = event => {
        if (menu.open && !menu.contains(event.target)) {
            menu.open = false;
        }
    };
    document.addEventListener('click', outside);
    document.addEventListener('focusin', outside);
    return true;
}

/* node:coverage disable */
if (typeof window !== 'undefined') {
    let storage = null;
    try {
        storage = window.localStorage;   // reading it throws where site data is blocked
    } catch (e) {
        // every read and write above is guarded, so a null store means "nothing kept"
    }
    setupScheme(window.document, storage);
    setupRail(window.document, storage);
    setupMenu(window.document);
}
/* node:coverage enable */
