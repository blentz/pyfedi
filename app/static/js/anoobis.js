// The bot challenge page (app/templates/anoobis.html, app/anoobis.py): solve the signed challenge with the onion
// forms' solver, then go to the pass URL, which checks the answer, sets the pass cookie and redirects to `next`.
// Where crypto.subtle is missing (it is only offered to secure contexts) or a hash fails, the page says so and offers
// the login instead.
//
// Every browser dependency is passed in, so the tests drive it all under node. Only the bootstrap at the bottom
// touches real globals.
import { solve } from './onion_pow.js';

export function passUrl(main, nonce) {
    const query = new URLSearchParams({ token: main.dataset.token, nonce, next: main.dataset.next });
    return `${main.dataset.pass}?${query}`;
}

export async function runChallenge({ document, subtle, go }) {
    const main = document.getElementById('anoobis');
    if (!main) return false;
    const fail = () => {
        document.getElementById('anoobis-wait').hidden = true;
        document.getElementById('anoobis-failed').hidden = false;
        return false;
    };
    if (!subtle) return fail();
    let nonce;
    try {
        nonce = await solve(main.dataset.salt, Number(main.dataset.bits), data => subtle.digest('SHA-256', data));
    } catch {
        return fail();
    }
    go(passUrl(main, nonce));
    return true;
}

/* node:coverage disable */
if (typeof window !== 'undefined') {
    runChallenge({ document: window.document, subtle: window.crypto?.subtle, go: url => window.location.replace(url) });
}
/* node:coverage enable */
