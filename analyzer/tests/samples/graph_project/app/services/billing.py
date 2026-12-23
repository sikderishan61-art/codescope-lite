import requests

from app.models import Invoice

from ..utils import slug
from .missing import nothing


def bill(title):
    return requests.post("https://example.invalid", json={"k": slug(title), "n": nothing, "i": Invoice})
