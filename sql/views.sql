CREATE OR REPLACE VIEW move_loss AS
WITH evaluated AS (
    SELECT
        m.game_uuid,
        m.ply,
        m.color,
        m.is_mine,
        m.san,
        m.clock_left,
        LEAST(GREATEST(e.eval_cp, -1000), 1000) AS eval_after,
        LAG(LEAST(GREATEST(e.eval_cp, -1000), 1000))
            OVER (PARTITION BY e.game_uuid ORDER BY e.ply) AS eval_before
    FROM moves m
    JOIN evals e USING (game_uuid, ply)
)
SELECT
    *,
    GREATEST(0,
        CASE WHEN color = 'white'
             THEN eval_before - eval_after
             ELSE eval_after - eval_before
        END
    ) AS loss_cp
FROM evaluated
WHERE eval_before IS NOT NULL;

CREATE OR REPLACE VIEW move_loss_wp AS
SELECT
    t.*,
    GREATEST(0,
        CASE WHEN color = 'white'
             THEN win_before - win_after
             ELSE win_after - win_before
        END
    ) AS loss_wp
FROM (
    SELECT
        *,
        100 / (1 + exp(-0.00368208 * eval_before)) AS win_before,
        100 / (1 + exp(-0.00368208 * eval_after))  AS win_after
    FROM move_loss
) t;

CREATE OR REPLACE VIEW move_features AS
WITH mine AS (
    SELECT
        l.game_uuid,
        l.ply,
        l.color,
        l.clock_left,
        l.loss_cp,
        l.loss_wp,
        l.eval_before,
        g.played_at,
        g.my_rating,
        g.opp_rating,
        split_part(g.time_control, '+', 1)::int AS base_time
    FROM move_loss_wp l
    JOIN games g ON g.uuid = l.game_uuid
    WHERE l.is_mine
      AND g.time_class = 'blitz'
)
SELECT
    game_uuid,
    ply,
    played_at,
    (color = 'white') AS is_white,
    CASE WHEN color = 'white' THEN eval_before ELSE -eval_before END AS my_eval_before,
    my_rating - opp_rating AS rating_diff,
    COALESCE(LAG(clock_left) OVER w, base_time) AS clock_before,
    GREATEST(0, COALESCE(LAG(clock_left) OVER w, base_time) - clock_left) AS time_spent,
    COALESCE(LAG(loss_cp) OVER w, 0) AS prev_loss,
    (loss_wp >= 20) AS is_blunder
FROM mine
WINDOW w AS (PARTITION BY game_uuid ORDER BY ply);

CREATE OR REPLACE VIEW move_features_board AS
SELECT
    f.*,
    b.material_diff,
    b.total_material,
    b.n_legal,
    b.n_captures,
    b.in_check,
    b.opp_last_capture,
    b.opp_last_check,
    b.my_hanging,
    b.my_threatened,
    b.opp_hanging,
    b.opp_threatened
FROM move_features f
JOIN board_features b ON b.game_uuid = f.game_uuid AND b.ply = f.ply;
