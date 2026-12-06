-- For a database created with the original schema.sql.
-- Removes duplicate projection rows (keeps the newest) and adds the unique key
-- that load_matchup_projections.py relies on. Safe to run once.
USE prediction_modeldb;

DELETE older FROM matchup_projections older
JOIN matchup_projections newer
  ON  older.player_name = newer.player_name
  AND older.team_abbreviation <=> newer.team_abbreviation
  AND older.opponent <=> newer.opponent
  AND older.projection_id < newer.projection_id;

ALTER TABLE matchup_projections
  ADD CONSTRAINT uq_matchup_projection
  UNIQUE (player_name, team_abbreviation, opponent);
