// After a form comes back with errors, focus its first invalid field (usability A9). The form macros mark an input
// with an error aria-invalid="true" and name its message with aria-describedby (app/templates/bootstrap5/form.html),
// so a screen reader reads the error on arrival. Nothing moves if the page has already put focus somewhere.
export function focusFirstInvalid(document) {
    const field = document.querySelector('[aria-invalid="true"]');
    if (!field || (document.activeElement && document.activeElement !== document.body)) {
        return false;
    }
    field.focus();
    return true;
}

/* node:coverage disable */
if (typeof window !== 'undefined') {
    focusFirstInvalid(window.document);
}
/* node:coverage enable */
