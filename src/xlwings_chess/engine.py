"""The computer opponent: picks moves with the Sunfish engine."""

import random
import time
from dataclasses import dataclass

import chess
import sunfish


@dataclass(frozen=True)
class Level:
    seconds: float
    max_depth: int | None = None
    # The share of moves that are picked at random
    random_moves: float = 0


LEVELS = {
    "Easy": Level(seconds=0.5, max_depth=2, random_moves=0.25),
    "Medium": Level(seconds=1, max_depth=4),
    "Hard": Level(seconds=3),
}


def _to_sunfish(move: chess.Move, white: bool) -> sunfish.Move:
    i = sunfish.parse(chess.square_name(move.from_square))
    j = sunfish.parse(chess.square_name(move.to_square))
    if not white:
        # Sunfish rotates the board, so that the side to move always moves up
        i, j = 119 - i, 119 - j
    promotion = chess.piece_symbol(move.promotion).upper() if move.promotion else ""
    return sunfish.Move(i, j, promotion)


def _to_chess(move: sunfish.Move, white: bool) -> chess.Move:
    i, j = (move.i, move.j) if white else (119 - move.i, 119 - move.j)
    return chess.Move.from_uci(
        sunfish.render(i) + sunfish.render(j) + move.prom.lower()
    )


def _positions(board: chess.Board) -> list[sunfish.Position]:
    """All positions of the game, which Sunfish needs to avoid repetitions."""
    positions = [sunfish.Position(sunfish.initial, 0, (True, True), (True, True), 0, 0)]
    for ply, move in enumerate(board.move_stack):
        positions.append(positions[-1].move(_to_sunfish(move, white=ply % 2 == 0)))
    return positions


def choose_move(board: chess.Board, level: Level) -> chess.Move:
    if random.random() < level.random_moves:
        return random.choice(list(board.legal_moves))

    searcher = sunfish.Searcher()
    start = time.time()
    searcher.deadline = start + level.seconds
    # Don't start another depth that likely can't be completed
    searcher.soft = start + level.seconds / 2
    # `best` is from the last completed depth, `candidate` from the current one
    best = candidate = None
    current_depth = 1
    try:
        for depth, gamma, score, move in searcher.search(_positions(board)):
            if depth > current_depth:
                best, current_depth = candidate or best, depth
            if level.max_depth and depth >= level.max_depth:
                searcher.soft = 0  # stop once this depth is completed
            if score >= gamma:
                if move is None:
                    break
                candidate = move
        best = candidate or best
    except sunfish.Stop:
        best = best or candidate

    if best:
        move = _to_chess(best, white=board.turn == chess.WHITE)
        if move in board.legal_moves:
            return move
    return random.choice(list(board.legal_moves))
