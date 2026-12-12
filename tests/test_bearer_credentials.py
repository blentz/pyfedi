"""app.bearer.bearer_credentials: the token an `Authorization: Bearer` header carries. RFC 9110 §11.1 makes the
auth-scheme case-insensitive, and its credentials follow after one or more spaces (`auth-scheme 1*SP token68`), as
Mastodon's Doorkeeper reads it (/^Bearer /i). Every place that reads a Bearer header goes through it."""
import pytest

from app.bearer import bearer_credentials


@pytest.mark.parametrize('header', ['Bearer abc', 'bearer abc', 'BEARER abc', 'bEaReR abc', 'Bearer   abc',
                                    'Bearer abc ', 'Bearer  abc  '])
def test_the_scheme_in_any_case_and_any_number_of_spaces(header):
    assert bearer_credentials(header) == 'abc'


@pytest.mark.parametrize('header', [None, '', 'Bearer', 'Bearer ', 'Bearer    ', 'Basic abc', 'Bearerabc',
                                    'Bearer\tabc', 'Token abc', 'XBearer abc', 'Bеarer abc'])
def test_no_bearer_credentials(header):
    """No header, no token after the scheme, another scheme, a tab where a space belongs, or a look-alike letter
    (a Cyrillic e) in the scheme: none of them is a Bearer token."""
    assert bearer_credentials(header) is None


def test_the_token_is_kept_as_it_is_between_its_ends():
    assert bearer_credentials('Bearer a.b-c_d~e+f/g==') == 'a.b-c_d~e+f/g=='
