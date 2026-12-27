"""The state of a game, independent of Excel."""

import json
from dataclasses import asdict, dataclass, field

import chess

from . import engine

PIECE_VALUES = {
    chess.PAWN: 1,
    chess.KNIGHT: 3,
    chess.BISHOP: 3,
    chess.ROOK: 5,
    chess.QUEEN: 9,
}
DRAWS = {
    chess.Termination.STALEMATE: "stalemate",
    chess.Termination.INSUFFICIENT_MATERIAL: "insufficient material",
    chess.Termination.SEVENTYFIVE_MOVES: "the 75-move rule",
    chess.Termination.FIVEFOLD_REPETITION: "repetition",
}


def color_name(color: chess.Color) -> str:
    return "White" if color == chess.WHITE else "Black"


@dataclass
class Game:
    human: str = "White"
    level: str = "Medium"
    # In UCI notation, e.g., "e2e4"
    moves: list[str] = field(default_factory=list)
    # The square of the piece to move, e.g., "e2"
    selected: str | None = None
    # A suggested move in UCI notation
    hint: str | None = None

    def __post_init__(self):
        if self.human not in ("White", "Black") or self.level not in engine.LEVELS:
            raise ValueError("Invalid game options")
        self.board = chess.Board()
        for move in self.moves:
            self.board.push_uci(move)  # raises a ValueError for illegal moves

    def to_json(self) -> str:
        return json.dumps(asdict(self), separators=(",", ":"))

    @classmethod
    def from_json(cls, text) -> "Game | None":
        """Return None if `text` isn't a saved game."""
        try:
            state = json.loads(text)
            # All fields have defaults, so "{}" would be a new game otherwise
            if not {"human", "level", "moves"} <= state.keys():
                return None
            return cls(**state)
        except (AttributeError, TypeError, ValueError):
            return None

    @property
    def human_color(self) -> chess.Color:
        return self.human == "White"

    @property
    def flipped(self) -> bool:
        """Whether Black is at the bottom of the board."""
        return self.human == "Black"

    @property
    def draw_reason(self) -> str | None:
        if outcome := self.board.outcome():
            return DRAWS.get(outcome.termination)
        # Players would have to claim these draws; here, the game ends right away
        if self.board.is_repetition(3):
            return "repetition"
        if self.board.is_fifty_moves():
            return "the 50-move rule"
        return None

    @property
    def is_over(self) -> bool:
        return self.board.is_checkmate() or self.draw_reason is not None

    @property
    def is_human_turn(self) -> bool:
        return self.board.turn == self.human_color and not self.is_over

    @property
    def is_computer_turn(self) -> bool:
        return self.board.turn != self.human_color and not self.is_over

    @property
    def targets(self) -> set[chess.Square]:
        """The squares that the selected piece can move to."""
        if not self.selected or not self.is_human_turn:
            return set()
        source = chess.parse_square(self.selected)
        return {m.to_square for m in self.board.legal_moves if m.from_square == source}

    @property
    def status(self) -> str:
        if self.board.is_checkmate():
            won = self.board.turn != self.human_color
            return "Checkmate: you win!" if won else "Checkmate: the computer wins"
        if reason := self.draw_reason:
            return f"Draw by {reason}"
        if self.is_computer_turn:
            return "The computer is thinking..."
        return "Check! Your turn" if self.board.is_check() else "Your turn"

    def _push(self, move: chess.Move) -> None:
        self.board.push(move)
        self.moves.append(move.uci())
        self.selected = self.hint = None

    def click(self, square: chess.Square) -> bool:
        """Select a piece or move the selected one. Return True if it moved."""
        if not self.is_human_turn:
            return False
        if square in self.targets:
            move = chess.Move(chess.parse_square(self.selected), square)
            if move not in self.board.legal_moves:
                move.promotion = chess.QUEEN  # nearly always the best choice
            self._push(move)
            return True
        name = chess.square_name(square)
        is_own_piece = self.board.color_at(square) == self.human_color
        self.selected = name if is_own_piece and name != self.selected else None
        self.hint = None
        return False

    def play_computer(self) -> None:
        self._push(engine.choose_move(self.board, engine.LEVELS[self.level]))

    @property
    def can_undo(self) -> bool:
        # If the computer starts, its first move can't be taken back
        return len(self.moves) > (0 if self.human_color == chess.WHITE else 1)

    def undo(self) -> None:
        """Take back the player's last move and the computer's reply."""
        if not self.can_undo:
            return
        while True:
            self.board.pop()
            self.moves.pop()
            if self.board.turn == self.human_color:
                break
        self.selected = self.hint = None

    def suggest(self) -> None:
        """Select the piece of a good move and mark where it should go."""
        if self.is_human_turn:
            move = engine.choose_move(self.board, engine.LEVELS["Medium"])
            self.hint = move.uci()
            self.selected = chess.square_name(move.from_square)

    def _points(self, color: chess.Color) -> int:
        """The value of the pieces on the board, which includes promoted pawns."""
        return sum(
            value * len(self.board.pieces(piece_type, color))
            for piece_type, value in PIECE_VALUES.items()
        )

    def snapshot(self) -> dict:
        """What the custom app shows."""
        replay = chess.Board()
        san = []
        # The captured pieces by their own color
        captured = {"White": [], "Black": []}
        for move in self.board.move_stack:
            san.append(replay.san(move))
            if replay.is_capture(move):
                # The target square is empty if a pawn is captured en passant
                piece_type = replay.piece_type_at(move.to_square) or chess.PAWN
                captured[color_name(not replay.turn)].append(piece_type)
            replay.push(move)

        return {
            "status": self.status,
            "is_over": self.is_over,
            "is_human_turn": self.is_human_turn,
            "can_undo": self.can_undo,
            "human": self.human,
            "level": self.level,
            "moves": san,
            # The player's lead in points, negative if the computer is ahead
            "lead": self._points(self.human_color) - self._points(not self.human_color),
            "captured": {
                color: [chess.piece_symbol(p) for p in sorted(pieces, reverse=True)]
                for color, pieces in captured.items()
            },
        }
