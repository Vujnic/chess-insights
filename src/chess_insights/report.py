"""Plain-English summary report, computed from the database and saved to reports/summary.md."""
from pathlib import Path

import chess
import psycopg

from chess_insights.db import CONNECTION, get_uci_moves

REPORT_PATH = Path(__file__).resolve().parents[2] / "reports" / "summary.md"

OUTCOME_SQL = """
    CASE
        WHEN g.my_result = 'win' THEN 'win'
        WHEN g.my_result IN ('agreed', 'repetition', 'stalemate', 'insufficient',
                             '50move', 'timevsinsufficient') THEN 'draw'
        ELSE 'loss'
    END
"""


def fetch(conn, sql):
    with conn.cursor() as cur:
        cur.execute(sql)
        return cur.fetchall()


def pct(part, whole):
    return 100.0 * float(part) / float(whole) if whole else 0.0


def table(headers, rows):
    lines = ["| " + " | ".join(headers) + " |",
             "|" + "|".join("---" for _ in headers) + "|"]
    for row in rows:
        lines.append("| " + " | ".join(str(cell) for cell in row) + " |")
    return lines


def n_fmt(n, limit=100):
    return f"{n:,}\\*" if n < limit else f"{n:,}"


SMALL_NOTE = "\\* Fewer than 100 games: a hint, not a result."


def times(a, b):
    return f"{a / b:.1f}" if b else "n/a"


# Set to False before publishing the report: opponents are then shown as "opponent (rating)".
SHOW_OPPONENT_NAMES = True

# Opponent username, read from the PGN header of each game (the other colour than mine).
OPPONENT_SQL = r"""
    CASE WHEN g.my_color = 'white'
         THEN substring(g.pgn from '\[Black "([^"]+)"\]')
         ELSE substring(g.pgn from '\[White "([^"]+)"\]')
    END
"""

MF_PER_GAME = """
    (SELECT game_uuid, count(*) AS n, count(*) FILTER (WHERE is_blunder) AS b
     FROM move_features GROUP BY game_uuid)
"""

RESULT_LABELS = {
    "checkmated": "checkmated",
    "timeout": "ran out of time",
    "resigned": "resigned",
    "abandoned": "abandoned",
}


def safe_section(conn, title, func):
    try:
        return func(conn)
    except Exception as exc:
        print(f"[report] section '{title}' failed: {exc!r}")
        return [f"## {title}", "", "_This section could not be generated._", ""]


def opponent_label(name, rating):
    if SHOW_OPPONENT_NAMES and name:
        return f"{name} ({rating})"
    return f"opponent ({rating})"


def move_label(game_uuid, ply, color, san):
    number = (ply + 1) // 2
    return f"{number}. {san}" if color == "white" else f"{number}... {san}"


def better_move(game_uuid, ply, best_uci):
    if not best_uci:
        return "n/a"
    board = chess.Board()
    for uci in get_uci_moves(game_uuid)[: ply - 1]:
        board.push(chess.Move.from_uci(uci))
    try:
        return board.san(chess.Move.from_uci(best_uci))
    except ValueError:
        return best_uci


