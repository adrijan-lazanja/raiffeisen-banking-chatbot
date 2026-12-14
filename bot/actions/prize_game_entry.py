import json
from datetime import datetime, timezone

from redis.exceptions import RedisError

from core.actions_sdk import ActionInput, ActionResult, get_redis_client, run_action


GAME_NAME = 'the "Najbrži prst" (Fastest Finger) prize game'

# Runs atomically inside Redis, so concurrent entries cannot interleave between
# the "already entered?" check, the position assignment and the write.
# KEYS[1]: hash identity alias -> entry position
# KEYS[2]: list of entries in the order they were recorded
# ARGV: user_id, username, conversation_id, prize_1 ... prize_n
ENTER_GAME_SCRIPT = """
local participants_key = KEYS[1]
local entries_key = KEYS[2]
local user_id, username, conversation_id = ARGV[1], ARGV[2], ARGV[3]

local aliases = {}
if user_id ~= '' then aliases[#aliases + 1] = 'user_id:' .. user_id end
if username ~= '' then aliases[#aliases + 1] = 'username:' .. username end

for _, alias in ipairs(aliases) do
  local position = redis.call('HGET', participants_key, alias)
  if position then
    for _, other in ipairs(aliases) do
      redis.call('HSETNX', participants_key, other, position)
    end
    return {'already_entered', redis.call('LINDEX', entries_key, tonumber(position) - 1)}
  end
end

local position = redis.call('LLEN', entries_key) + 1
local prize = ARGV[3 + position]
local now = redis.call('TIME')
local entry = cjson.encode({
  position = position,
  prize = prize,
  user_id = user_id,
  username = username,
  conversation_id = conversation_id,
  entered_at_ms = tonumber(now[1]) * 1000 + math.floor(tonumber(now[2]) / 1000),
})

redis.call('RPUSH', entries_key, entry)
for _, alias in ipairs(aliases) do
  redis.call('HSET', participants_key, alias, position)
end

if prize then
  return {'won', entry}
end
return {'prize_pool_exhausted', entry}
"""


def handle(action_input: ActionInput) -> ActionResult:
    game_id = str(action_input.config.get("game_id", "najbrzi_prst"))
    prizes = [str(prize) for prize in action_input.config.get("prizes", [])]
    user = action_input.user

    variables = {"game_id": game_id, "prizes_total": len(prizes)}

    if user.is_anonymous or not (user.user_id or user.username):
        return ActionResult(
            ok=True,
            variables={**variables, "outcome": "rejected_anonymous"},
            assistant_message_override=(
                f"Only signed-in users can take part in {GAME_NAME}. "
                "Please start a new conversation as a known user and ask to enter again."
            ),
        )

    try:
        enter_game = get_redis_client().register_script(ENTER_GAME_SCRIPT)
        outcome, raw_entry = enter_game(
            keys=[
                f"prize_game:{game_id}:participants",
                f"prize_game:{game_id}:entries",
            ],
            args=[
                user.user_id or "",
                user.username or "",
                action_input.conversation.conversation_id or "",
                *prizes,
            ],
        )
    except RedisError as exc:
        # No message override: the route's static_response tells the user that
        # the entry could not be confirmed, without promising any prize.
        return ActionResult(
            ok=False,
            variables={**variables, "outcome": "technical_error"},
            error=f"Redis error: {exc}",
        )

    entry = json.loads(raw_entry)
    position = entry["position"]
    prize = entry.get("prize")

    return ActionResult(
        ok=True,
        variables={
            **variables,
            "outcome": outcome,
            "new_entry": outcome != "already_entered",
            "entry_position": position,
            "prize": prize,
            "entered_at": datetime.fromtimestamp(
                entry["entered_at_ms"] / 1000, tz=timezone.utc
            ).isoformat(),
        },
        assistant_message_override=build_message(outcome, position, prize, len(prizes)),
    )


def build_message(outcome: str, position: int, prize: str | None, prizes_total: int) -> str:
    if outcome == "won":
        return (
            f"Congratulations! Your entry in {GAME_NAME} was recorded as entry "
            f"number {position}. You have won: {prize}."
        )

    if outcome == "prize_pool_exhausted":
        return (
            f"Thank you for your interest. Unfortunately, all {prizes_total} prizes in "
            f"{GAME_NAME} have already been awarded, so the prize pool is exhausted."
        )

    if prize:
        return (
            f"You have already entered {GAME_NAME} and won: {prize}. "
            "Each user can take part only once and win at most one prize."
        )

    return (
        f"You have already entered {GAME_NAME}. All prizes had already been awarded "
        "at the time of your entry. Each user can take part only once."
    )


if __name__ == "__main__":
    run_action(handle)
