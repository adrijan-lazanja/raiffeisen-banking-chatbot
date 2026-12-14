"""Izračun brojki i grafova za izvjestaj.md.

Pokretanje iz foldera analysis/:  python analiza.py
Potrebno: pandas, openpyxl, matplotlib
"""
import json
import re

import matplotlib.pyplot as plt
import pandas as pd

conversations = pd.read_excel("conversations_export.xlsx", sheet_name="Conversations")
messages = pd.read_excel("conversations_export.xlsx", sheet_name="Messages")
replay = pd.read_csv("router_replay.csv")

# Svako pitanje korisnika spajam s odgovorom bota koji dolazi odmah nakon njega.
messages = messages.sort_values(["conversation_id", "created_at"]).reset_index(drop=True)
next_message = messages.groupby("conversation_id").shift(-1)
questions = messages["role"] == "user"

turns = pd.DataFrame({
    "conversation": messages.loc[questions, "conversation_id"].str[:8],
    "user": messages.loc[questions, "external_user_id"].fillna("anonimni"),
    "question": messages.loc[questions, "content"],
    "route": next_message.loc[questions, "route_id"],
    "answer": next_message.loc[questions, "content"],
    "rating": next_message.loc[questions, "rating"].fillna("bez ocjene"),
    "handoff": next_message.loc[questions, "handoff_requested"].astype(bool),
    "documents": next_message.loc[questions, "retrieved_documents"].map(json.loads),
    "action": next_message.loc[questions, "action_result"].map(
        lambda value: json.loads(value) if isinstance(value, str) else None),
}).reset_index(drop=True)
turns["turn"] = turns.groupby("conversation").cumcount() + 1

# Ruta na koju bi poruka trebala ići (moja procjena). "nema" = tema koju bot ne pokriva.
EXPECTED = {
    "Can I apply for a personal loan?": "loan_info",
    "Can I open a savings account for my child?": "nema",
    "Can a bank employee call me?": "agent_handoff",
    "Did my salary arrive today?": "account_balance",
    "Do you support instant SEPA payments?": "nema",
    "Goodbye and thank you.": "small_talk",
    "Hello!": "small_talk",
    "How do I change my standing order?": "nema",
    "How do you decide if I am eligible for a loan?": "loan_info",
    "How much does an international transfer cost?": "nema",
    "I lost my debit card.": "card_blocking",
    "I need to speak to a human agent.": "agent_handoff",
    "I want a real person, please.": "agent_handoff",
    "I would like information about a personal loan.": "loan_info",
    "Increment my Redis demo counter and tell me its value.": "redis_counter",
    "My card was stolen, block it now!": "card_blocking",
    "Show my five latest transactions.": "account_balance",
    "Someone stole my credit card.": "card_blocking",
    "Thanks for your help.": "small_talk",
    "There are transactions on my card that I did not make.": "card_blocking",
    "This bot is not helping. Connect me to support.": "agent_handoff",
    "What documents do I need for a home loan?": "loan_info",
    "What documents do I need?": "loan_info",  # nastavak nakon pitanja o kreditu
    "What is my current account balance?": "account_balance",
    "What is the daily ATM withdrawal limit?": "nema",
    "What is the interest rate on a car loan?": "loan_info",
    "What is the weather in Zagreb?": "weather_lookup",
    "Who are you?": "small_talk",
}
turns["expected"] = turns["question"].map(EXPECTED)


def wrong_content(t):
    """Ruta je dobra, ali odgovor nije (nađeno ručnim pregledom)."""
    if t.route == "redis_counter":
        return str(t.action["variables"]["counter_value"]) not in re.findall(r"\d+", t.answer)
    if t.route == "small_talk" and re.search(r"thank|goodbye", t.question, re.I):
        return t.answer.startswith("Hello")
    if t.route == "card_blocking":
        return "Wait until tomorrow" in t.answer
    return False


def outcome(t):
    if t.expected == "nema":
        return "Nepodržana tema" if t.route == "fallback" else "Pogrešna ruta"
    if t.route != t.expected:
        return "Neuspjela predaja agentu" if t.expected == "agent_handoff" else "Pogrešna ruta"
    if t.action and not t.action["ok"]:
        return "Greška vanjskog API-ja"
    if t.route == "account_balance":
        return "Ograničenje funkcionalnosti"
    if wrong_content(t):
        return "Pogrešan sadržaj odgovora"
    return "Ispravno"


turns["outcome"] = turns.apply(outcome, axis=1)

RATINGS = ["positive", "negative", "bez ocjene"]


def ratings_by(column):
    table = pd.crosstab(turns[column], turns["rating"]).reindex(columns=RATINGS, fill_value=0)
    table["ukupno"] = table.sum(axis=1)
    return table.sort_values("ukupno", ascending=False)


def show(title, value):
    print(f"\n=== {title}\n{value}")


