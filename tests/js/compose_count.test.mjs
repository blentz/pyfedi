// Tests of app/static/js/compose_count.js. Run: npm run test:js.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { crossed, left, setupCount } from '../../app/static/js/compose_count.js';

function textarea(value = '', max = '500') {
    return {
        value, listeners: {},
        getAttribute: name => { assert.equal(name, 'maxlength'); return max; },
        addEventListener(type, fn) { this.listeners[type] = fn; },
    };
}

function status() {
    const classes = new Set();
    return {
        hidden: true, textContent: '', attributes: {}, dataset: { template: '{n} left' },
        setAttribute(name, value) { this.attributes[name] = value; },
        classList: { toggle: (name, on) => (on ? classes.add(name) : classes.delete(name)), has: name => classes.has(name) },
    };
}

function page(area, box) {
    return {
        querySelector: selector => { assert.equal(selector, 'textarea[data-count]'); return area; },
        getElementById: id => { assert.equal(id, 'm-note-left'); return box; },
    };
}

test('characters left counts characters, not UTF-16 units', () => {
    assert.equal(left(textarea('ab🙂', '10')), 7);
});

test('a threshold is crossed going down past it only', () => {
    assert.equal(crossed(101, 100), 100);
    assert.equal(crossed(30, 15), 20);
    assert.equal(crossed(1, -3), 0);
    assert.equal(crossed(50, 40), undefined);
    assert.equal(crossed(10, 12), undefined);
});

test('setup shows the count and announces only at thresholds', () => {
    const area = textarea('x'.repeat(390));
    const box = status();
    assert.equal(setupCount(page(area, box)), true);
    assert.equal(box.hidden, false);
    assert.equal(box.textContent, '110 left');
    assert.equal(box.attributes['aria-live'], 'off');
    area.value = 'x'.repeat(395);
    area.listeners.input();
    assert.equal(box.attributes['aria-live'], 'off');
    area.value = 'x'.repeat(401);
    area.listeners.input();
    assert.equal(box.textContent, '99 left');
    assert.equal(box.attributes['aria-live'], 'polite');
    area.value = 'x'.repeat(502);
    area.listeners.input();
    assert.equal(box.classList.has('m-count-over'), true);
    area.value = '';
    area.listeners.input();
    assert.equal(box.classList.has('m-count-over'), false);
});

test('a page without a composer, a count or a limit is left alone', () => {
    assert.equal(setupCount(page(null, status())), false);
    assert.equal(setupCount(page(textarea(), null)), false);
    assert.equal(setupCount(page(textarea('', null), status())), false);
});
