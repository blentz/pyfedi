// Tests of app/static/js/form_errors.js. Run: npm run test:js.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { focusFirstInvalid } from '../../app/static/js/form_errors.js';

function page({ invalid = true, active = 'body' } = {}) {
    const body = { name: 'body' };
    const field = { focused: 0, focus() { this.focused += 1; } };
    const document = {
        body,
        activeElement: active === 'body' ? body : active,
        querySelector: selector => {
            assert.equal(selector, '[aria-invalid="true"]');
            return invalid ? field : null;
        },
    };
    return { document, field };
}

test('the first invalid field takes focus', () => {
    const { document, field } = page();
    assert.equal(focusFirstInvalid(document), true);
    assert.equal(field.focused, 1);
});

test('a page with no error is left alone', () => {
    assert.equal(focusFirstInvalid(page({ invalid: false }).document), false);
});

test('focus the page has placed elsewhere stays there', () => {
    const { document, field } = page({ active: { name: 'search' } });
    assert.equal(focusFirstInvalid(document), false);
    assert.equal(field.focused, 0);
});

test('no active element at all still lets the field take focus', () => {
    const { document, field } = page({ active: null });
    assert.equal(focusFirstInvalid(document), true);
    assert.equal(field.focused, 1);
});
