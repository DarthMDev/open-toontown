import random
import traceback
from direct.directnotify import DirectNotifyGlobal
from direct.distributed.ClockDelta import globalClockDelta
from direct.distributed.DistributedObjectAI import DistributedObjectAI
from toontown.fishing import BingoGlobals
from toontown.fishing import NormalBingo, FourCornerBingo, DiagonalBingo, ThreewayBingo, BlockoutBingo

CARD_CLASSES = {BingoGlobals.NORMAL_CARD: NormalBingo.NormalBingo,
                BingoGlobals.FOURCORNER_CARD: FourCornerBingo.FourCornerBingo,
                BingoGlobals.DIAGONAL_CARD: DiagonalBingo.DiagonalBingo,
                BingoGlobals.THREEWAY_CARD: ThreewayBingo.ThreewayBingo,
                BingoGlobals.BLOCKOUT_CARD: BlockoutBingo.BlockoutBingo}
# how often each kind of card comes up
CARD_WEIGHTS = ((BingoGlobals.NORMAL_CARD, 55), (BingoGlobals.FOURCORNER_CARD, 15), (BingoGlobals.DIAGONAL_CARD, 15),
                (BingoGlobals.THREEWAY_CARD, 10), (BingoGlobals.BLOCKOUT_CARD, 5))


