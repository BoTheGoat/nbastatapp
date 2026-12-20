-- Phase 1: model versions and projection history.
-- Run once on a database created before Phase 1 (after migrate_001).
USE prediction_modeldb;

ALTER TABLE matchup_projections ADD COLUMN model_version VARCHAR(32) AFTER pred_pra;

CREATE TABLE model_runs (
    model_version VARCHAR(32) PRIMARY KEY,
    trained_at DATETIME NOT NULL,
    train_rows INT,
    train_start DATE,
    train_end DATE,
    features TEXT,
    evaluation TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE projection_history (
    history_id INT AUTO_INCREMENT PRIMARY KEY,
    model_version VARCHAR(32) NOT NULL,
    player_id INT,
    player_name VARCHAR(100) NOT NULL,
    team_abbreviation VARCHAR(10),
    opponent VARCHAR(10),
    last_game_date DATE,
    pred_points DECIMAL(5,2),
    pred_rebounds DECIMAL(5,2),
    pred_assists DECIMAL(5,2),
    pred_pra DECIMAL(6,2),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_projection_history_run
        FOREIGN KEY (model_version) REFERENCES model_runs(model_version) ON DELETE CASCADE,
    CONSTRAINT uq_projection_history
        UNIQUE (model_version, player_name, team_abbreviation, opponent)
);
