"""Replays every distinct user message from the original conversation history
through the semantic router: once with the original routes and once with the
current routes (including the routes added in tasks 1 and 2).

Run from the repository root while the app is running and data/app.db holds
the original 100 conversations:

    docker compose exec -T api uv run python - < analysis/router_replay.py > analysis/router_replay.csv
"""
import csv
import sqlite3
import sys
from collections import Counter, defaultdict

from core.config_loader import load_bot_config
from core.semantic_router import SemanticRouter


ORIGINAL_ROUTE_IDS = {
    "card_blocking",
    "loan_info",
    "account_balance",
    "small_talk",
    "agent_handoff",
    "redis_counter",
    "weather_lookup",
}

config = load_bot_config("bot")
original_config = config.model_copy(
    update={"routes": [r for r in config.routes if r.id in ORIGINAL_ROUTE_IDS]}
)
routers = {
    "original": SemanticRouter.from_config(original_config),
    "current": SemanticRouter.from_config(config),
}

connection = sqlite3.connect("file:data/app.db?mode=ro", uri=True)
rows = connection.execute(
    "SELECT conversation_id, role, content, detected_route_id "
    "FROM chatmessage ORDER BY conversation_id, created_at"
).fetchall()

# Pair every user message with the route of the assistant reply that follows it.
recorded_routes: dict[str, Counter] = defaultdict(Counter)
for (conversation_id, role, content, _), next_row in zip(rows, rows[1:]):
    if role == "user" and next_row[0] == conversation_id and next_row[1] == "assistant":
        recorded_routes[content][next_row[3]] += 1

writer = csv.writer(sys.stdout, lineterminator="\n")
writer.writerow(
    [
        "message",
        "occurrences",
        "recorded_routes",
        "original_route",
        "original_confidence",
        "current_route",
        "current_confidence",
    ]
)
for message, routes in sorted(recorded_routes.items()):
    original = routers["original"].route(message)
    current = routers["current"].route(message)
    writer.writerow(
        [
            message,
            sum(routes.values()),
            "; ".join(f"{route}={count}" for route, count in routes.most_common()),
            original.route_id,
            round(original.confidence, 3),
            current.route_id,
            round(current.confidence, 3),
        ]
    )
