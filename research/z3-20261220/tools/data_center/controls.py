"""Read the SaaS-materialized local execution configuration; never write settings."""
import json
from pathlib import Path

TARGETS = ('enabled', 'alpaca', 'binance', 'macro', 'repair')
DEFAULT_CONTROLS = dict.fromkeys(TARGETS, True)


class CollectionPaused(Exception):
    pass


class Controls:
    def __init__(self, root, scheduled=False):
        self.path = Path(root) / 'control.json'
        self.stop_path = Path(root) / 'checkpoints' / 'scheduler_stop.json'
        self.scheduled = scheduled

    def read(self):
        try:
            data = json.loads(self.path.read_text(encoding='utf-8'))
            if not all(type(data.get(key)) is bool for key in TARGETS):
                raise ValueError('invalid controls')
            return data
        except (OSError, ValueError, TypeError, AttributeError):
            return dict.fromkeys(TARGETS, False)

    def allowed(self, source, repair=False):
        settings = self.read()
        return (not (self.scheduled and self.stop_path.exists()) and settings['enabled']
                and settings.get(source, False) and (not repair or settings['repair']))

    def require(self, source, repair=False):
        if self.scheduled and self.stop_path.exists():
            raise CollectionPaused('COLLECTION_STOP_REQUESTED')
        if not self.allowed(source, repair):
            raise CollectionPaused('COLLECTION_PAUSED_BY_CONTROL')
