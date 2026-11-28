// Images in a post or comment should say what they show, for people who cannot see them.
//
// The composer inserted images as ![image](url) or with the file's name as the description, and never asked for one.
// Now, before a post or a comment from the comment box is sent with an undescribed image, the member is asked once
// whether to add descriptions. "OK" sends it anyway; "Cancel" leaves them in the text to add them. The question is
// the page's own words, from #alt_text_words in base.html. (An inline reply is sent by an htmx link, not by a form
// submit, so it is not asked.)

// An image's description that says nothing: empty, the composer's old "image", or a file name.
export function undescribed(alt) {
    const text = alt.trim().toLowerCase();
    return text === '' || text === 'image' || /^[^\s/]+\.(png|jpe?g|gif|webp|avif|bmp|svg|heic)$/.test(text);
}

// How many Markdown images in `markdown` have no real description.
export function countUndescribed(markdown) {
    let count = 0;
    for (const match of markdown.matchAll(/!\[([^\]]*)\]\([^)\s]+(?:\s+"[^"]*")?\)/g)) {
        if (undescribed(match[1])) {
            count += 1;
        }
    }
    return count;
}

const FIELDS = 'textarea#body';

export function setupAltTextNudge(doc, ask) {
    const words = doc.getElementById('alt_text_words');
    if (!words) {
        return false;
    }
    doc.addEventListener('submit', event => {
        const form = event.target;
        if (!form || !form.querySelectorAll || form.dataset.altTextAsked === 'yes') {
            return;
        }
        const count = Array.from(form.querySelectorAll(FIELDS)).reduce((n, field) => n + countUndescribed(field.value), 0);
        if (count === 0) {
            return;
        }
        form.dataset.altTextAsked = 'yes';   // asked once per form: "OK" means send as it is
        if (!ask(count === 1 ? words.dataset.one : words.dataset.many.replace('{num}', String(count)))) {
            event.preventDefault();
            event.stopImmediatePropagation();
        }
    }, true);   // before the composer's own submit handlers
    return true;
}

/* node:coverage disable */
if (typeof window !== 'undefined') {
    setupAltTextNudge(window.document, message => window.confirm(message));
}
/* node:coverage enable */
