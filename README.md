# chess-insights

![CI](https://github.com/Vujnic/chess-insights/actions/workflows/ci.yml/badge.svg)

What do my chess mistakes have in common? I downloaded all my blitz games from chess.com, had Stockfish
check every move, stored the results in PostgreSQL and used SQL and machine learning to find out
**when I blunder and how well that can be predicted**.

Python 3.12, PostgreSQL 16 (Docker), Stockfish, python-chess, pandas, scikit-learn, pytest, GitHub Actions.

## What I found

1,982 blitz games (Jan 2023 to Dec 2026, rating roughly 650 to 1,100), 62,939 of my own moves.
A *blunder* is a move after which my winning chances drop by 20 percentage points or more.
Overall, **6.8% of my moves are blunders** (about one in 15).

![When do my blunders happen?](reports/figures/blunder_rates.png)

- **Time pressure is not the main problem.** With under 10 seconds left 7.2% of my moves are blunders,
  about the same as with more than 30 seconds (6.8%). I rarely get that low on the clock anyway.
- **The middlegame is where I slip most:** 8.9% of moves, against 5.0% in the opening and the endgame.
- **Slightly worse positions are the most dangerous** (13.8% blunders), calm equal positions the safest (6.0%).
  When I am already clearly worse the rate looks tiny (1.0%) only because there is little left to lose.
- **Winning positions are not always converted.** In 1,154 games I was clearly better (about +3 pawns) at some
  point: I won 69% of them and lost 26%.
- **Those losses often come on the clock.** Running out of time is only 10% of all my losses, but 23% of the
  games I lost from a winning position.
- Hints only (small samples, 85 games): after two or more losses in a row I win 39% of my games, against 51%
  after a win or draw. The blunder rate does not change.

`python -m chess_insights.report` writes all of this, plus openings, sessions, time of day and my
10 costliest and 10 best moves, as a plain-English report to `reports/summary.md`.

## Can a model predict my blunders?

A gradient boosting classifier predicts, before each move, whether it will be a blunder. It is trained on the
older 80% of my games and tested on the newest 20% (a time-based split, so it never trains on the future).
Only 6.2% of test moves are blunders, so I look at PR-AUC (a random model scores 0.062) as well as ROC-AUC.

![Model comparison](reports/figures/model_comparison.png)

| Model | ROC-AUC | PR-AUC |
|---|---|---|
| Always "not a blunder" | 0.500 | 0.062 |
| Logistic regression (clock, rating, Stockfish eval) | 0.694 | 0.129 |
| + new features (abs eval, low time, time ratio) | 0.736 | 0.166 |
| Gradient boosting | 0.806 | 0.215 |
| + board position (material, hanging pieces, ...) | **0.827** | **0.229** |
| Without Stockfish (clock + board only) | 0.744 | 0.138 |

![Riskiest moves](reports/figures/top_moves.png)

**Honest reading:** the model finds real signal but is not a blunder detector. Of the 5% of moves it rates
riskiest, 27% are blunders (4.3 times the base rate), yet that only catches 21% of all blunders. It is useful for
reviewing a game afterwards ("look at these moves first"). It could not warn me during a game: without
Stockfish's evaluation, which a player does not have, the top 5% hits only 18%.

The Stockfish evaluation is by far the strongest feature, followed by material balance and move number.
Counting hanging pieces added almost nothing, probably because at this level blunders are mostly
forks, checks and mates rather than loose pieces.

## How it works

```mermaid
flowchart LR
    A[chess.com API] -->|fetch| B[data/raw JSON]
    B -->|load| C[(PostgreSQL<br/>games, moves)]
    C -->|analyze: Stockfish depth 12| D[(evals)]
    C -->|board: python-chess| E[(board_features)]
    D --> F[SQL views<br/>move_loss, move_loss_wp,<br/>move_features, move_features_board]
    E --> F
    F --> G[report.py<br/>reports/summary.md]
    F --> H[train.py / charts.py<br/>models and figures]
```

| Step | What it does |
|---|---|
| `schema` | creates the tables |
| `fetch` | downloads monthly game archives (the current month is refreshed, older ones are skipped) |
| `load` | parses games and moves (PGN, clocks) into `games` and `moves` |
| `analyze` | Stockfish evaluation after every move; resumable, one game per transaction |
| `board` | position features before each of my moves |
| `views` | the SQL views below |
| `report` | the plain-English report |
| `charts` | the figures in this README |

Every step can be repeated safely (`ON CONFLICT DO NOTHING`, "only games without evaluations").

The views build on each other: `move_loss` (centipawn loss per move) -> `move_loss_wp` (loss in win-chance points)
-> `move_features` (one row per move of mine, with clock and context, and the `is_blunder` label)
-> `move_features_board` (plus board features).

## Run it yourself

```bash
docker compose up -d                          # PostgreSQL on port 5433
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
brew install stockfish                        # or: apt install stockfish
export CHESS_USERNAME=your_chess_com_name
export PYTHONPATH=src

python -m chess_insights.pipeline             # everything; the first run analyses every game (about 1.2 s each)
python -m chess_insights.pipeline --only report,charts
python -m chess_insights.pipeline --skip fetch
python -m chess_insights.train                # model comparison printed to the console
```

In PyCharm: mark `src` as Sources Root and run `pipeline.py` with the Play button (parameters, e.g. `--skip fetch`,
go in the run configuration). The database connection can be changed with `CHESS_INSIGHTS_DSN`.

## Design decisions

- **Win chances instead of centipawns.** A centipawn loss means different things in different positions: giving
  back 300 centipawns in a hopeless position changes nothing. I convert Stockfish's score with a logistic curve
  (`100 / (1 + exp(-0.00368 * cp))`, scores clipped to +-1000) and measure the drop in win chances. Switching metric
  changed the picture: in hopeless positions the "blunder rate" fell from 3.5% to 0.1%.
- **Time-based split.** Random splits would let the model learn from games played after the ones it is tested on.
- **PR-AUC and a baseline.** With 6% positives, accuracy is meaningless (always answering "no" scores 94%).
- **Logic in SQL where it is a query** (loss, labels, windows with `LAG`), in Python where it is a model or needs
  a chess library (board features).

## Limitations

- One player, one rating range. Nothing here says how other players behave.
- Stockfish at depth 12 is accurate enough for blitz at this level, but not perfect. Its evaluation is also an
  input to the model, which makes the model an *after-the-game* tool.
- The blunder label is partly structural: win chances change fastest in unbalanced positions, so a 20-point drop is
  more likely there. Some of the model's signal comes from the definition itself.
- The first move of each game is skipped, and clock increments are ignored.
- All models are compared on the same test set and hyperparameters are not tuned, so differences of about
  0.01 ROC-AUC are within noise. A separate validation set would be the next step.
- Several breakdowns (after losses, time of day, long sessions) rest on a few dozen to a few hundred games;
  the report marks those with an asterisk.

## Tests

```bash
pytest
```

Unit tests cover move parsing, game parsing, board features and dataset helpers. SQL tests build a tiny game
in the database and check the views (loss, win-chance drop, blunder label, features); they are skipped when no
database is available. GitHub Actions runs everything against a PostgreSQL service on each push.

## Project layout

```
src/chess_insights/   fetch, load, analyze, board_features, report, charts, train, pipeline, db, ...
sql/                  schema.sql, views.sql
tests/                pytest tests
reports/figures/      figures used in this README
```

Personal data: `data/` (raw games) and `reports/summary.md` (contains opponents' usernames) are not committed.