def section_tilt(conn):
    rows = fetch(conn, f"""
        WITH base AS (
            SELECT g.uuid, g.played_at, {OUTCOME_SQL} AS outcome
            FROM games g WHERE g.time_class = 'blitz'
        ), lagged AS (
            SELECT *,
                   LAG(outcome, 1) OVER w AS p1,
                   LAG(outcome, 2) OVER w AS p2,
                   LAG(played_at, 1) OVER w AS t1,
                   LAG(played_at, 2) OVER w AS t2
            FROM base
            WINDOW w AS (ORDER BY played_at)
        ), bucketed AS (
            SELECT uuid, outcome,
                   CASE
                       WHEN t1 IS NULL OR played_at - t1 > interval '30 minutes'
                           THEN 'first game of a session'
                       WHEN p1 <> 'loss' THEN 'after a win or draw'
                       WHEN p2 = 'loss' AND t2 IS NOT NULL AND t1 - t2 <= interval '30 minutes'
                           THEN 'after 2+ losses in a row'
                       ELSE 'after 1 loss'
                   END AS bucket
            FROM lagged
        )
        SELECT b.bucket, count(*), count(*) FILTER (WHERE b.outcome = 'win'),
               coalesce(sum(mf.n), 0), coalesce(sum(mf.b), 0)
        FROM bucketed b
        LEFT JOIN {MF_PER_GAME} mf ON mf.game_uuid = b.uuid
        GROUP BY b.bucket
    """)
    data = {r[0]: r[1:] for r in rows}
    order = ["first game of a session", "after a win or draw", "after 1 loss", "after 2+ losses in a row"]
    out = ["## Playing after a loss", ""]
    after_ok = data.get("after a win or draw")
    after_bad = data.get("after 2+ losses in a row")
    if after_ok and after_bad and after_bad[0] >= 30:
        out.append(
            f"After two or more losses in a row I win {pct(after_bad[1], after_bad[0]):.0f}% of my games, "
            f"compared with {pct(after_ok[1], after_ok[0]):.0f}% after a win or draw. "
            "(A new session means more than 30 minutes since the previous game.)"
        )
        out.append("")
    out.extend(table(
        ["Situation", "Games", "Win rate", "Blunder rate"],
        [(k, n_fmt(data[k][0]), f"{pct(data[k][1], data[k][0]):.1f}%",
          f"{pct(data[k][3], data[k][2]):.1f}%") for k in order if k in data],
    ))
    out.append("")
    return out


def section_sessions(conn):
    rows = fetch(conn, f"""
        WITH base AS (
            SELECT g.uuid, g.played_at, {OUTCOME_SQL} AS outcome,
                   CASE WHEN LAG(g.played_at) OVER (ORDER BY g.played_at) IS NULL
                          OR g.played_at - LAG(g.played_at) OVER (ORDER BY g.played_at) > interval '30 minutes'
                        THEN 1 ELSE 0 END AS new_session
            FROM games g WHERE g.time_class = 'blitz'
        ), numbered AS (
            SELECT *, sum(new_session) OVER (ORDER BY played_at) AS session_id FROM base
        ), indexed AS (
            SELECT *, row_number() OVER (PARTITION BY session_id ORDER BY played_at) AS n FROM numbered
        )
        SELECT CASE WHEN i.n <= 3 THEN 'games 1-3 of a session'
                    WHEN i.n <= 6 THEN 'games 4-6 of a session'
                    ELSE 'game 7 or later' END AS bucket,
               count(*), count(*) FILTER (WHERE i.outcome = 'win'),
               coalesce(sum(mf.n), 0), coalesce(sum(mf.b), 0)
        FROM indexed i LEFT JOIN {MF_PER_GAME} mf ON mf.game_uuid = i.uuid
        GROUP BY 1
    """)
    data = {r[0]: r[1:] for r in rows}
    order = ["games 1-3 of a session", "games 4-6 of a session", "game 7 or later"]
    out = ["## Long sessions", "",
           "Does my play get worse the longer I keep playing in one sitting?", ""]
    out.extend(table(
        ["Position in the session", "Games", "Win rate", "Blunder rate"],
        [(k, n_fmt(data[k][0]), f"{pct(data[k][1], data[k][0]):.1f}%",
          f"{pct(data[k][3], data[k][2]):.1f}%") for k in order if k in data],
    ))
    out.append("")
    return out


