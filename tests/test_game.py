import random

import chess
import pytest

from xlwings_chess import engine
from xlwings_chess.game import Game


def click(game, *names):
    return [game.click(chess.parse_square(name)) for name in names]


def test_select_and_move():
    game = Game()
    assert click(game, "e2") == [False]
    assert game.targets == {chess.E3, chess.E4}
    assert click(game, "e4") == [True]
    assert game.moves == ["e2e4"]
    assert game.selected is None
    assert game.is_computer_turn


def test_change_and_clear_selection():
    game = Game()
    click(game, "e2", "g1")
    assert game.selected == "g1"
    click(game, "g1")
    assert game.selected is None
    click(game, "g1", "e5")
    assert game.selected is None
    click(game, "e7")  # a piece of the computer
    assert game.selected is None


def test_clicks_are_ignored_when_its_not_the_players_turn():
    assert click(Game(human="Black"), "e7", "e5") == [False, False]


def test_save_and_load():
    game = Game(human="Black", level="Hard", moves=["e2e4"])
    click(game, "e7")
    loaded = Game.from_json(game.to_json())
    assert loaded == game
    assert loaded.board == game.board


@pytest.mark.parametrize(
    "text",
    [
        None,
        "",
        "text",
        5.0,
        "[]",
        "1",
        '{"a": 1}',
        "{}",
        '{"moves": []}',
        '{"human": "White", "level": "Medium", "moves": ["e2e5"]}',
        '{"human": "White", "level": "Expert", "moves": []}',
        '{"human": "White", "level": "Medium", "moves": [], "a": 1}',
    ],
)
def test_other_content_isnt_a_game(text):
    assert Game.from_json(text) is None


def test_promotion():
    moves = ["a2a4", "b7b5", "a4b5", "a7a6", "b5a6", "c8b7", "a6b7", "g8f6"]
    game = Game(moves=moves)
    assert click(game, "b7", "a8") == [False, True]
    assert game.moves[-1] == "b7a8q"


def test_castling_en_passant_and_captures():
    moves = [
        "e2e4",
        "a7a6",
        "e4e5",
        "d7d5",
        "e5d6",
        "c7d6",
        "g1f3",
        "b8c6",
        "f1e2",
        "c8g4",
    ]
    game = Game(moves=moves)
    click(game, "e1")
    assert chess.G1 in game.targets
    click(game, "g1")
    snapshot = game.snapshot()
    assert snapshot["moves"][-1] == "O-O"
    assert snapshot["moves"][4] == "exd6"
    assert snapshot["captured"] == {"White": ["p"], "Black": ["p"]}


def test_checkmate():
    moves = ["f2f3", "e7e5", "g2g4", "d8h4"]
    lost = Game(moves=moves)
    assert lost.is_over and not lost.is_human_turn and not lost.is_computer_turn
    assert lost.status == "Checkmate: the computer wins"
    assert Game(human="Black", moves=moves).status == "Checkmate: you win!"


def test_draw_by_repetition():
    game = Game(moves=["g1f3", "g8f6", "f3g1", "f6g8"] * 2)
    assert game.is_over
    assert game.status == "Draw by repetition"


def test_lead():
    assert Game().snapshot()["lead"] == 0
    # White captures two pawns and a bishop
    moves = ["a2a4", "b7b5", "a4b5", "a7a6", "b5a6", "c8b7", "a6b7", "g8f6"]
    assert Game(moves=moves).snapshot()["lead"] == 5
    assert Game(human="Black", moves=moves).snapshot()["lead"] == -5
    # Then a rook, while the pawn becomes a queen
    assert Game(moves=[*moves, "b7a8q"]).snapshot()["lead"] == 5 + 5 + 8


def test_undo():
    game = Game(moves=["e2e4", "e7e5", "g1f3", "b8c6"])
    game.undo()
    assert game.moves == ["e2e4", "e7e5"]
    # After the game is over, only the player's move may have to be taken back
    game = Game(human="Black", moves=["f2f3", "e7e5", "g2g4", "d8h4"])
    game.undo()
    assert game.moves == ["f2f3", "e7e5", "g2g4"]


def test_undo_keeps_the_computers_first_move():
    game = Game(human="Black", moves=["e2e4"])
    game.undo()
    assert game.moves == ["e2e4"]
    assert not game.can_undo


def test_hint():
    game = Game()
    game.suggest()
    assert chess.Move.from_uci(game.hint) in game.board.legal_moves
    # Clicking the marked square plays the move
    assert click(game, game.hint[2:4]) == [True]


@pytest.mark.parametrize("human", ["White", "Black"])
def test_engine_finds_mate_in_one(human):
    # The fool's mate for Black, and the scholar's mate for White
    moves = "f2f3 e7e5 g2g4" if human == "White" else "e2e4 e7e5 d1h5 b8c6 f1c4 g8f6"
    game = Game(human=human, level="Medium", moves=moves.split())
    game.play_computer()
    assert game.board.is_checkmate()


def test_engine_plays_legal_games(monkeypatch):
    # Covers castling, promotions and endgames for both colors
    level = engine.Level(seconds=0.05, max_depth=2)
    random.seed(1)
    for engine_color in (chess.WHITE, chess.BLACK):
        board = chess.Board()
        while not board.is_game_over() and board.ply() < 160:
            if board.turn == engine_color:
                move = engine.choose_move(board, level)
                assert move in board.legal_moves
            else:
                move = random.choice(list(board.legal_moves))
            board.push(move)
        # It shouldn't take long against random moves
        assert board.outcome() and board.outcome().winner == engine_color
