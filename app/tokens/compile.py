"""A validated token set as CSS (modern UI spec §5.1, plan P0 task 6).

Everything written out is made here from numbers and names app.tokens.validate checked: a hex built from 8-bit
integers, numbers formatted by this module, and font stacks from schema.FONTS. No string from the set's author reaches
the stylesheet, so no value can close a rule, open a url() or end a <style>.
"""
from __future__ import annotations

from app.tokens.schema import FONTS, ROLES
from app.tokens.validate import ParsedTokens

LAYERS = ('default', 'domain', 'context', 'user')


def _hex(rgb: tuple) -> str:
    return '#' + ''.join(f'{int(c):02x}' for c in rgb)


def _num(value: float) -> str:
    text = f'{float(value):.4f}'.rstrip('0').rstrip('.')
    return text or '0'


def _scheme(tokens: ParsedTokens, scheme: str) -> list[str]:
    return [f'--m-color-{role}: {_hex(tokens.colors[role][scheme])};' for role in ROLES if role in tokens.colors]


def declarations(tokens: ParsedTokens) -> list[str]:
    """The declarations that do not depend on the colour scheme."""
    lines = []
    for path, name in sorted(tokens.families.items()):
        lines.append(f'--m-font-{path[-1]}: {FONTS[name]};')
    names = {('type', 'scale'): 'type-scale', ('type', 'line-height'): 'line-height', ('density',): 'density'}
    for path, value in sorted(tokens.numbers.items()):
        lines.append(f'--m-{names[path]}: {_num(value)};')
    for path, value in sorted(tokens.dimensions.items()):
        lines.append(f'--m-{path[-1]}: {_num(value)}px;')
    for path, value in sorted(tokens.flags.items()):
        lines.append(f'--m-motion: {0 if value else 1};')
    return lines


def compile_css(tokens: ParsedTokens, layer: str) -> str:
    """`tokens` as a stylesheet in cascade layer `tokens.<layer>`. Light colours on :root; dark ones when the browser
    prefers dark and the page has not been set to light, and whenever it has been set to dark (`data-scheme`)."""
    if layer not in LAYERS:
        raise ValueError(layer)
    light = declarations(tokens) + _scheme(tokens, 'light')
    dark = _scheme(tokens, 'dark')
    out = [f'@layer tokens.{layer} {{', '  :root {', *(f'    {line}' for line in light), '  }']
    if dark:
        out += ['  @media (prefers-color-scheme: dark) {', '    :root:not([data-scheme="light"]) {',
                *(f'      {line}' for line in dark), '    }', '  }',
                '  :root[data-scheme="dark"] {', *(f'    {line}' for line in dark), '  }']
    out.append('}')
    return '\n'.join(out) + '\n'