# ---------- Brojke za izvještaj ----------
show("Osnovno", pd.Series({
    "razgovora": len(conversations),
    "anonimnih razgovora": conversations.external_user_id.isna().sum(),
    "poznatih korisnika": conversations.external_user_id.nunique(),
    "pitanja korisnika": len(turns),
    "razgovora s dva pitanja": (turns.turn == 2).sum(),
    "različitih pitanja": turns.question.nunique(),
    "pozitivnih ocjena": (turns.rating == "positive").sum(),
    "negativnih ocjena": (turns.rating == "negative").sum(),
    "bez ocjene": (turns.rating == "bez ocjene").sum(),
    "razgovora predanih agentu": (conversations.status == "handoff_requested").sum(),
}))
by_route = ratings_by("route")
by_outcome = ratings_by("outcome")
show("Ocjene po ruti", by_route)
show("Ocjene po ishodu", by_outcome)
show("Fallback", turns[turns.route == "fallback"].groupby(["question", "expected"]).size())
show("Zahtjevi za agentom", turns[turns.expected == "agent_handoff"].groupby(["route", "rating"]).size())
show("handed_to_agent == handoff_requested u svim porukama",
     (messages.handed_to_agent == messages.handoff_requested).all())
show("Ocjene po korisniku", turns.groupby("user")["rating"].value_counts().unstack(fill_value=0))
show("Anonimni i poznati korisnici", pd.crosstab(turns.user == "anonimni", turns.rating))
show("Drugo pitanje u razgovoru", turns[turns.turn == 2].groupby(["route", "rating"]).size())

redis = turns[turns.route == "redis_counter"]
weather = turns[turns.route == "weather_lookup"]
show("Redis: broj u odgovoru ne odgovara akciji", redis.apply(wrong_content, axis=1).sum())
show("Redis: vrijednosti kod anonimnih razgovora (svaki ima svoj ključ)",
     [a["variables"]["counter_value"] for a in redis[redis.user == "anonimni"].action])
show("Vrijeme: uspješni odgovori koji spominju 'partly cloudy'",
     f"{weather.answer.str.contains('partly cloudy').sum()} od {sum(a['ok'] for a in weather.action)}")

rag_routes = ["loan_info", "card_blocking"]
show("Kvaliteta podataka", pd.Series({
    "pitanja s više različitih ruta": (turns.groupby("question").route.nunique() > 1).sum(),
    "RAG odgovori bez dokumenta": (turns.route.isin(rag_routes) & (turns.documents.map(len) == 0)).sum(),
    "razmaci između razgovora (min)": sorted(conversations.created_at.sort_values().diff().dropna()
                                             .dt.total_seconds().div(60).round().unique()),
}))

# Replay: koliko poruka router stavi na očekivanu rutu.
new_routes = {
    "How much does an international transfer cost?": "payments_transfers",
    "Do you support instant SEPA payments?": "payments_transfers",
    "How do I change my standing order?": "payments_transfers",
    "Can I open a savings account for my child?": "savings_accounts",
    "What is the daily ATM withdrawal limit?": "card_limits",
}
replay["expected"] = replay.message.map(EXPECTED).replace("nema", "fallback")
replay["expected_new"] = replay.message.map(new_routes).fillna(replay.expected)
in_history = (turns.route == turns.expected.replace("nema", "fallback")).sum()
original = replay.occurrences[replay.original_route == replay.expected].sum()
current = replay.occurrences[replay.current_route == replay.expected_new].sum()
show("Poruke na očekivanoj ruti (od 110)",
     f"povijest: {in_history}, originalne rute: {original}, nove rute: {current}")

# ---------- Grafovi ----------
COLORS = {"positive": "#257de0", "negative": "#ec4647", "bez ocjene": "#a3a3a3"}
LABELS = {"positive": "pozitivna", "negative": "negativna", "bez ocjene": "bez ocjene"}


def chart(table, title, file_name):
    table = table.iloc[::-1]
    fig, ax = plt.subplots(figsize=(9, 0.42 * len(table) + 1.3))
    left = 0
    for rating in RATINGS:
        ax.barh(table.index, table[rating], left=left, height=0.6, color=COLORS[rating],
                edgecolor="white", linewidth=2, label=LABELS[rating])
        left = left + table[rating]
    for y, total in enumerate(table["ukupno"]):
        ax.text(total + 0.5, y, total, va="center")
    ax.set_title(title, loc="left", fontweight="bold", pad=28)
    ax.legend(ncols=3, loc="lower left", bbox_to_anchor=(0, 1), frameon=False)
    ax.set_xlabel("broj odgovora bota")
    ax.xaxis.grid(color="#e7e7e7")
    ax.set_axisbelow(True)
    for side in ["top", "right", "bottom"]:
        ax.spines[side].set_visible(False)
    fig.tight_layout()
    fig.savefig(file_name, dpi=110)


chart(by_route, "Ocjene po ruti koju je odabrao router", "graf_ocjene_po_rutama.png")
chart(by_outcome.reindex(["Ispravno", "Ograničenje funkcionalnosti", "Greška vanjskog API-ja",
                          "Nepodržana tema", "Pogrešna ruta", "Neuspjela predaja agentu",
                          "Pogrešan sadržaj odgovora"]),
      "Ocjene po stvarnom ishodu odgovora", "graf_ishodi.png")