def section_time_of_day(conn):
    rows = fetch(conn, f"""
        WITH base AS (
            SELECT g.uuid, {OUTCOME_SQL} AS outcome,
                   CASE
                       WHEN extract(hour FROM g.played_at AT TIME ZONE 'Europe/Belgrade') BETWEEN 5 AND 11
                           THEN 'morning (05-12)'
                       WHEN extract(hour FROM g.played_at AT TIME ZONE 'Europe/Belgrade') BETWEEN 12 AND 17
                           THEN 'afternoon (12-18)'
                       WHEN extract(hour FROM g.played_at AT TIME ZONE 'Europe/Belgrade') BETWEEN 18 AND 22
                           THEN 'evening (18-23)'
                       ELSE 'night (23-05)'
                   END AS bucket
            FROM games g WHERE g.time_class = 'blitz'
        )
        SELECT b.bucket, count(*), count(*) FILTER (WHERE b.outcome = 'win'),
               coalesce(sum(mf.n), 0), coalesce(sum(mf.b), 0)
        FROM base b LEFT JOIN {MF_PER_GAME} mf ON mf.game_uuid = b.uuid
        GROUP BY b.bucket
    """)
    data = {r[0]: r[1:] for r in rows}
    order = ["morning (05-12)", "afternoon (12-18)", "evening (18-23)", "night (23-05)"]
    out = ["## Time of day", "", "Local time (Europe/Belgrade).", ""]
    out.extend(table(
        ["Time of day", "Games", "Win rate", "Blunder rate"],
        [(k, n_fmt(data[k][0]), f"{pct(data[k][1], data[k][0]):.1f}%",
          f"{pct(data[k][3], data[k][2]):.1f}%") for k in order if k in data],
    ))
    out.append("")
    return out


def section_openings(conn):
    rows = fetch(conn, f"""
        WITH base AS (
            SELECT g.my_color,
                   trim(split_part(split_part(g.eco_url, '/', 5), '-', 1) || ' ' ||
                        split_part(split_part(g.eco_url, '/', 5), '-', 2)) AS opening,
                   {OUTCOME_SQL} AS outcome
            FROM games g
            WHERE g.time_class = 'blitz' AND g.eco_url IS NOT NULL
        )
        SELECT my_color, opening, count(*), count(*) FILTER (WHERE outcome = 'win')
        FROM base
        WHERE opening <> ''
        GROUP BY my_color, opening
        HAVING count(*) >= 15
        ORDER BY my_color, count(*) DESC
    """)
    out = ["## Openings", "",
           "Most played openings (at least 15 games), named by their first two words in chess.com's "
           "opening list.", ""]
    for colour in ("white", "black"):
        mine = [r for r in rows if r[0] == colour][:6]
        if not mine:
            continue
        out.append(f"**As {colour}**")
        out.append("")
        out.extend(table(
            ["Opening", "Games", "Win rate"],
            [(r[1], n_fmt(r[2]), f"{pct(r[3], r[2]):.0f}%") for r in mine],
        ))
        out.append("")
    return out


def section_endings(conn):
    ends = fetch(conn, f"""
        SELECT g.my_result, count(*) FROM games g
        WHERE g.time_class = 'blitz' AND {OUTCOME_SQL} = 'loss'
        GROUP BY 1 ORDER BY 2 DESC
    """)
    total_losses = sum(n for _, n in ends)
    winning_lost = fetch(conn, f"""
        WITH winning AS (
            SELECT game_uuid FROM move_features
            GROUP BY game_uuid
            HAVING count(*) FILTER (WHERE my_eval_before >= 300) >= 3
        )
        SELECT g.my_result, count(*)
        FROM winning w JOIN games g ON g.uuid = w.game_uuid
        WHERE {OUTCOME_SQL} = 'loss'
        GROUP BY 1 ORDER BY 2 DESC
    """)
    lost_total = sum(n for _, n in winning_lost)
    out = ["## How my losses end", "",
           "How I lose all my games, and how I lose the games where I was clearly winning "
           "at some point.", ""]
    all_map = dict(ends)
    won_map = dict(winning_lost)
    keys = [k for k, _ in ends]
    out.extend(table(
        ["How the game ended", "All losses", "Losses from a winning position"],
        [(RESULT_LABELS.get(k, k),
          f"{all_map.get(k, 0):,} ({pct(all_map.get(k, 0), total_losses):.0f}%)",
          f"{won_map.get(k, 0):,} ({pct(won_map.get(k, 0), lost_total):.0f}%)") for k in keys],
    ))
    out.append("")
    return out


