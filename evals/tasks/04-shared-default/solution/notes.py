class Note:
    def __init__(self, title, tags=None):
        self.title = title
        self.tags = list(tags or [])

    def add_tag(self, tag):
        if tag not in self.tags:
            self.tags.append(tag)
