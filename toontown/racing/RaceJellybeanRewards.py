"""Jellybean settlement for server-validated finishes.

There is deliberately no live race caller until the finish-validation gate is
resolved. An AcceptedFinish must be created by the server, never from a raw
client progress report.
"""

from dataclasses import dataclass

from toontown.racing import RaceGlobals


PLACEMENT_BEANS = {
    RaceGlobals.Speedway: (85, 65, 50, 35),
    RaceGlobals.Rural: (120, 90, 70, 50),
    RaceGlobals.Urban: (160, 120, 90, 65),
}
GRAND_PRIX_PLACEMENT_BEANS = (450, 325, 225, 150)
GRAND_PRIX_SWEEP_BEANS = 150
GENRE_NAMES = {
    RaceGlobals.Speedway: "a Speedway",
    RaceGlobals.Rural: "a Rural",
    RaceGlobals.Urban: "an Urban",
}
PLACE_NAMES = ("first", "second", "third", "fourth")


@dataclass(frozen=True)
class AcceptedFinish:
    toon_id: int
    place: int
    qualified: bool


@dataclass(frozen=True)
class RewardOutcome:
    state: str
    requested: int = 0
    wallet: int = 0
    bank: int = 0

    @property
    def credited(self):
        return self.wallet + self.bank


class RaceJellybeanSettlement:
    """Lifetime of one heat; all callbacks for it must share this instance."""

    def __init__(self, air, race_id, track_id, race_type, starters):
        self.air = air
        self.race_id = race_id
        self.track_id = track_id
        self.race_type = race_type
        self.starters = frozenset(starters)
        self.consumed = set()

    def settle(self, finish):
        if (finish.toon_id not in self.starters or not 1 <= finish.place <= len(self.starters)
                or len(self.starters) > RaceGlobals.MaxRacers or self.track_id not in RaceGlobals.TrackDict):
            return self.report(finish, RewardOutcome("ineligible"))
        if finish.toon_id in self.consumed:
            return self.report(finish, RewardOutcome("duplicate"))
        # Consume even when the Toon is unavailable or has no capacity. Never retry a write.
        self.consumed.add(finish.toon_id)
        if self.race_type != RaceGlobals.ToonBattle or not finish.qualified or len(self.starters) < 2:
            return self.report(finish, RewardOutcome("ineligible"))

        genre = RaceGlobals.getTrackGenre(self.track_id)
        requested = PLACEMENT_BEANS[genre][finish.place - 1]
        toon = self.air.doId2do.get(finish.toon_id)
        if toon is None:
            return self.report(finish, RewardOutcome("unavailable", requested))

        wallet, bank = toon.getMoney(), toon.getBankMoney()
        wallet_limit, bank_limit = toon.getMaxMoney(), toon.getMaxBankMoney()
        if not (0 <= wallet <= wallet_limit and 0 <= bank <= bank_limit):
            # addMoney assumes valid starting balances; clamping a legacy balance could reduce it.
            return self.report(finish, RewardOutcome("invalid_balance", requested))
        try:
            if wallet < wallet_limit or bank < bank_limit:
                toon.addMoney(requested)
        except Exception:
            self.report(finish, RewardOutcome("uncertain", requested,
                                              toon.getMoney() - wallet, toon.getBankMoney() - bank))
            raise
        outcome = RewardOutcome("settled", requested, toon.getMoney() - wallet, toon.getBankMoney() - bank)
        self.report(finish, outcome)
        toon.d_setSystemMessage(0, self.reward_message(finish, genre, outcome))
        return outcome

    def report(self, finish, outcome):
        self.air.writeServerEvent("race_jellybeans", finish.toon_id,
                                  f"{self.race_id}|{self.track_id}|{self.race_type}|{len(self.starters)}|"
                                  f"{finish.place}|{int(finish.qualified)}|{outcome.state}|{outcome.requested}|"
                                  f"{outcome.credited}|{outcome.wallet}|{outcome.bank}")
        return outcome

    @staticmethod
    def reward_message(finish, genre, outcome):
        if not outcome.credited:
            return "0 jellybeans credited. Your wallet and bank are full."
        beans = "jellybean" if outcome.credited == 1 else "jellybeans"
        if outcome.bank:
            verb = "was" if outcome.bank == 1 else "were"
            return f"You earned {outcome.credited} {beans}. {outcome.bank} {verb} deposited into your bank."
        return (f"You earned {outcome.credited} {beans} for finishing {PLACE_NAMES[finish.place - 1]} "
                f"in {GENRE_NAMES[genre]} race.")
