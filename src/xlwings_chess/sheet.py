"""Shows a game on the Chess sheet, which also stores its state."""

import re
from itertools import groupby

import chess
import xlwings as xw

from .game import Game

SHEET = "Chess"
BOARD = "C3:J10"
FIRST_ROW, FIRST_COLUMN = 3, "C"  # the top left cell of the board
# The saved game, hidden by its number format. Not in A1, which is selected on a new sheet,
# so that the formula bar doesn't show it.
STATE = "A12"
STATUS = "C2:J2"  # centered above the board, the text is in the first cell
RANKS = "B3:B10"
FILES = "C11:J11"
FRAME = "B2:K11"

SQUARE_SIZE = 46  # points
# Comes with Excel on both Windows and macOS. Other fonts may show the pawn as an emoji,
# which ignores the font color.
PIECE_FONT = "Segoe UI Symbol"
# The filled symbols for both sides: the font color tells them apart
SYMBOLS = dict(zip(chess.PIECE_TYPES, "♟♞♝♜♛♚"))
TARGET_SYMBOL = "•"

FRAME_COLOR = "#33291F"
LABEL_COLOR = "#D8C3A5"
STATUS_COLOR = "#F5EBDC"
LIGHT, DARK = "#CDA97E", "#8F6243"
LAST_LIGHT, LAST_DARK = "#C9B458", "#A08A35"
SELECTED = "#5E9C76"
CAPTURE = "#C8553D"
CHECK = "#D93A2B"
HINT = "#4F86B5"
WHITE_PIECE, BLACK_PIECE, TARGET = "#FFFFFF", "#17120E", "#2F5B40"


def square_at(row: int, column: int, flipped: bool) -> chess.Square:
    """The square at a 0-based position on the board, counted from the top left."""
    return chess.square(7 - column, row) if flipped else chess.square(column, 7 - row)


def clicked_squares(address: str, flipped: bool) -> list[chess.Square]:
    """The squares of an event address: "C3", or "C3,D5" for combined clicks."""
    squares = []
    for letter, number in re.findall(r"(?:^|,)\s*([A-Z])(\d+)", address):
        row, column = int(number) - FIRST_ROW, ord(letter) - ord(FIRST_COLUMN)
        if 0 <= row < 8 and 0 <= column < 8:
            squares.append(square_at(row, column, flipped))
    return squares


def _square_color(game: Game, targets: set[chess.Square], square: chess.Square) -> str:
    is_light = (chess.square_file(square) + chess.square_rank(square)) % 2 == 1
    if game.hint and square == chess.Move.from_uci(game.hint).to_square:
        return HINT
    if game.selected == chess.square_name(square):
        return SELECTED
    if square in targets and game.board.piece_at(square):
        return CAPTURE
    if game.board.is_check() and square == game.board.king(game.board.turn):
        return CHECK
    if game.board.move_stack:
        last = game.board.peek()
        if square in (last.from_square, last.to_square):
            return LAST_LIGHT if is_light else LAST_DARK
    return LIGHT if is_light else DARK


def _symbol(
    game: Game, targets: set[chess.Square], square: chess.Square
) -> tuple[str | None, str | None]:
    """The text of a square and its font color."""
    if piece := game.board.piece_at(square):
        color = WHITE_PIECE if piece.color == chess.WHITE else BLACK_PIECE
        return SYMBOLS[piece.piece_type], color
    if square in targets:
        return TARGET_SYMBOL, TARGET
    return None, None


def _has_sheet(book: xw.Book) -> bool:
    # Excel's sheet names aren't case-sensitive
    return SHEET.lower() in [sheet.name.lower() for sheet in book.sheets]


async def load_game(book: xw.Book) -> Game | None:
    """The game on the Chess sheet, or None if there isn't any."""
    if not _has_sheet(book):
        return None
    return Game.from_json(await book.sheets[SHEET][STATE].get_value())


async def require_game(book: xw.Book) -> Game:
    if game := await load_game(book):
        return game
    raise xw.XlwingsError("There's no game in this workbook: start a new one first.")


async def prepare_sheet(book: xw.Book) -> None:
    """Add the Chess sheet, or reuse it if it has a game, and format it."""
    if not _has_sheet(book):
        sheet = book.sheets.add(SHEET, after=book.sheets[-1])
    elif await load_game(book):
        sheet = book.sheets[SHEET]
    else:
        raise xw.XlwingsError(
            f"This workbook already has a sheet called {SHEET} without a game: "
            "rename or delete it first."
        )
    sheet.show_gridlines = False
    sheet[STATE].number_format = ";;;"

    sheet["A:A"].column_width = 12
    sheet["B:B"].column_width = 20
    sheet["C:J"].column_width = SQUARE_SIZE
    sheet["K:K"].column_width = 20
    sheet["1:1"].row_height = 12
    sheet["2:2"].row_height = 36
    sheet["3:10"].row_height = SQUARE_SIZE
    sheet["11:11"].row_height = 20

    sheet[FRAME].color = FRAME_COLOR
    for labels in (sheet[RANKS], sheet[FILES]):
        labels.font.color = LABEL_COLOR
        labels.font.size = 10
    sheet[STATUS].font.color = STATUS_COLOR
    sheet[STATUS].font.size = 14
    sheet[STATUS].font.bold = True
    sheet[STATUS].horizontal_alignment = "center_across_selection"
    sheet[STATUS].vertical_alignment = "center"
    sheet[BOARD].font.name = PIECE_FONT
    sheet[BOARD].font.size = 30
    for cells in (sheet[BOARD], sheet[RANKS], sheet[FILES]):
        cells.horizontal_alignment = "center"
        cells.vertical_alignment = "center"
    sheet.activate()


def show_game(book: xw.Book, game: Game) -> None:
    """Write the game to the sheet and save it there."""
    sheet = book.sheets[SHEET]
    targets = game.targets
    grid = [[square_at(r, c, game.flipped) for c in range(8)] for r in range(8)]
    symbols = [[_symbol(game, targets, square) for square in row] for row in grid]

    board = sheet[BOARD]
    for r, row in enumerate(symbols):
        # Neighboring cells of the same color with a single write
        for color, cells in groupby(range(8), key=lambda c: row[c][1]):
            cells = list(cells)
            if color:
                board[r, cells[0] : cells[-1] + 1].font.color = color
    board.value = [[text for text, _ in row] for row in symbols]
    board.set_colors(
        [[_square_color(game, targets, square) for square in row] for row in grid]
    )

    sheet[RANKS].value = [[chess.square_rank(row[0]) + 1] for row in grid]
    sheet[FILES].value = [chess.FILE_NAMES[chess.square_file(s)] for s in grid[0]]
    sheet[STATUS][0, 0].value = game.status
    # Last, as the custom app updates when this cell changes
    sheet[STATE].value = game.to_json()
