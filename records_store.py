"""Local, validated and atomic run history. No network or account required."""
import json
import math
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from game_model import ROOT, loadout


def clean_record(value):
    if not isinstance(value, dict):
        return None
    try:
        loadout(value['mbti'])
        if type(value['cleared']) is not bool:
            return None
        if type(value['time']) not in (int, float) or not math.isfinite(value['time']) or value['time'] < 0:
            return None
        for key in ('hits', 'damage'):
            if type(value[key]) is not int or value[key] < 0:
                return None
        if value.get('puzzle_kind') not in ('order', 'path', 'memory'):
            return None
        if value.get('expedition') not in ('trial', 'explore'):
            return None
        return dict(value)
    except (KeyError, ValueError, TypeError):
        return None


class RecordsStore:
    def __init__(self, path=None):
        self.path = Path(path) if path is not None else ROOT/'saves/records.json'

    def load(self):
        try:
            data = json.loads(self.path.read_text(encoding='utf-8'))
            if not isinstance(data, dict) or data.get('version') != 1 or not isinstance(data.get('runs'), list):
                return []
            return [record for value in data['runs'][-500:] if (record := clean_record(value)) is not None]
        except (OSError, ValueError, UnicodeError):
            return []

    def save(self, records):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        runs = [record for value in records[-500:] if (record := clean_record(value)) is not None]
        payload = json.dumps({'version': 1, 'runs': runs}, ensure_ascii=False, indent=2)
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=self.path.parent,
                                             prefix='records-', suffix='.tmp', delete=False) as stream:
                temporary = Path(stream.name)
                stream.write(payload)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, self.path)
        finally:
            if temporary is not None and temporary.exists():
                temporary.unlink()


def stamp_result(result):
    return dict(result, recorded_at=datetime.now(timezone.utc).isoformat())
