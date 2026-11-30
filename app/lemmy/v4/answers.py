"""How an answer of Lemmy 1.0's API is sent: as JSON, with every None left out (Lemmy's server leaves out what it has
no value for, spec 2026-11-30-lemmy-v4-design §8)."""
from flask import jsonify

from app.lemmy.v4.shapes import clean


def answer(data):
    return jsonify(clean(data))


def success():
    """SuccessResponse, for a write that was done."""
    return jsonify(success=True)
