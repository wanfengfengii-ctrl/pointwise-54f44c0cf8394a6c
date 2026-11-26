import json
from dataclasses import replace

from feed.sheets import SheetBinding, SheetSplit, SheetStatus
from proof.delivery import decode_issued_layout, encode_issued_layout
from workshop_db import initialize_schema, pack_json
from workshop_http import Problem


SCHEMA = (
    '''CREATE TABLE IF NOT EXISTS sheets (
        sheet_id TEXT PRIMARY KEY,
        station_id TEXT NOT NULL,
        layout TEXT NOT NULL,
        split TEXT,
        status TEXT NOT NULL CHECK (status IN ('mounted', 'unloaded'))
    )''',
    '''CREATE UNIQUE INDEX IF NOT EXISTS one_active_sheet_per_station
       ON sheets(station_id) WHERE status = 'mounted' ''',
)


class FeedRepository:
    def __init__(self, path):
        self.path = path

    def initialize(self):
        initialize_schema(self.path, SCHEMA)
        self._ensure_split_column()

    def _ensure_split_column(self):
        from workshop_db import transaction
        with transaction(self.path, write=True) as connection:
            columns = {row['name'] for row in connection.execute('PRAGMA table_info(sheets)')}
            if 'split' not in columns:
                connection.execute('ALTER TABLE sheets ADD COLUMN split TEXT')

    def get_sheet(self, connection, sheet_id):
        row = connection.execute('SELECT * FROM sheets WHERE sheet_id = ?', (sheet_id,)).fetchone()
        return self._binding(row)

    def get_current(self, connection, station_id):
        row = connection.execute(
            "SELECT * FROM sheets WHERE station_id = ? AND status = 'mounted'", (station_id,),
        ).fetchone()
        return self._binding(row)

    def insert_mount(self, connection, binding: SheetBinding):
        split = None if binding.split is None else pack_json(binding.split.document())
        connection.execute(
            'INSERT INTO sheets (sheet_id, station_id, layout, split, status) VALUES (?, ?, ?, ?, ?)',
            (binding.sheet_id, binding.station_id,
             pack_json(encode_issued_layout(binding.layout)), split, binding.status.value),
        )
        return binding

    def record_unload(self, connection, binding: SheetBinding):
        cursor = connection.execute(
            "UPDATE sheets SET status = 'unloaded' WHERE sheet_id = ? AND status = 'mounted'",
            (binding.sheet_id,),
        )
        if cursor.rowcount != 1:
            raise RuntimeError('expected one mounted sheet to unload')
        return replace(binding, status=SheetStatus.UNLOADED)

    @staticmethod
    def _binding(row):
        if row is None:
            return None
        split = None
        if row['split'] is not None:
            try:
                split = SheetSplit.from_document(json.loads(row['split']))
            except (KeyError, TypeError, ValueError) as error:
                raise Problem(500, 'invalid_sheet_split', sheet_id=row['sheet_id']) from error
        return SheetBinding(
            row['sheet_id'], row['station_id'], decode_issued_layout(json.loads(row['layout'])),
            SheetStatus(row['status']), split,
        )
