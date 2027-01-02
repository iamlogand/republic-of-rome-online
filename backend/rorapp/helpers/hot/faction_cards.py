from collections import Counter
from typing import List

from rorapp.classes.concession import Concession
from rorapp.helpers.hot.game_data import load_statesmen
from rorapp.helpers.hot.text import format_list, pluralize
from rorapp.models import Faction

MAX_FACTION_CARDS = 5

_CARDS_NAMED_AFTER_PEOPLE = ("assassin", "secret bodyguard", "tribune")


def count_excess_faction_cards(faction: Faction) -> int:
    """Return how many cards the faction must discard (1.11.2)."""
    return max(0, faction.card_count - MAX_FACTION_CARDS)


def get_card_display_name(card: str) -> str:
    if card.startswith("statesman:"):
        code = card[len("statesman:"):]
        statesmen = load_statesmen()
        return next(
            (k for k, v in statesmen.items() if v["code"] == code), card
        )
    if card.startswith("concession:"):
        value = card[len("concession:"):]
        concession = next((c for c in Concession if c.value == value), None)
        return concession.value.title() if concession else value
    return card


def describe_faction_cards(cards: List[str]) -> str:
    """List cards for a log, e.g. "2 tribunes and the mining concession"."""
    descriptions = []
    for card, count in Counter(cards).items():
        if card.startswith("statesman:"):
            descriptions.append(get_card_display_name(card))
        elif card.startswith("concession:"):
            descriptions.append(f"the {card[len('concession:'):]} concession")
        else:
            noun = card if card in _CARDS_NAMED_AFTER_PEOPLE else f"{card} card"
            article = "an" if noun[0] in "aeiou" else "a"
            descriptions.append(
                f"{article} {noun}" if count == 1 else pluralize(count, noun)
            )
    return format_list(descriptions)
