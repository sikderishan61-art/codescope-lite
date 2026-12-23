from .utils import slug


class Invoice:
    def __init__(self, title):
        self.key = slug(title)
