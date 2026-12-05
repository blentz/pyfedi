"""Splitting the suite over several machines: `--shard=I/N` runs the I-th of N shares (1-based).

Every shard collects the whole suite and keeps only its share, so the shares are disjoint and together are the whole
suite, whatever else is selected (`-m serial` and the rest are applied to the same full collection in every shard).
A share is made of whole worker groups (tests.conftest.worker_group: a module, or the shared-static modules together),
so a module's fixtures are still built once, and the groups are dealt out by size, largest first, to the share with
the fewest tests so far. Ties go to the lowest share and equal groups are taken in name order, so every shard
computes the same split.
"""
from collections import Counter

import pytest


def parse_shard(value: str | None) -> tuple[int, int] | None:
    """`I/N` as (I, N), with 1 <= I <= N; None for no value. Anything else is a usage error."""
    if value is None:
        return None
    index, slash, count = value.partition('/')
    if not (slash and index.isdigit() and count.isdigit()):
        raise pytest.UsageError(f'--shard wants I/N, such as 2/4, not {value!r}')
    index, count = int(index), int(count)
    if not 1 <= index <= count:
        raise pytest.UsageError(f'--shard {value}: I must be between 1 and N')
    return index, count


def assign_groups(sizes: dict[str, int], count: int) -> dict[str, int]:
    """Each group's share (1-based): the largest groups first, each to the share with the fewest tests so far."""
    load = [0] * count
    shares = {}
    for group, size in sorted(sizes.items(), key=lambda pair: (-pair[1], pair[0])):
        share = min(range(count), key=lambda number: (load[number], number))
        shares[group] = share + 1
        load[share] += size
    return shares


def kept(nodeids: list[str], index: int, count: int, group_of) -> list[str]:
    """The node ids in share `index` of `count`, in their original order."""
    shares = assign_groups(Counter(group_of(nodeid) for nodeid in nodeids), count)
    return [nodeid for nodeid in nodeids if shares[group_of(nodeid)] == index]


def pytest_addoption(parser):
    parser.addoption('--shard', default=None, metavar='I/N',
                     help='run only the I-th of N shares of the collected tests (whole modules; see tests/sharding.py)')


def pytest_configure(config):
    config.shard = parse_shard(config.getoption('shard'))


@pytest.hookimpl(tryfirst=True)   # before -m and -k deselect, so every phase splits the same full collection
def pytest_collection_modifyitems(config, items):
    if config.shard is None:
        return
    from tests.conftest import worker_group
    index, count = config.shard
    keep = set(kept([item.nodeid for item in items], index, count, worker_group))
    dropped = [item for item in items if item.nodeid not in keep]
    if dropped:
        config.hook.pytest_deselected(items=dropped)
        items[:] = [item for item in items if item.nodeid in keep]
