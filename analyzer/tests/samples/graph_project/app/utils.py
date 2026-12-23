import os


def slug(text):
    return os.path.basename(text).lower()


def make_invoice(title):
    from . import models

    return models.Invoice(title)
