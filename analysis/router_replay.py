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

# Svako pitanje spajam s rutom odgovora koji dolazi nakon njega.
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
