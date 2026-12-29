import shutil

import chess
import chess.engine

STOCKFISH_PATH = shutil.which("stockfish")
if STOCKFISH_PATH is None:
    raise SystemExit("Stockfish not found. Check: brew install stockfish")

print(f"Using Stockfish: {STOCKFISH_PATH}")

board = chess.Board()
engine = chess.engine.SimpleEngine.popen_uci(STOCKFISH_PATH)

try:
    info = engine.analyse(board, chess.engine.Limit(depth=12))
    score = info["score"].white()

    print("Raw score:", info["score"])
    print("Centipawns (white):", score.score(mate_score=100000))
finally:
    engine.quit()