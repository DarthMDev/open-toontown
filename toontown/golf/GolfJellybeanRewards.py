"""Settle server-verified golf results. No live caller until validation exists."""

from dataclasses import dataclass

from toontown.golf import GolfGlobals


# Completion, under par, unique multiplayer first place.
COURSE_BEANS = {
    3: (40, 25, 35),
    6: (90, 50, 60),
    9: (150, 85, 90),
}
ACE_BEANS = 25
EAGLE_BEANS = 10


@dataclass(frozen=True)
class VerifiedHole:
    """Server-created result of accepted swings, never an incoming client report."""

    toon_id: int
    hole_index: int
    strokes: int
    stroke_cap: bool = False


@dataclass(frozen=True)
class RewardOutcome:
    state: str
    requested: int = 0
    wallet: int = 0
    bank: int = 0

    @property
    def credited(self):
        return self.wallet + self.bank


class GolfJellybeanSettlement:
    """One instance per course, shared by all hole and final standings callbacks."""

    def __init__(self, air, course_instance_id, hole_ids, participants):
        self.air = air
        self.course_instance_id = course_instance_id
        self.holes = tuple((GolfGlobals.HoleInfo[hole_id]["par"], GolfGlobals.HoleInfo[hole_id]["maxSwing"])
                           for hole_id in hole_ids)
        if len(self.holes) not in COURSE_BEANS:
            raise ValueError("Unsupported golf course length")
        self.course_par = sum(par for par, _ in self.holes)
        self.results = {toon_id: [] for toon_id in participants}
        self.final_scores = None
        self.consumed_courses = set()

    def settle_hole(self, result):
        toon_id, index = result.toon_id, result.hole_index
        holes = self.results.get(toon_id)
        if holes is None or type(index) is not int or not 0 <= index < len(self.holes):
            return self.report(toon_id, index, RewardOutcome("ineligible"))
        if index < len(holes):
            return self.report(toon_id, index, RewardOutcome("duplicate"))
        par, limit = self.holes[index]
        if (self.final_scores is not None or index != len(holes) or type(result.strokes) is not int
                or not 1 <= result.strokes <= limit or result.stroke_cap and result.strokes != limit):
            return self.report(toon_id, index, RewardOutcome("ineligible"))

        # Record and consume this course/Toon/hole before any balance or notification work.
        holes.append(result)
        if result.stroke_cap:
            return self.report(toon_id, index, RewardOutcome("no_bonus"))
        if result.strokes == 1:
            return self.credit(toon_id, index, ACE_BEANS, "Hole in one!")
        if result.strokes <= par - 2:
            return self.credit(toon_id, index, EAGLE_BEANS, "Eagle!")
        return self.report(toon_id, index, RewardOutcome("no_bonus"))

    def finalize(self, eligible_finishers):
        """Freeze the final server roster once, excluding departures and abandons.

        Call after the last hole and standings are decided. Incomplete rounds are
        excluded even if supplied by the caller.
        """
        if self.final_scores is None:
            self.final_scores = {
                toon_id: sum(result.strokes for result in holes)
                for toon_id in set(eligible_finishers)
                if (holes := self.results.get(toon_id)) and len(holes) == len(self.holes)
            }

    def settle_course(self, toon_id):
        if self.final_scores is None or toon_id not in self.final_scores:
            return self.report(toon_id, None, RewardOutcome("ineligible"))
        if toon_id in self.consumed_courses:
            return self.report(toon_id, None, RewardOutcome("duplicate"))
        self.consumed_courses.add(toon_id)

        score = self.final_scores[toon_id]
        length = len(self.holes)
        base, under_par, first = COURSE_BEANS[length]
        requested = base
        if score < self.course_par:
            requested += under_par
        if len(self.final_scores) > 1 and all(
                score < other for golfer, other in self.final_scores.items() if golfer != toon_id):
            requested += first
        return self.credit(toon_id, None, requested, f"Golf complete ({length} holes)!")

    def credit(self, toon_id, hole_index, requested, title):
        toon = self.air.doId2do.get(toon_id)
        if toon is None:
            return self.report(toon_id, hole_index, RewardOutcome("unavailable", requested))

        wallet, bank = toon.getMoney(), toon.getBankMoney()
        wallet_limit, bank_limit = toon.getMaxMoney(), toon.getMaxBankMoney()
        if not (0 <= wallet <= wallet_limit and 0 <= bank <= bank_limit):
            # addMoney assumes valid starting balances; avoid clamping legacy data.
            return self.report(toon_id, hole_index, RewardOutcome("invalid_balance", requested))
        try:
            if wallet < wallet_limit or bank < bank_limit:
                toon.addMoney(requested)
        except Exception:
            self.report(toon_id, hole_index, RewardOutcome(
                "uncertain", requested, toon.getMoney() - wallet, toon.getBankMoney() - bank))
            raise
        outcome = RewardOutcome("settled", requested, toon.getMoney() - wallet, toon.getBankMoney() - bank)
        self.report(toon_id, hole_index, outcome)
        toon.d_setSystemMessage(0, self.reward_message(title, outcome))
        return outcome

    def report(self, toon_id, index, outcome):
        reward = "course" if index is None else f"hole:{index}"
        self.air.writeServerEvent("golf_jellybeans", toon_id,
                                  f"{self.course_instance_id}|{len(self.holes)}|{reward}|{outcome.state}|"
                                  f"{outcome.requested}|{outcome.credited}|{outcome.wallet}|{outcome.bank}")
        return outcome

    @staticmethod
    def reward_message(title, outcome):
        # Titles and punctuation are ASCII; the only dynamic values are bounded integers.
        if not outcome.credited:
            return f"{title} 0 jellybeans credited. Your wallet and bank are full."
        unit = "jellybean" if outcome.credited == 1 else "jellybeans"
        partial = f" (of {outcome.requested})" if outcome.credited < outcome.requested else ""
        message = f"{title} You earned {outcome.credited} {unit}{partial}."
        if outcome.bank:
            message += f" Bank deposit: {outcome.bank}."
        return message
