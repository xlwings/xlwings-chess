# xlwings-chess

xlwings-chess is an xlwings Studio plugin that lets you play chess against the computer in the Excel grid: click a piece, then click where it should go.

![A chess game in Excel with the xlwings Studio task pane showing the captured pieces and moves](https://raw.githubusercontent.com/xlwings/xlwings-chess/main/screenshot.png)

## Installation

1. In xlwings Studio, open `requirements.txt` and add:

   ```text
   xlwings-chess
   ```

2. Restart xlwings Studio.

The plugin requires xlwings Studio 2.0.0.123 or later.

## How to play

1. Switch to App Mode with `Ctrl+Shift+M` (Windows) or `Cmd+Shift+M` (macOS). If the workbook has its own App Mode view or uses other plugins with a page, select **Chess** under **Switch app**.
2. Choose your color and the level, then click **Start game**. This adds a sheet called `Chess` with the board.
3. Click one of your pieces: dots mark the empty squares it can move to, and red squares the pieces it can capture. Click one of them to move. The computer replies right away.

The page in App Mode shows the moves and the captured pieces. A number such as **+2** next to them shows who's ahead: it's the difference in the value of the pieces on the board (pawn 1, knight and bishop 3, rook 5, queen 9). It also has the following buttons:

- **Hint** selects a piece and marks a good square for it in blue. Click that square to play the move.
- **Undo** takes back your last move and the computer's reply.
- **New game** lets you choose the color and level again.

The game is saved in the workbook, so you can close it and continue later. You can also play without App Mode: run the **New chess game** script to start.

## Good to know

- Don't rename the `Chess` sheet, move the board, or edit cell A12, which stores the game.
- A pawn that reaches the last rank always becomes a queen.
- A game ends in a draw as soon as a position occurs for the third time or after 50 moves without a capture or pawn move.
- Excel doesn't respond while the computer is thinking, which takes up to 3 seconds on the **Hard** level.

## Development

Run the tests, which don't need Excel, and build the package:

```text
uv run pytest
uv build
```

The version comes from the git tag via `hatch-vcs`. To try the wheel in xlwings Studio, upload it under **Files** > **Import/Export** and add its path, e.g., `/data/xlwings_chess-0.1.0-py3-none-any.whl`, to the workbook's `requirements.txt`.

To release a new version, create a GitHub release with the version as the tag, without a `v` prefix, e.g., `gh release create 0.1.0 --generate-notes`. The release workflow then builds the package and publishes it to PyPI.

## License

xlwings-chess is licensed under the GPL-3.0-or-later, like the packages it builds on: [chess](https://github.com/niklasf/python-chess) for the rules and piece images, and [Sunfish](https://github.com/thomasahle/sunfish) for the computer's moves.