def section_trend(conn):
    games_rows = fetch(conn, f"""
        SELECT to_char(date_trunc('quarter', g.played_at), 'YYYY-"Q"Q'),
               count(*), count(*) FILTER (WHERE {OUTCOME_SQL} = 'win'),
               round(avg(g.my_rating))
        FROM games g WHERE g.time_class = 'blitz' GROUP BY 1 ORDER BY 1
    """)
    blunder_rows = fetch(conn, """
        SELECT to_char(date_trunc('quarter', played_at), 'YYYY-"Q"Q'),
               count(*), count(*) FILTER (WHERE is_blunder)
        FROM move_features GROUP BY 1
    """)
    blunders = {q: (n, b) for q, n, b in blunder_rows}
    out = ["## Progress over time", "", "Per calendar quarter.", ""]
    out.extend(table(
        ["Quarter", "Games", "Win rate", "Avg rating", "Blunder rate"],
        [(q, n_fmt(n), f"{pct(w, n):.0f}%", int(r),
          f"{pct(blunders.get(q, (0, 0))[1], blunders.get(q, (0, 0))[0]):.1f}%")
         for q, n, w, r in games_rows],
    ))
    out.append("")
    return out


def top_moves_rows(conn, order_expr):
    return fetch(conn, f"""
        SELECT l.game_uuid, l.ply, l.color, l.san,
               {order_expr} AS swing,
               g.url, g.played_at, g.opp_rating, {OPPONENT_SQL} AS opponent,
               {OUTCOME_SQL} AS outcome, e0.best_uci
        FROM move_loss_wp l
        JOIN games g ON g.uuid = l.game_uuid
        LEFT JOIN evals e0 ON e0.game_uuid = l.game_uuid AND e0.ply = l.ply - 1
        WHERE l.is_mine AND g.time_class = 'blitz'
        ORDER BY swing DESC, l.loss_cp DESC, g.played_at DESC
        LIMIT 10
    """)


def section_top_moves(conn):
    gain_expr = "CASE WHEN l.color = 'white' THEN l.win_after - l.win_before ELSE l.win_before - l.win_after END"
    out = []

    costly = top_moves_rows(conn, "l.loss_wp")
    out += ["## My 10 costliest moves", "",
            "The moves after which my winning chances dropped the most, with what I should have played. "
            "Many of them hit the maximum (about 95 points): the position went from completely winning to "
            "completely lost, so ties are ordered by the pawn-value loss.", ""]
    out.extend(table(
        ["#", "Opponent", "Date", "I played", "Better was", "Win chance lost", "Result", "Game"],
        [(i, opponent_label(r[8], r[7]), f"{r[6]:%Y-%m-%d}",
          move_label(r[0], r[1], r[2], r[3]), better_move(r[0], r[1], r[10]),
          f"{float(r[4]):.0f} pts", r[9], f"[link]({r[5]})")
         for i, r in enumerate(costly, start=1)],
    ))
    out.append("")

    best = top_moves_rows(conn, gain_expr)
    out += ["## My 10 best moves", "",
            "The moves after which my winning chances rose the most, and who I played them against. "
            "These are usually tactics that the engine only saw one move later, so they are the moments "
            "where I found something strong.", ""]
    out.extend(table(
        ["#", "Opponent", "Date", "I played", "Win chance gained", "Result", "Game"],
        [(i, opponent_label(r[8], r[7]), f"{r[6]:%Y-%m-%d}",
          move_label(r[0], r[1], r[2], r[3]), f"+{float(r[4]):.0f} pts", r[9], f"[link]({r[5]})")
         for i, r in enumerate(best, start=1)],
    ))
    out.append("")
    return out


