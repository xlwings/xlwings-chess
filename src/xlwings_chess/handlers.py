"""Turns clicks on the board into moves."""

import xlwings as xw

from .scripts import finish_turn
from .sheet import BOARD, SHEET, clicked_squares, load_game, show_game


@xw.on("sheet.single_clicked", sheet=SHEET, range=BOARD)
async def board_clicked(book: xw.BookAsync, event: xw.Event):
    game = await load_game(book)
    if game is None:
        return  # an unrelated sheet that happens to be called Chess
    if game.is_computer_turn:
        # The computer's last search was interrupted
        await finish_turn(book, game)
        return
    # Clicks are combined if they arrive while something else is running
    for square in clicked_squares(event.address, game.flipped):
        if game.click(square):
            await finish_turn(book, game)
            return
    show_game(book, game)
