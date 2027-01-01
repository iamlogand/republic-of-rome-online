from typing import List, Optional, Sequence, Tuple, Union
from abc import ABC, abstractmethod
import random
import re

from rorapp.models.fleet import Fleet
from rorapp.models.legion import Legion


class RandomResolver(ABC):
    """
    Abstract base class for randomness resolution.
    """

    @abstractmethod
    def roll_dice_values(self, count: int = 1) -> List[int]:
        """
        Roll 1d6 a given number of times, keeping the dice apart.

        Returns:
            One value per die, the black die first and the white dice after it
        """
        pass

    def roll_dice(self, count: int = 1, modifier: int = 0) -> int:
        """
        Roll 1d6 a given number of times.

        Args:
            count: Number of dice to roll, negative to subtract them (-1 for -1d6)
            modifier: Amount to add to the total

        Returns:
            Total from dice rolls with the sign and modifier applied
        """
        total = sum(self.roll_dice_values(abs(count)))
        return (total if count >= 0 else -total) + modifier

    def roll_dice_expression(self, expression: str) -> int:
        """
        Roll a dice expression printed on a card, such as "2d6-4" or "-1d6+1".

        Returns:
            Total from dice rolls with the sign and modifier applied
        """
        match = re.fullmatch(r"(-?)(\d)d6([+-]\d+)?", expression)
        assert match is not None, f"Unrecognised dice expression: {expression}"
        sign, count, modifier = match.groups()
        roll = self.roll_dice(int(count))
        return (-roll if sign else roll) + int(modifier or 0)

    @abstractmethod
    def select_casualties(
        self, units: Sequence[Union[Legion, Fleet]], count: int
    ) -> Tuple[List, List]:
        """
        Select which units are destroyed from a pool.

        Args:
            units: List or QuerySet of Fleet/Legion objects
            count: Number of units to destroy

        Returns:
            Tuple of (destroyed_units, surviving_units)
        """
        pass

    @abstractmethod
    def select_veteran(self, legions: Sequence[Legion]) -> Optional[Legion]:
        """
        Select which legion is promoted to veteran status.

        Args:
            legions: List or QuerySet of Legion objects eligible for promotion

        Returns:
            The promoted Legion, or None if there are no eligible legions
        """
        pass

    @abstractmethod
    def draw_mortality_chits(self, count: int = 1) -> List[str]:
        """
        Draw mortality chits for senator death checks.

        Args:
            count: Number of chits to draw

        Returns:
            List of chit codes
        """
        pass

    @abstractmethod
    def shuffle_cards(self, cards: Sequence[str]) -> List[str]:
        """
        Return cards in shuffled order without modifying the input sequence.
        """
        pass

    @abstractmethod
    def shuffle(self, items: Sequence) -> List:
        """
        Return items in shuffled order without modifying the input sequence.
        Generic version of shuffle_cards that works on any type.
        """
        pass


class RealRandomResolver(RandomResolver):
    """
    Randomness resolver with genuinely random outcomes.
    """

    def roll_dice_values(self, count: int = 1) -> List[int]:
        return [random.randint(1, 6) for _ in range(count)]

    def select_casualties(
        self, units: Sequence[Union[Legion, Fleet]], losses: int
    ) -> Tuple[List, List]:
        units_list = list(units)
        random.shuffle(units_list)

        destroyed = units_list[:losses]
        survivors = units_list[losses:]

        destroyed.sort(key=lambda u: u.number)
        survivors.sort(key=lambda u: u.number)

        return destroyed, survivors

    def select_veteran(self, legions: Sequence[Legion]) -> Optional[Legion]:
        legions_list = list(legions)
        if not legions_list:
            return None
        return random.choice(legions_list)

    def draw_mortality_chits(self, count: int = 1) -> List[str]:

        # Build a bag of chits
        lowest_code = 1
        highest_code = 30
        codes = list(range(lowest_code, highest_code + 1))
        numbered_chits = list(map(lambda code: str(code), codes))
        non_numbered_chits = ["none", "none", "none", "none", "draw 2", "draw 2"]
        chits = numbered_chits + non_numbered_chits
        random.shuffle(chits)

        # Draw chits
        drawn_codes = []
        to_draw = count
        while to_draw > 0:
            to_draw -= 1

            # If there are no chits left, except the "Draw 2"s, then stop
            if len(chits) == 2:
                break

            # Draw the "Draw 2" chit
            chit_to_draw = chits[-1]
            if chit_to_draw == "draw 2":
                random.shuffle(chits)
                to_draw += 2
                continue

            # Draw any other chit, keeping blanks so that capture can tell
            # which chit was drawn last (1.10.71)
            drawn_codes.append(chits.pop())

        return drawn_codes

    def shuffle_cards(self, cards: Sequence[str]) -> List[str]:
        shuffled_cards = list(cards)
        random.shuffle(shuffled_cards)
        return shuffled_cards

    def shuffle(self, items: Sequence) -> List:
        result = list(items)
        random.shuffle(result)
        return result