def extra_sections(conn):
    sections = [
        ("Playing after a loss", section_tilt),
        ("Long sessions", section_sessions),
        ("Time of day", section_time_of_day),
        ("Openings", section_openings),
        ("How my losses end", section_endings),
        ("Progress over time", section_trend),
        ("Top moves", section_top_moves),
    ]
    lines = []
    for title, func in sections:
        section = safe_section(conn, title, func)
        lines.extend(section)
        if any(line.startswith("|") and "\\*" in line for line in section):
            lines.extend([SMALL_NOTE, ""])
    return lines


def build_report(conn):
    total, first, last = fetch(
        conn,
        "SELECT count(*), min(played_at), max(played_at) FROM games WHERE time_class = 'blitz'",
    )[0]
    analyzed = fetch(conn, "SELECT count(DISTINCT game_uuid) FROM move_features")[0][0]
    outcomes = dict(fetch(
        conn,
        f"SELECT {OUTCOME_SQL}, count(*) FROM games g WHERE g.time_class = 'blitz' GROUP BY 1",
    ))
    wins, draws, losses = (outcomes.get(k, 0) for k in ("win", "draw", "loss"))
    start_rating = fetch(
        conn, "SELECT my_rating FROM games WHERE time_class = 'blitz' ORDER BY played_at ASC LIMIT 1")[0][0]
    end_rating = fetch(
        conn, "SELECT my_rating FROM games WHERE time_class = 'blitz' ORDER BY played_at DESC LIMIT 1")[0][0]
    peak_rating = fetch(
        conn, "SELECT max(my_rating) FROM games WHERE time_class = 'blitz'")[0][0]

    moves, blunders = fetch(
        conn, "SELECT count(*), count(*) FILTER (WHERE is_blunder) FROM move_features")[0]

    clock_rows = fetch(conn, """
        SELECT CASE WHEN clock_before < 10 THEN 'under 10 s'
                    WHEN clock_before < 30 THEN '10 to 30 s'
                    ELSE 'over 30 s' END AS bucket,
               count(*), count(*) FILTER (WHERE is_blunder)
        FROM move_features GROUP BY 1
    """)
    clock = {label: (n, b) for label, n, b in clock_rows}
    clock_order = ["under 10 s", "10 to 30 s", "over 30 s"]
    low_rate = pct(clock.get("under 10 s", (0, 0))[1], clock.get("under 10 s", (0, 0))[0])
    high_rate = pct(clock.get("over 30 s", (0, 0))[1], clock.get("over 30 s", (0, 0))[0])

    pos_rows = fetch(conn, """
        SELECT CASE WHEN my_eval_before < -200 THEN 'clearly worse'
                    WHEN my_eval_before < -50  THEN 'slightly worse'
                    WHEN my_eval_before <= 50  THEN 'equal'
                    WHEN my_eval_before <= 200 THEN 'slightly better'
                    ELSE 'clearly better' END AS bucket,
               count(*), count(*) FILTER (WHERE is_blunder)
        FROM move_features GROUP BY 1
    """)
    pos = {label: (n, b) for label, n, b in pos_rows}
    pos_order = ["clearly worse", "slightly worse", "equal", "slightly better", "clearly better"]

    phase_rows = fetch(conn, """
        SELECT CASE WHEN ply <= 20 THEN 'opening (moves 1-10)'
                    WHEN ply <= 60 THEN 'middlegame (moves 11-30)'
                    ELSE 'endgame (move 31+)' END AS phase,
               count(*), count(*) FILTER (WHERE is_blunder)
        FROM move_features GROUP BY 1
    """)
    phase = {label: (n, b) for label, n, b in phase_rows}
    phase_order = ["opening (moves 1-10)", "middlegame (moves 11-30)", "endgame (move 31+)"]

    color_rows = fetch(conn, f"""
        SELECT g.my_color, count(*),
               count(*) FILTER (WHERE {OUTCOME_SQL} = 'win')
        FROM games g WHERE g.time_class = 'blitz' GROUP BY 1
    """)
    color = {c: (n, w) for c, n, w in color_rows}
    color_blunders = {
        c: (n, b) for c, n, b in fetch(conn, """
            SELECT CASE WHEN is_white THEN 'white' ELSE 'black' END,
                   count(*), count(*) FILTER (WHERE is_blunder)
            FROM move_features GROUP BY 1
        """)
    }

    conv = dict(fetch(conn, f"""
        WITH winning AS (
            SELECT game_uuid
            FROM move_features
            GROUP BY game_uuid
            HAVING count(*) FILTER (WHERE my_eval_before >= 300) >= 3
        )
        SELECT {OUTCOME_SQL}, count(*)
        FROM winning w JOIN games g ON g.uuid = w.game_uuid
        GROUP BY 1
    """))
    conv_total = sum(conv.values())
    conv_win, conv_draw, conv_loss = (conv.get(k, 0) for k in ("win", "draw", "loss"))

    timeout_lost = fetch(conn, f"""
        WITH winning AS (
            SELECT game_uuid FROM move_features
            GROUP BY game_uuid
            HAVING count(*) FILTER (WHERE my_eval_before >= 300) >= 3
        )
        SELECT count(*) FROM winning w JOIN games g ON g.uuid = w.game_uuid
        WHERE g.my_result = 'timeout' AND {OUTCOME_SQL} = 'loss'
    """)[0][0]
    all_timeout = fetch(
        conn, "SELECT count(*) FROM games WHERE time_class = 'blitz' AND my_result = 'timeout'")[0][0]

    out = []
    out.append("# Chess insights: how I play blitz")
    out.append("")
    out.append(
        f"An analysis of {total:,} of my blitz games on chess.com "
        f"({first:%b %Y} to {last:%b %Y}), checked move by move with the Stockfish engine. "
        f"{analyzed:,} games and {moves:,} of my own moves were analysed in detail."
    )
    out.append("")
    out.append("## Key findings")
    out.append("")
    findings = []

    low_n = clock.get("under 10 s", (0, 0))[0]
    ratio = low_rate / high_rate if high_rate else 0
    if ratio >= 1.3:
        findings.append(
            f"**Low clock hurts.** With under 10 seconds left, {low_rate:.1f}% of my moves are blunders, "
            f"against {high_rate:.1f}% with more than 30 seconds ({ratio:.1f} times as often)."
        )
    else:
        findings.append(
            f"**Time pressure is not the main problem.** With under 10 seconds left {low_rate:.1f}% of my "
            f"moves are blunders, about the same as the {high_rate:.1f}% with more than 30 seconds. "
            f"I rarely get that low on the clock anyway ({low_n:,} of {moves:,} moves)."
        )

    # 2. Position type: riskiest vs calmest, ignoring 'clearly worse' (little left to lose there)
    candidates = {k: pct(b, n) for k, (n, b) in pos.items() if n >= 500 and k != "clearly worse"}
    if candidates:
        worst = max(candidates, key=candidates.get)
        best = min(candidates, key=candidates.get)
        findings.append(
            f"**Most blunders happen when the position is {worst}** ({candidates[worst]:.1f}% of moves), "
            f"and the fewest when it is {best} ({candidates[best]:.1f}%). When I am already clearly worse "
            f"the rate looks tiny ({pct(*pos.get('clearly worse', (0, 0))[::-1]):.1f}%) only because there is "
            f"little winning chance left to lose."
        )

    if phase:
        worst_phase = max(phase, key=lambda k: pct(phase[k][1], phase[k][0]))
        findings.append(
            f"**The {worst_phase} is where I slip most:** {pct(phase[worst_phase][1], phase[worst_phase][0]):.1f}% "
            f"of moves, against {pct(blunders, moves):.1f}% over the whole game."
        )

    if conv_total:
        findings.append(
            f"**Winning positions are not always converted.** In {conv_total:,} games I stood clearly "
            f"better at some point (about +3 pawns or more). I won {pct(conv_win, conv_total):.0f}% of them, "
            f"drew {pct(conv_draw, conv_total):.0f}% and lost {pct(conv_loss, conv_total):.0f}%."
        )

    if conv_loss:
        findings.append(
            f"**Winning games are often lost on the clock.** Of the {conv_loss:,} games I lost from a "
            f"winning position, {pct(timeout_lost, conv_loss):.0f}% were lost on time, compared with "
            f"{pct(all_timeout, losses):.0f}% of all my losses."
        )

    if blunders:
        findings.append(
            f"**Overall:** roughly one in {moves / blunders:.0f} of my moves is a blunder "
            f"({pct(blunders, moves):.1f}%)."
        )

    for i, text in enumerate(findings, start=1):
        out.append(f"{i}. {text}")
    out.append("")
    out.append("## The basics")
    out.append("")
    out.append(
        f"- Results: {wins:,} wins ({pct(wins, total):.0f}%), {draws:,} draws ({pct(draws, total):.0f}%), "
        f"{losses:,} losses ({pct(losses, total):.0f}%)."
    )
    out.append(f"- Blitz rating: started at {start_rating}, now {end_rating}, peak {peak_rating}.")
    out.append("")
    out.append("## Time pressure")
    out.append("")
    out.extend(table(
        ["Clock left before the move", "Moves", "Blunder rate"],
        [(k, f"{clock[k][0]:,}", f"{pct(clock[k][1], clock[k][0]):.1f}%")
         for k in clock_order if k in clock],
    ))
    out.append("")
    out.append("## Type of position")
    out.append("")
    out.append("How the position looked (by Stockfish) right before I moved.")
    out.append("")
    out.extend(table(
        ["Position", "Moves", "Blunder rate"],
        [(k, f"{pos[k][0]:,}", f"{pct(pos[k][1], pos[k][0]):.1f}%") for k in pos_order if k in pos],
    ))
    out.append("")
    out.append("## Game phase")
    out.append("")
    out.extend(table(
        ["Phase", "Moves", "Blunder rate"],
        [(k, f"{phase[k][0]:,}", f"{pct(phase[k][1], phase[k][0]):.1f}%") for k in phase_order if k in phase],
    ))
    out.append("")
    out.append("## White vs Black")
    out.append("")
    out.extend(table(
        ["Colour", "Games", "Win rate", "Blunder rate"],
        [(c, f"{color[c][0]:,}", f"{pct(color[c][1], color[c][0]):.1f}%",
          f"{pct(color_blunders[c][1], color_blunders[c][0]):.1f}%")
         for c in ("white", "black") if c in color and c in color_blunders],
    ))
    out.append("")
    out.extend(extra_sections(conn))
    out.append("## How to read this")
    out.append("")
    out.append(
        "- A **blunder** is a move after which my winning chances (by Stockfish, depth 12) dropped by "
        "20 percentage points or more.\n"
        "- Win chances are used instead of raw pawn-values so that throwing away an already-won game is "
        "not counted the same as a big mistake in an equal position.\n"
        "- Only my own blitz moves are counted. The first move of each game is skipped because there is "
        "nothing to compare it with.\n"
        "- Differences are descriptive: they show *when* mistakes happen, not proof of *why*."
    )
    out.append("")
    return "\n".join(out)


def main():
    with psycopg.connect(CONNECTION, autocommit=True) as conn:
        text = build_report(conn)
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(text)
    print(text)
    print(f"\nSaved to {REPORT_PATH}")


if __name__ == "__main__":
    main()
