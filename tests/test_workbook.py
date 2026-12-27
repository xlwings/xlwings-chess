import asyncio
import json

import chess
import pytest
import xlwings as xw

from xlwings_chess import engine, scripts, sheet
from xlwings_chess.game import Game
from xlwings_chess.handlers import board_clicked


@pytest.fixture(autouse=True)
def fast_engine(monkeypatch):
    monkeypatch.setitem(engine.LEVELS, "Medium", engine.Level(0.05, max_depth=1))


def run(coroutine):
    return asyncio.run(coroutine)


def click(book, address):
    run(board_clicked(book, xw.Event(name="sheet.single_clicked", address=address)))
    book.apply()


def saved_game(book):
    book.apply()
    return Game.from_json(book.cells[0, 0])


def board_text(book):
    return [[book.cells.get((r, c)) for c in range(2, 10)] for r in range(4, 12)]


def test_new_game(make_book):
    book = make_book()
    snapshot = run(scripts.new_game(book, "White", "Medium"))
    book.apply()
    json.dumps(snapshot)  # the custom app needs JSON
    assert [s.name for s in book.sheets] == ["Sheet1", "Chess"]
    assert board_text(book)[0] == list("♜♞♝♛♚♝♞♜")
    assert board_text(book)[3] == [None] * 8
    assert [book.cells[r, 1] for r in range(4, 12)] == [8, 7, 6, 5, 4, 3, 2, 1]
    assert [book.cells[12, c] for c in range(2, 10)] == list("abcdefgh")
    assert book.cells[1, 2] == "Your turn"


def test_new_game_as_black(make_book):
    book = make_book()
    snapshot = run(scripts.new_game(book, "Black", "Medium"))
    assert len(snapshot["moves"]) == 1
    assert snapshot["is_human_turn"]
    assert book.flushes == 1  # the empty board shows while the computer thinks
    assert [book.cells[12, c] for c in range(2, 10)] == list("hgfedcba")


def test_play_by_clicking(make_book):
    book = make_book()
    run(scripts.new_game(book, "White", "Medium"))
    click(book, "G11")  # e2
    assert saved_game(book).selected == "e2"
    assert board_text(book)[4][4] == board_text(book)[5][4] == "•"
    click(book, "G9")  # e4
    game = saved_game(book)
    assert game.moves[0] == "e2e4"
    assert len(game.moves) == 2
    assert board_text(book)[4][4] == "♟"
    assert board_text(book)[6][4] is None
    assert not any("•" in row for row in board_text(book))


def test_combined_clicks(make_book):
    book = make_book()
    run(scripts.new_game(book, "White", "Medium"))
    # The click after the move is dropped, as the computer has moved since
    click(book, "G11,G9,F11")
    game = saved_game(book)
    assert game.moves[0] == "e2e4" and len(game.moves) == 2
    assert game.selected is None


def test_click_resumes_an_interrupted_search(make_book):
    book = make_book()
    run(scripts.new_game(book, "White", "Medium"))
    book.sheets["Chess"]["A1"].value = Game(moves=["e2e4"]).to_json()
    click(book, "C5")
    assert len(saved_game(book).moves) == 2


def test_flipped_clicks():
    assert sheet.clicked_squares("C5, J12", flipped=False) == [chess.A8, chess.H1]
    assert sheet.clicked_squares("C5,J12", flipped=True) == [chess.H1, chess.A8]
    assert sheet.clicked_squares("B5,C4,K5,C13", flipped=False) == []


def test_other_scripts(make_book):
    book = make_book()
    run(scripts.new_game(book, "White", "Medium"))
    click(book, "G11,G9")
    assert run(scripts.undo_move(book))["moves"] == []
    run(scripts.show_hint(book))
    assert saved_game(book).hint
    assert run(scripts.get_game(book))["moves"] == []
    assert set(run(scripts.get_pieces(book))) == set("PNBRQKpnbrqk")


def test_new_game_reuses_the_sheet(make_book):
    book = make_book()
    run(scripts.new_game(book, "White", "Medium"))
    click(book, "G11,G9")
    run(scripts.new_game(book, "White", "Medium"))
    assert len(book.sheets) == 2
    assert saved_game(book).moves == []


@pytest.mark.parametrize("content", ["My openings", "{}"])
def test_unrelated_chess_sheet_is_left_alone(make_book, content):
    book = make_book(["chess"])
    book.cells[0, 0] = content
    click(book, "C5")
    assert run(scripts.get_game(book)) is None
    for coroutine in (scripts.new_game(book), scripts.undo_move(book)):
        with pytest.raises(xw.XlwingsError):
            run(coroutine)
    assert book.actions == []


def test_without_game(make_book):
    book = make_book()
    assert run(scripts.get_game(book)) is None
    with pytest.raises(xw.XlwingsError, match="start a new one"):
        run(scripts.show_hint(book))


def test_square_colors():
    game = Game(moves=["e2e4", "d7d5"], selected="e4")

    def color(square):
        return sheet._square_color(game, game.targets, square)

    assert color(chess.A1) == sheet.DARK
    assert color(chess.H1) == sheet.LIGHT
    assert color(chess.E4) == sheet.SELECTED
    assert color(chess.D5) == sheet.CAPTURE
    assert color(chess.D7) == sheet.LAST_LIGHT