class FakeRandomResolver(RandomResolver):
    """
    Randomness resolver with controllable outcomes.
    """

    def __init__(self) -> None:
        self.dice_rolls: List[Union[int, List[int]]] = []
        self.land_casualty_order: List[List[str]] = []
        self.naval_casualty_order: List[List[str]] = []
        self.veteran_order: List[str] = []
        self.mortality_chits: List[List[str]] = []
        self.card_shuffle_results: List[List[str]] = []

    def roll_dice_values(self, count: int = 1) -> List[int]:
        if not self.dice_rolls:
            raise ValueError("Dice roll not set in FakeRandomResolver.")
        roll = self.dice_rolls.pop(0)
        if isinstance(roll, list):
            return roll

        # A queued total says nothing about the individual dice, so spread it
        # across them; queue a list of dice when one die's value matters
        base, remainder = divmod(roll, count)
        return [base + 1] * remainder + [base] * (count - remainder)

    def select_casualties(
        self, units: Sequence[Union[Legion, Fleet]], losses: int
    ) -> Tuple[List, List]:
        units_list = list(units)
        is_land = units_list and isinstance(units_list[0], Legion)
        queue = self.land_casualty_order if is_land else self.naval_casualty_order

        # Casualty order defaults to lowest-numbered units first when queue is empty,
        # so tests only need to set this when the choice matters
        casualty_order = queue.pop(0) if queue else []

        def sort_key(unit: Union[Legion, Fleet]) -> int:
            try:
                return casualty_order.index(str(unit.number))
            except ValueError:
                return len(casualty_order) + unit.number

        units_list.sort(key=sort_key)

        destroyed = units_list[:losses]
        survivors = units_list[losses:]

        destroyed.sort(key=lambda u: u.number)
        survivors.sort(key=lambda u: u.number)

        return destroyed, survivors

    def select_veteran(self, legions: Sequence[Legion]) -> Optional[Legion]:
        legions_list = list(legions)
        if not legions_list:
            return None

        # Unlike casualties, promotion order defaults to the lowest numbered
        # legion so that tests only need to set this when the choice matters
        preferred = self.veteran_order.pop(0) if self.veteran_order else None

        def sort_key(legion: Legion) -> int:
            if preferred and str(legion.number) == preferred:
                return 0
            return legion.number

        legions_list.sort(key=sort_key)
        return legions_list[0]

    def draw_mortality_chits(self, count: int = 1) -> List[str]:
        return self.mortality_chits.pop(0)[:count] if self.mortality_chits else []

    def shuffle_cards(self, cards: Sequence[str]) -> List[str]:
        # Defaults to the existing order so tests only need to set this when it matters
        return (
            self.card_shuffle_results.pop(0)
            if self.card_shuffle_results
            else list(cards)
        )

    def shuffle(self, items: Sequence) -> List:
        # Defaults to the existing order so tests only need to set this when it matters
        return list(items)

    def reset(self) -> None:
        self.dice_rolls = []
        self.land_casualty_order = []
        self.naval_casualty_order = []
        self.veteran_order = []
        self.mortality_chits = []
        self.card_shuffle_results = []
