class _Subscription:
    def __init__(self, handler, once):
        self.handler, self.once, self.active = handler, once, True


class EventBus:
    def __init__(self):
        self.handlers = {}

    def on(self, event, handler):
        self._add(event, handler, once=False)

    def once(self, event, handler):
        self._add(event, handler, once=True)

    def _add(self, event, handler, once):
        self.handlers.setdefault(event, []).append(_Subscription(handler, once))

    def off(self, event, handler):
        for sub in self.handlers.get(event, []):
            if sub.handler == handler:
                self._remove(event, sub)
                return

    def _remove(self, event, sub):
        sub.active = False
        self.handlers[event].remove(sub)

    def emit(self, event, *args):
        for sub in list(self.handlers.get(event, [])):
            if not sub.active:
                continue
            if sub.once:
                self._remove(event, sub)
            sub.handler(*args)
