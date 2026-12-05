"""Helpers for migration tests that run an older migration on the schema it was written for."""
import importlib.util
from pathlib import Path


def load_revision(pattern: str):
    """The migration module whose file matches `pattern` under migrations/versions."""
    path = next(Path(__file__).parent.parent.glob(f'migrations/versions/{pattern}'))
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class DomainConfigMigrations:
    """Migrations b9e4d2a7c1f6, c3f7a1e9d5b8 and f5b1d8e3a7c9 as one step (spec 2026-11-20-multitenant-domain-config):
    what they moved into domain_config goes back to site, site_domain, domain_branding and settings, and returns. An older
    migration's test undoes it first and redoes it last; call both inside an alembic Operations context. Every later
    migration that adds a domain_config column is in the step too (`self.later`, in revision order), or the redo
    leaves the table without it for the rest of the suite."""

    def __init__(self):
        self.table = load_revision('b9e4d2a7c1f6_domain_config.py')
        self.settings = load_revision('c3f7a1e9d5b8_domain_config_settings.py')
        self.registration = load_revision('f5b1d8e3a7c9_domain_config_one_registration.py')
        self.later = [load_revision('d5e8b3f1a7c4_domain_config_captcha_kind.py'),
                      load_revision('a3f7c1e9d2b4_domain_config_default_ui.py'),
                      load_revision('d6a0f4b2c8e3_domain_config_show_scores.py'),
                      load_revision('c7e2a9f4b1d3_domain_config_join_url.py'),
                      load_revision('e8b4d2f6a1c9_domain_config_local_feed_all_domains.py'),
                      load_revision('f2c6a8e1b4d7_domain_config_taglines.py')]

    def downgrade(self):
        for migration in reversed(self.later):
            migration.downgrade()
        self.registration.downgrade()
        self.settings.downgrade()
        self.table.downgrade()

    def upgrade(self):
        self.table.upgrade()
        self.settings.upgrade()
        self.registration.upgrade()
        for migration in self.later:
            migration.upgrade()
