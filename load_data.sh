#!/bin/bash

set -euo pipefail

cd "$(dirname "$0")"

SOURCE="$HOME/twitter_postgres_indexes"

case "${1:-dev}" in
    dev)
        COMPOSE=docker-compose.yml
        DATABASE=hello_flask_dev
        TWEET_LIMIT=100000
        USER_LIMIT=200000
        ;;
    prod)
        COMPOSE=docker-compose.prod.yml
        DATABASE=hello_flask_prod
        TWEET_LIMIT=2000000
        USER_LIMIT=5000000
        ;;
    *)
        echo "Usage: $0 [dev|prod]"
        exit 1
        ;;
esac

echo "Loading data into $DATABASE..."

{
    cat <<'SQL'
BEGIN;

CREATE TEMP TABLE stage_users (
    id_users BIGINT,
    screen_name TEXT,
    created_at TIMESTAMPTZ,
    priority INT
);

CREATE TEMP TABLE stage_tweets (
    id_tweets BIGINT,
    id_users BIGINT,
    text TEXT,
    created_at TIMESTAMPTZ
);
SQL

    (
        cd "$SOURCE"

        docker compose exec -T pg_normalized_batch \
            psql -X -qAt -v ON_ERROR_STOP=1 \
            -v tweet_limit="$TWEET_LIMIT" \
            -v user_limit="$USER_LIMIT" <<'SQL'

CREATE TEMP TABLE sampled_tweets AS
SELECT id_tweets, id_users, text, created_at
FROM tweets
WHERE id_tweets > 0
  AND id_users > 0
  AND text IS NOT NULL
  AND created_at IS NOT NULL
LIMIT :tweet_limit;

CREATE TEMP TABLE needed_users AS
SELECT DISTINCT id_users
FROM sampled_tweets;

CREATE UNIQUE INDEX ON needed_users (id_users);
ANALYZE needed_users;

SELECT 'COPY stage_users FROM STDIN;';

COPY (
    SELECT DISTINCT ON (u.id_users)
        u.id_users, u.screen_name, u.created_at, 0
    FROM users u
    JOIN needed_users n ON u.id_users = n.id_users
    WHERE u.screen_name IS NOT NULL
      AND u.created_at IS NOT NULL
    ORDER BY u.id_users, u.screen_name
) TO STDOUT;

SELECT chr(92) || '.';

SELECT 'COPY stage_users FROM STDIN;';

COPY (
    SELECT id_users, screen_name, created_at, 1
    FROM users
    WHERE id_users > 0
      AND screen_name IS NOT NULL
      AND created_at IS NOT NULL
    LIMIT :user_limit
) TO STDOUT;

SELECT chr(92) || '.';

SELECT 'COPY stage_tweets FROM STDIN;';

COPY sampled_tweets TO STDOUT;

SELECT chr(92) || '.';
SQL
    ) || exit 1

    cat <<'SQL'
INSERT INTO users (id_users, screen_name, created_at)
SELECT id_users, screen_name, created_at
FROM stage_users
ORDER BY priority
ON CONFLICT DO NOTHING;

INSERT INTO tweets (id_tweets, id_users, text, created_at)
SELECT t.id_tweets, t.id_users, t.text, t.created_at
FROM stage_tweets t
JOIN users u ON t.id_users = u.id_users
ON CONFLICT DO NOTHING;

SELECT setval(
    pg_get_serial_sequence('users', 'id_users'),
    COALESCE(MAX(id_users), 1),
    MAX(id_users) IS NOT NULL
)
FROM users;

SELECT setval(
    pg_get_serial_sequence('tweets', 'id_tweets'),
    COALESCE(MAX(id_tweets), 1),
    MAX(id_tweets) IS NOT NULL
)
FROM tweets;

COMMIT;

ANALYZE users;
ANALYZE tweets;

REFRESH MATERIALIZED VIEW search_words;
ANALYZE search_words;

SELECT COUNT(*) AS total_users FROM users;
SELECT COUNT(*) AS total_tweets FROM tweets;
SQL

} | docker compose -f "$COMPOSE" exec -T db \
    psql -X -U hello_flask -d "$DATABASE" \
    -v ON_ERROR_STOP=1

echo "Data loading complete."
