"""The scripts behind the buttons of the custom app."""

from typing import Literal
from urllib.parse import quote

import chess
import chess.svg
import xlwings as xw
from xlwings import script

from .game import Game
from .sheet import load_game, prepare_sheet, require_game, show_game


async def finish_turn(book: xw.Book, game: Game) -> None:
    """Show the game and let the computer move if it's its turn."""
    show_game(book, game)
    if game.is_computer_turn:
        # Show the player's move now, as nothing else can run during the search
        await book.flush()
        game.play_computer()
        show_game(book, game)


@script(name="New chess game")
async def new_game(
    book: xw.BookAsync,
    color: Literal["White", "Black"] = "White",
    level: Literal["Easy", "Medium", "Hard"] = "Medium",
):
    """Starts a new game on the Chess sheet, replacing the current one."""
    await prepare_sheet(book)
    game = Game(human=color, level=level)
    await finish_turn(book, game)
    return game.snapshot()


@script(name="Undo chess move")
async def undo_move(book: xw.BookAsync):
    """Takes back your last move and the computer's reply."""
    game = await require_game(book)
    game.undo()
    show_game(book, game)
    return game.snapshot()


@script(name="Show chess hint")
async def show_hint(book: xw.BookAsync):
    """Highlights a good move on the board."""
    game = await require_game(book)
    game.suggest()
    show_game(book, game)
    return game.snapshot()


@script(name="Get chess game")
async def get_game(book: xw.BookAsync):
    """Returns the current game to the custom app."""
    game = await load_game(book)
    return game.snapshot() if game else None


@script(name="Get chess pieces")
async def get_pieces(book: xw.BookAsync):
    """Returns the piece images to the custom app, e.g., "N" for the white knight."""
    return {
        symbol: "data:image/svg+xml,"
        + quote(chess.svg.piece(chess.Piece.from_symbol(symbol)))
        for symbol in "PNBRQKpnbrqk"
    }
