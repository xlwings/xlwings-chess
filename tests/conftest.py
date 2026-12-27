import os

# Use the same decorators as xlwings Studio. Must be set before xlwings is imported.
os.environ["XLWINGS_ON_SERVER"] = "true"

import pytest
import xlwings as xw


class FakeBook(xw.Book):
    """A book of xlwings' remote engine that applies written values to its cells.

    `actions` are all actions, as xlwings Studio would run them in Excel.
    """

    def __init__(self, sheets=("Sheet1",)):
        super().__init__(
            json={
                "client": "Office.js",
                "version": xw.__version__,
                "book": {
                    "name": "Book1",
                    "active_sheet_index": 0,
                    "selection": "A1",
                },
                "names": [],
                "sheets": [
                    {
                        "name": name,
                        "visibility": "Visible",
                        "values": [[]],
                        "pictures": [],
                        "tables": [],
                    }
                    for name in sheets
                ],
            }
        )
        self.actions = []
        self.cells = {}
        self.flushes = 0

    def apply(self):
        actions = self.json()["actions"]
        for action in actions:
            if action["func"] == "setValues":
                for r, row in enumerate(action["values"]):
                    for c, value in enumerate(row):
                        cell = (action["start_row"] + r, action["start_column"] + c)
                        # Excel clears a cell if it's set to an empty string
                        self.cells[cell] = None if value == "" else value
        self.actions += actions
        actions.clear()

    async def flush(self):
        self.apply()
        self.flushes += 1


@pytest.fixture
def make_book(monkeypatch):
    books = []

    async def get_value(self):
        # Only used for single cells
        book = books[-1]
        book.apply()
        return book.cells.get((self.row - 1, self.column - 1))

    monkeypatch.setattr(xw.Range, "get_value", get_value)

    def make(*args):
        books.append(FakeBook(*args))
        return books[-1]

    return make
