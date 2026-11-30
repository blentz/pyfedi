"""DELETE /api/v1/media/:id: an upload deleted by its uploader alone, as the web's media library deletes it."""
import pytest

from app import db
from app.models import File
from tests.test_mastodon_media import _call, _upload, world  # noqa: F401  the media tests' world and calls

pytestmark = pytest.mark.usefixtures('private_static_tree')   # uploads land in a scratch app/static


def test_an_upload_is_deleted_by_its_uploader_alone(world):  # noqa: F811
    media_id = _upload(world).get_json()['id']
    assert _call(world, 'delete', f'/api/v1/media/{media_id}', token=world['their_token']).status_code == 404
    assert db.session.get(File, int(media_id)) is not None
    response = _call(world, 'delete', f'/api/v1/media/{media_id}')
    assert response.status_code == 200 and response.get_json() == {}
    assert db.session.get(File, int(media_id)) is None
    assert _call(world, 'delete', f'/api/v1/media/{media_id}').status_code == 404
    assert _call(world, 'get', f'/api/v1/media/{media_id}').status_code == 404