class DistributedPondBingoManagerAI(DistributedObjectAI):
    """Fish bingo for one pond. Everyone fishing at the pond shares one card: each catch that fits a cell marks it for all of them,
    and when the card is full of lines the jackpot goes to everyone fishing. An active round can finish at an empty pond.

    The pond owns the card and deadlines."""
    notify = DirectNotifyGlobal.directNotify.newCategory('DistributedPondBingoManagerAI')

    def __init__(self, air, pond):
        DistributedObjectAI.__init__(self, air)
        self.pond = pond
        self.members = {}              # avId -> the state that toon's client is in
        self.catches = {}              # Unused catch from each angler's latest cast in this round
        self.phase = 'Idle'            # Idle, WaitCountdown, Playing, Over
        self.cardId = 0
        self.typeId = BingoGlobals.NORMAL_CARD
        self.tileSeed = 0
        self.game = None
        self.gameState = 0
        self.phaseStamp = 0
        self.phaseDeadline = 0.0

    def __taskName(self):
        return 'bingoPhase-%d' % self.doId

    def getPondDoId(self):
        return self.pond.doId

    def __clearRound(self):
        self.catches.clear()
        self.typeId = BingoGlobals.NORMAL_CARD
        self.tileSeed = 0
        self.game = None
        self.gameState = 0
        self.phaseStamp = 0
        self.phaseDeadline = 0.0

    def closeForTheNight(self):
        """Bingo night is over: take everyone's game down gently, then go away."""
        taskMgr.remove(self.__taskName())
        self.phase = 'Closed'
        for avId in list(self.members):
            self.avatarExit(avId)
        self.__clearRound()
        taskMgr.doMethodLater(8.0, lambda task: (self.requestDelete() if not self.isDeleted() else None, task.done)[1], self.__taskName() + '-close')

    def delete(self):
        taskMgr.remove(self.__taskName())
        taskMgr.remove(self.__taskName() + '-close')
        DistributedObjectAI.delete(self)

    # ---- who is playing ------------------------------------------------------------------------------------------------
    def avatarEnter(self, avId):
        if avId in self.members or self.phase == 'Closed':
            return
        if globalClockDelta.globalClock.getRealTime() >= self.phaseDeadline:
            if self.phase == 'WaitCountdown':
                self.__startGame()
            elif self.phase == 'Playing':
                self.__timeUp()
        self.members[avId] = 'Off'
        self.__walk(avId, 'Intro')
        if self.phase == 'Playing':
            self.sendUpdateToAvatarId(avId, 'setCardState', [self.cardId, self.typeId, self.tileSeed, self.gameState])
            self.__walk(avId, 'Playing', self.phaseStamp)
        elif self.phase == 'WaitCountdown':
            self.__walk(avId, 'WaitCountdown', self.phaseStamp)
        elif self.phase == 'Idle':
            self.__startWaiting()
        else:
            self.__walk(avId, 'GameOver')

    def avatarExit(self, avId):
        if avId not in self.members:
            return
        self.__walk(avId, 'Off')
        del self.members[avId]
        self.catches.pop(avId, None)
        if not self.members and self.phase not in ('Playing', 'Closed'):
            taskMgr.remove(self.__taskName())
            self.phase = 'Idle'
            self.__clearRound()

    def __walk(self, avId, state, stamp=None):
        if self.members.get(avId) == state:
            return
        if stamp is None:
            stamp = globalClockDelta.getRealNetworkTime(bits=16)
        self.members[avId] = state
        self.sendUpdateToAvatarId(avId, 'setState', [state, stamp])

    def __everyone(self, state, stamp=None):
        if stamp is None:
            stamp = globalClockDelta.getRealNetworkTime(bits=16)
        for avId in list(self.members):
            self.__walk(avId, state, stamp)

    # ---- the game cycle -------------------------------------------------------------------------------------------------
    def __later(self, seconds, method):
        taskMgr.remove(self.__taskName())
        taskMgr.doMethodLater(seconds, method, self.__taskName())

    def __startWaiting(self):
        self.__startPhase('WaitCountdown', BingoGlobals.TIMEOUT_SESSION, self.__startGame)

    def __startPhase(self, phase, duration, nextPhase):
        now = globalClockDelta.globalClock.getRealTime()
        self.phase = phase
        self.phaseStamp = globalClockDelta.localToNetworkTime(now, bits=16)
        self.phaseDeadline = now + duration
        self.__everyone(phase, self.phaseStamp)
        self.__later(max(0.0, self.phaseDeadline - globalClockDelta.globalClock.getRealTime()), nextPhase)

    def __startGame(self, task=None):
        if not self.members:
            self.phase = 'Idle'
            return
        types, weights = zip(*CARD_WEIGHTS)
        self.catches.clear()
        self.cardId = (self.cardId + 1) % 65535
        self.typeId = random.choices(types, weights)[0]
        self.tileSeed = random.randint(1, 60000)
        self.game = CARD_CLASSES[self.typeId]()
        try:
            self.game.generateCard(self.tileSeed, self.pond.getArea())
        except Exception:
            self.notify.warning('could not build the bingo card for pond %s: %s' % (self.pond.doId, traceback.format_exc()))
            self.game = None
            self.__timeUp()
            return
        self.gameState = self.game.getGameState()
        for avId in list(self.members):
            self.sendUpdateToAvatarId(avId, 'setCardState', [self.cardId, self.typeId, self.tileSeed, self.gameState])
        self.__startPhase('Playing', BingoGlobals.getGameTime(self.typeId), self.__timeUp)

    def __timeUp(self, task=None):
        if not self.members:
            self.phase = 'Idle'
            self.__clearRound()
            return
        self.catches.clear()
        self.phase = 'Over'
        self.__everyone('GameOver')
        self.__later(BingoGlobals.REWARD_TIMEOUT, self.__nextRound)

    def __nextRound(self, task=None):
        if not self.members:
            self.phase = 'Idle'
            return
        self.__startWaiting()

    # ---- messages from the clients ----------------------------------------------------------------------------------------
    def __canPlay(self, avId, cardId):
        return (self.phase == 'Playing' and self.game is not None and cardId == self.cardId
                and avId in self.members and globalClockDelta.globalClock.getRealTime() < self.phaseDeadline)

    def setCatch(self, avId, catch):
        if catch is None:
            self.catches.pop(avId, None)
        elif self.__canPlay(avId, self.cardId):
            self.catches[avId] = catch

    def cardUpdate(self, cardId, cellId, genus, species):
        avId = self.air.getAvatarIdFromSender()
        if not self.__canPlay(avId, cardId):
            return
        catch = self.catches.get(avId)
        if (catch != (genus, species) or not 0 <= cellId < len(self.game.cellList)
                or self.game.cellCheck(cellId)
                or not BingoGlobals.catchMatches(catch, self.game.cellList[cellId][0])):
            self.sendUpdateToAvatarId(avId, 'updateGameState', [self.gameState, BingoGlobals.MARK_REJECTED])
            return
        del self.catches[avId]
        self.gameState |= 1 << cellId
        self.game.setGameState(self.gameState)
        for member in self.members:
            result = BingoGlobals.MARK_ACCEPTED if member == avId else BingoGlobals.MARK_SYNC
            self.sendUpdateToAvatarId(member, 'updateGameState', [self.gameState, result])

    def handleBingoCall(self, cardId):
        avId = self.air.getAvatarIdFromSender()
        if not self.__canPlay(avId, cardId):
            return
        try:
            won = bool(self.game.checkForBingo())
        except Exception:
            self.notify.warning('bingo check failed: %s' % traceback.format_exc())
            return
        if not won:
            return
        self.phase = 'Over'
        self.catches.clear()
        jackpot = BingoGlobals.getJackpot(self.typeId)
        for member in list(self.members):
            av = self.air.doId2do.get(member)
            if av is not None:
                av.addMoney(jackpot)
        self.__everyone('Reward')
        self.__later(BingoGlobals.REWARD_TIMEOUT, self.__nextRound)
