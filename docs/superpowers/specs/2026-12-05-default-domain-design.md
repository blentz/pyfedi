# The default domain: chosen by the admin — design

Date: 2026-12-05. Status: approved (owner 2026-12-05) and built.

## Why

Since the multitenant configuration (spec 2026-11-20-multitenant-domain-config-design.md) every domain has a
configuration row, and a sister domain's blank setting is the value of one domain's row: the one with no
`site_domain_id`, called the "first domain". That domain was always the domain the site federates as, the one
`site_domain.is_default` marked, so the two ideas shared one flag and two names.

The owner asked for "first domain" to be called the default domain, and for the admin to choose which domain is the
default every other domain's settings are inherited from.

## Rulings (owner 2026-12-05)

| # | Ruling |
|---|---|
| DD1 | Choosing the default moves settings only. The domain the site federates as (instance row 1, `Site`'s actor keys, every local row with no `site_domain_id`, whose URLs are on its host) stays where it is. It is the **primary domain**: `site_domain.is_default` is renamed `is_primary` (migration `e4b8c2d6a1f3`), and code and text say "primary" for it. "Home domain" was not free: it is a member's own domain. |
| DD2 | The **default domain** is the domain whose configuration is the row with no `site_domain_id`, and every other domain's blank setting (MT3). It is the primary domain until the admin chooses another. `site.default_domain_id` names the choice (migration `b2d6f8a4c1e7`); NULL is the primary domain. The rename is everywhere: `first_config()` is `default_config()`, `FIRST_DEFAULTS` `DEFAULT_DOMAIN_VALUES`, the index `ix_domain_config_first` `ix_domain_config_default`, the admin pages say "The default domain's". |
| DD3 | When the admin makes domain B the default in place of A, the other domains' blank settings follow the new default. B shows exactly what it showed: its values (its own over A's) become the row with no domain, and its own row goes. A keeps what it showed: every value of the row with no domain is written into A's own row, and the columns each domain holds for itself (`OWN_COLUMNS`) go with their domain. |
| DD4 | The Domains page marks the default and the primary, and offers "Make default" on every other domain to an admin with both `manage domains` and `change instance settings`. The link opens a page that says, before anything changes, which settings change where: each other domain's inherited settings whose value changes, and the old default's blank texts (below). Its button makes the change; the change is logged as a settings change (usability D7). |
| DD5 | Refused, with the reason on that page: the domain that is already the default; an onion domain, which is invisible off the onion, admins included, so nobody could change its settings from elsewhere; a change that would make a federating domain inherit "require login" (MT7); and a site with no primary domain row or `Site` row. The default domain cannot be deleted: another must be made the default first. |

## The one thing a switch cannot keep

A sister's NULL, and its `''` in a text column, is the default's value (MT3). So a text the old default left blank
(no taglines, no description) cannot stay blank once the old default is a sister: it shows the new default's text.
The confirmation page lists those settings under the old default ("blanks"), so the admin sees it before choosing;
setting a value there afterwards keeps it.

## Reads

- `SiteDomain.is_default` (a property: `site.default_domain_id`, else `is_primary`) and `DomainInfo.is_default` (read
  in `storefront.domain_rows`, which joins each domain to its configuration row by it) say which domain is the default.
  `storefront.default_domain()` is that domain's `DomainInfo`; `primary_domain()` the primary's.
- `app.domain_config`: `own_config`, `own_row`, `effective` and `every_domains` read the row with no domain for the
  default domain, not for the primary.
- Admin: the tenant (`app.admin.tenant`), the picker's "(default domain)" label, theme management (`custom_themes`,
  `theme_cli`), and who may edit a domain's branding or Misc page follow the default: its pages take
  `change instance settings`, every other domain's, the primary included once it is not the default, take the
  scoped permissions a sister's do.
- Outside a request (a Celery task) the storefront is the primary domain, so `get_setting` and `domain_config.here`
  read the primary's effective values, as they did. `Site`'s forwarded columns (`site.name` …) read and write the row
  with no domain, the default domain's, as they did.

## Migrations

- `e4b8c2d6a1f3`: renames `site_domain.is_default` to `is_primary`, and `ix_site_domain_one_default` with it.
- `b2d6f8a4c1e7`: adds `site.default_domain_id` (FK `site_domain`) and renames `ix_domain_config_first` to
  `ix_domain_config_default`. Its downgrade refuses while a domain other than the primary is the default: make the
  primary the default again first.
- Tests of older migrations step back over both (`tests/schema_history.PrimaryAndDefault`), or run an older
  migration's SQL on today's names (`schema_history.on_todays_schema`).
