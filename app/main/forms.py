from flask_babel import lazy_gettext as _l
from flask_wtf import FlaskForm
from wtforms import RadioField, StringField, SubmitField, TextAreaField
from wtforms.fields.choices import SelectField
from wtforms.validators import DataRequired, Length, Optional

from app.constants import CONTENT_WARNING_MAX, NOTE_MAX
from app.form_choices import select_choices

# The quick post box on the "Create post" chooser: a short microblog post, with no title or other options.
QUICK_POST_MAX = 250


class ShareLinkForm(FlaskForm):
    which_community = SelectField(_l('Community to post this link to'), validators=[DataRequired()], coerce=int,
                                  render_kw={'class': 'form-select'})
    submit = SubmitField(_l('Next'))


class QuickPostForm(FlaskForm):
    body = TextAreaField(_l('Quick post'), validators=[DataRequired(), Length(max=QUICK_POST_MAX)],
                         render_kw={'rows': 3, 'maxlength': QUICK_POST_MAX, 'class': 'form-control'})
    submit = SubmitField(_l('Post'))


class NoteForm(FlaskForm):
    """The modern UI's composer (plan P2 task 6): a note in the local microblogs community, with a content warning,
    who sees it, and whether it stays on this server. The server holds the limits; the page's count only helps."""
    body = TextAreaField(_l('What\'s on your mind?'), validators=[DataRequired(), Length(max=NOTE_MAX)],
                         render_kw={'rows': 4, 'maxlength': NOTE_MAX})
    content_warning = StringField(_l('Content warning'), validators=[Optional(), Length(max=CONTENT_WARNING_MAX)],
                                  description=_l('Optional. Readers see this first and open the post to read it.'),
                                  render_kw={'maxlength': CONTENT_WARNING_MAX})
    visibility = RadioField(_l('Who can see it'), choices=select_choices([('public', _l('Anyone')), ('followers', _l('Followers only'))]),
                            default='public', validators=[DataRequired()])
    private_microblog = RadioField(_l('Where'), choices=select_choices([('public', _l('Everywhere it can reach')),
                                                                       ('private', _l('This server only'))]),
                                   validators=[Optional()])
    submit = SubmitField(_l('Post'))
