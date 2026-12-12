import unittest
from app.models import Post


class TestContentFilter(unittest.TestCase):

    content_filters = {'trump': ['trump'],
                       'elon': ['elon', 'musk']}

    def test_content_filter_basic(self):
        p = Post(title="Trump does something daft again", user_id=1)
        filtered = p.blocked_by_content_filter(self.content_filters, 2)
        assert filtered

    def test_content_filter_basic_same_author(self):
        p = Post(title="Trump does something daft again", user_id=1)
        filtered = p.blocked_by_content_filter(self.content_filters, 1)
        assert not filtered

    def test_content_filter_basic_not(self):
        p = Post(title="Turnip does something daft again", user_id=1)
        filtered = p.blocked_by_content_filter(self.content_filters, 2)
        assert not filtered

    def test_content_filter_square_brackets(self):
        p = Post(title="[Trump] does something daft again", user_id=1)
        filtered = p.blocked_by_content_filter(self.content_filters, 2)
        assert filtered


    def test_content_filter_square_bracket_filter(self):
        """The keyword itself carries the brackets: it matches the bracketed tag, not the bare word."""
        filters = {'tagged': ['[trump]']}
        p = Post(title="[Trump] does something daft again", user_id=1)
        assert p.blocked_by_content_filter(filters, 2) == 'tagged'
        p = Post(title="Trump does something daft again", user_id=1)
        assert not p.blocked_by_content_filter(filters, 2)



if __name__ == '__main__':
    unittest.main()