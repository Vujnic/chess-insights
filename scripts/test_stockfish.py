import shutil

import chess
import chess.engine

STOCKFISH_PATH = shutil.which("stockfish")
if STOCKFISH_PATH is None:
    raise SystemExit("Stockfish nije pronađen. Proveri: brew install stockfish")

print(f"Koristim Stockfish: {STOCKFISH_PATH}")

board = chess.Board()
engine = chess.engine.SimpleEngine.popen_uci(STOCKFISH_PATH)

try:
    info = engine.analyse(board, chess.engine.Limit(depth=12))
    score = info["score"].white()

    print("Sirovi rezultat:", info["score"])
    print("Centipawns (beli):", score.score(mate_score=100000))
finally:
    engine.quit()