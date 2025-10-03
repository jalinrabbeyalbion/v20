import json
from pathlib import Path

DATA_FILE = Path('data.json')

def save(data):
    DATA_FILE.write_text(json.dumps(data))

def load():
    if DATA_FILE.exists():
        return json.loads(DATA_FILE.read_text())
    return {}
