from dataclasses import dataclass
from enum import StrEnum

from proof.layout import IssuedLayout


class SheetStatus(StrEnum):
    MOUNTED = 'mounted'
    UNLOADED = 'unloaded'


@dataclass(frozen=True)
class SheetSplit:
    left: tuple[int, ...]
    right: tuple[int, ...]

    def document(self):
        return {'left': list(self.left), 'right': list(self.right)}

    def regions(self, part: str):
        if part == 'left':
            return self.left
        if part == 'right':
            return self.right
        return ()

    @classmethod
    def from_document(cls, data):
        return cls(tuple(data['left']), tuple(data['right']))


@dataclass(frozen=True)
class SheetBinding:
    sheet_id: str
    station_id: str
    layout: IssuedLayout
    status: SheetStatus
    split: SheetSplit | None = None

    def document(self):
        document = {
            'sheet_id': self.sheet_id,
            'station_id': self.station_id,
            'issue_id': self.layout.issue_id,
            'status': self.status.value,
        }
        if self.split is not None:
            document['split'] = self.split.document()
        return document
