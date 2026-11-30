"""Whether an answer of Lemmy's API v4 is what lemmy-js-client 1.0 declares (spec 2026-11-30-lemmy-v4-design §8). The
types are read from the library's own `dist/types/*.d.ts` into tests/fixtures/lemmy_v4_models.json
(interop/apps/ts_models.py, which records the version read). Lemmy's server leaves out a field it has no value for,
so the check is strict both ways:
- a field without `?` must be there, and no field may be null (Lemmy never sends one);
- a field the type does not declare is a mistake too (a v3 name left behind, `published` for `published_at`);
- a tagged union's object carries its tag and is checked as the type that tag names.
`problems(value, 'PagedResponse<PostView>')` lists each way an answer breaks the type, by path."""
import json
from pathlib import Path

MODELS = json.loads((Path(__file__).parent / 'fixtures' / 'lemmy_v4_models.json').read_text())
TYPES = MODELS['types']


def _split(kind: str) -> tuple[str, list[str]]:
    """`Array<PagedResponse<X>>` as ('Array', ['PagedResponse<X>'])."""
    if '<' not in kind:
        return kind, []
    name, inner = kind[:kind.index('<')], kind[kind.index('<') + 1:-1]
    arguments, depth, current = [], 0, ''
    for char in inner:
        depth += {'<': 1, '>': -1}.get(char, 0)
        if char == ',' and depth == 0:
            arguments.append(current)
            current = ''
        else:
            current += char
    return name, arguments + [current]


def _fields(value: dict, fields: list[dict], bound: dict, path: str, tag: str | None = None) -> list[str]:
    found, declared = [], {field['key'] for field in fields} | ({tag} if tag else set())
    for field in fields:
        where = f"{path}.{field['key']}"
        if field['key'] not in value:
            if not field['optional']:
                found.append(f'{where}: missing')
        elif value[field['key']] is None:
            found.append(f'{where}: null')
        else:
            found += problems(value[field['key']], bound.get(field['type'], field['type']), where, bound)
    return found + [f'{path}.{key}: not declared' for key in value if key not in declared]


def problems(value, kind: str, path: str = '', bound: dict | None = None, tag: str | None = None) -> list[str]:
    bound = bound or {}
    kind = bound.get(kind, kind)
    name, arguments = _split(kind)
    if name == 'string':
        return [] if isinstance(value, str) else [f'{path}: {value!r}, not string']
    if name == 'number':
        return [] if isinstance(value, (int, float)) and not isinstance(value, bool) else [f'{path}: {value!r}, not number']
    if name == 'boolean':
        return [] if isinstance(value, bool) else [f'{path}: {value!r}, not boolean']
    if name == 'Map':
        return [] if isinstance(value, dict) else [f'{path}: not an object']
    if name == 'Array':
        if not isinstance(value, list):
            return [f'{path}: not a list']
        return [found for index, item in enumerate(value)
                for found in problems(item, arguments[0], f'{path}[{index}]', bound)]
    model = TYPES.get(name)
    if model is None:
        raise KeyError(f'{name} is not in the contract: add it as a root (interop/apps/ts_models.py)')
    inner = {**bound, **dict(zip(model.get('params', []), [bound.get(argument, argument) for argument in arguments]))}
    if model['kind'] == 'alias':
        return problems(value, model['type'], path, inner, tag)
    if model['kind'] == 'enum':
        return [] if value in model['values'] else [f'{path}: {value!r} is no {name}']
    if not isinstance(value, dict):
        return [f'{path or "."}: not an object ({name})']
    if model['kind'] == 'tagged':
        variant = model['variants'].get(value.get(model['tag']))
        if variant is None:
            return [f"{path}.{model['tag']}: {value.get(model['tag'])!r} is no {name}"]
        return problems(value, variant, path, inner, model['tag'])
    return _fields(value, model['fields'], inner, path, tag)


def check(value, kind: str):
    """Asserts that `value` is a `kind`, naming every problem."""
    assert (found := problems(value, kind)) == [], found
