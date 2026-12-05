"""`--shard=I/N` (tests/sharding.py): the shares are disjoint, cover the suite, keep groups whole and come out the same
on every machine."""
import pytest

from tests.sharding import assign_groups, kept, parse_shard


def group_of(nodeid):
    return nodeid.split('::', 1)[0]


SUITE = [f'tests/test_{name}.py::test_{number}'
         for name, size in [('big', 9), ('mid', 5), ('mid2', 5), ('small', 2), ('tiny', 1), ('one', 1)]
         for number in range(size)]


@pytest.mark.parametrize('value, expected', [(None, None), ('1/1', (1, 1)), ('2/4', (2, 4)), ('4/4', (4, 4))])
def test_parse_shard(value, expected):
    assert parse_shard(value) == expected


@pytest.mark.parametrize('value', ['', '0/4', '5/4', '1/0', '2', '2/', '/4', 'a/b', '-1/4', '2/4/6', ' 2/4'])
def test_parse_shard_refuses_anything_else(value):
    with pytest.raises(pytest.UsageError):
        parse_shard(value)


@pytest.mark.parametrize('count', [1, 2, 3, 4, 7])
def test_the_shares_are_disjoint_and_cover_the_suite(count):
    shares = [kept(SUITE, index, count, group_of) for index in range(1, count + 1)]
    assert sorted(nodeid for share in shares for nodeid in share) == sorted(SUITE)
    assert sum(len(share) for share in shares) == len(SUITE)


def test_a_group_is_never_split_and_order_is_kept():
    shares = [kept(SUITE, index, 3, group_of) for index in (1, 2, 3)]
    for share in shares:
        assert share == [nodeid for nodeid in SUITE if nodeid in share]
    owners = {group_of(nodeid): number for number, share in enumerate(shares) for nodeid in share}
    for number, share in enumerate(shares):
        assert all(owners[group_of(nodeid)] == number for nodeid in share)


def test_the_split_is_balanced_largest_first():
    # 9 | 5+2 | 5+1+1 : the largest group alone, then each next one to the lightest share
    assert assign_groups({'big': 9, 'mid': 5, 'mid2': 5, 'small': 2, 'tiny': 1, 'one': 1}, 3) == \
        {'big': 1, 'mid': 2, 'mid2': 3, 'small': 2, 'one': 3, 'tiny': 3}


def test_the_split_does_not_depend_on_collection_order():
    assert kept(SUITE, 2, 4, group_of) == kept(list(reversed(SUITE)), 2, 4, group_of)[::-1]


def test_more_shares_than_groups_leaves_some_empty():
    shares = [kept(['tests/test_a.py::t', 'tests/test_b.py::t'], index, 4, group_of) for index in (1, 2, 3, 4)]
    assert shares == [['tests/test_a.py::t'], ['tests/test_b.py::t'], [], []]
