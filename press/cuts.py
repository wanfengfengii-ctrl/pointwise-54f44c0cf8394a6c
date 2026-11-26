import json
from dataclasses import dataclass

from workshop_db import initialize_schema, pack_json


SCHEMA = (
    '''CREATE TABLE IF NOT EXISTS delivery_claims (
        sheet_id TEXT PRIMARY KEY,
        mode TEXT NOT NULL CHECK (mode IN ('whole', 'split')),
        request_id TEXT
    )''',
    '''CREATE TABLE IF NOT EXISTS cuts (
        cut_id INTEGER PRIMARY KEY,
        sheet_id TEXT NOT NULL UNIQUE,
        issue_id INTEGER NOT NULL,
        request_id TEXT NOT NULL UNIQUE,
        parts TEXT NOT NULL
    )''',
)


SIDES = ('left', 'right')


@dataclass(frozen=True)
class CutPart:
    part_id: str
    regions: tuple[int, ...]

    def document(self):
        return {'part_id': self.part_id, 'regions': list(self.regions)}

    @classmethod
    def from_document(cls, data):
        return cls(data['part_id'], tuple(data['regions']))


@dataclass(frozen=True)
class Cut:
    cut_id: int
    sheet_id: str
    issue_id: int
    request_id: str
    parts: dict

    def document(self):
        return {
            'cut_id': self.cut_id,
            'sheet_id': self.sheet_id,
            'issue_id': self.issue_id,
            'request_id': self.request_id,
            'parts': {side: self.parts[side].document() for side in SIDES},
        }

    def part(self, side):
        return self.parts.get(side)


def build_parts(sheet_id, split):
    return {side: CutPart(f'{sheet_id}-{side}', tuple(split.regions(side))) for side in SIDES}


def encode_parts(parts):
    return pack_json({side: parts[side].document() for side in SIDES})


def decode_parts(text):
    data = json.loads(text)
    return {side: CutPart.from_document(data[side]) for side in SIDES}


class CutRepository:
    def __init__(self, path):
        self.path = path

    def initialize(self):
        initialize_schema(self.path, SCHEMA)

    def read_claim(self, connection, sheet_id):
        row = connection.execute(
            'SELECT mode, request_id FROM delivery_claims WHERE sheet_id = ?', (sheet_id,),
        ).fetchone()
        return None if row is None else (row['mode'], row['request_id'])

    def insert_claim(self, connection, sheet_id, mode, request_id=None):
        connection.execute(
            'INSERT INTO delivery_claims (sheet_id, mode, request_id) VALUES (?, ?, ?)',
            (sheet_id, mode, request_id),
        )

    def read_cut(self, connection, cut_id):
        row = connection.execute('SELECT * FROM cuts WHERE cut_id = ?', (cut_id,)).fetchone()
        return self._cut(row)

    def read_cut_for_sheet(self, connection, sheet_id):
        row = connection.execute('SELECT * FROM cuts WHERE sheet_id = ?', (sheet_id,)).fetchone()
        return self._cut(row)

    def read_cut_for_request(self, connection, request_id):
        row = connection.execute('SELECT * FROM cuts WHERE request_id = ?', (request_id,)).fetchone()
        return self._cut(row)

    def insert_cut(self, connection, sheet_id, issue_id, request_id, parts):
        inserted = connection.execute(
            'INSERT INTO cuts (sheet_id, issue_id, request_id, parts) VALUES (?, ?, ?, ?)',
            (sheet_id, issue_id, request_id, encode_parts(parts)),
        )
        return Cut(inserted.lastrowid, sheet_id, issue_id, request_id, parts)

    @staticmethod
    def _cut(row):
        if row is None:
            return None
        return Cut(row['cut_id'], row['sheet_id'], row['issue_id'], row['request_id'],
                   decode_parts(row['parts']))
