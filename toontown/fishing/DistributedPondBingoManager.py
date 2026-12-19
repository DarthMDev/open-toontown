from direct.distributed import DistributedObject
from direct.distributed.ClockDelta import *
from direct.directnotify import DirectNotifyGlobal
from direct.fsm import FSM
from direct.gui.DirectGui import *
from panda3d.core import *
from direct.task import Task
from toontown.fishing import BingoGlobals
from toontown.fishing import BingoCardGui
from toontown.fishing import FishGlobals
from toontown.fishing import NormalBingo
from toontown.fishing import FourCornerBingo
from toontown.fishing import DiagonalBingo
from toontown.fishing import ThreewayBingo
from toontown.fishing import BlockoutBingo
from direct.showbase import RandomNumGen
from toontown.toonbase import ToontownTimer
from toontown.toonbase import ToontownGlobals
from toontown.toonbase import TTLocalizer
import traceback
import time

class DistributedPondBingoManager(DistributedObject.DistributedObject, FSM.FSM):
    notify = DirectNotifyGlobal.directNotify.newCategory('DistributedPondBingoManager')
    cardTypeDict = {BingoGlobals.NORMAL_CARD: NormalBingo.NormalBingo,
     BingoGlobals.FOURCORNER_CARD: FourCornerBingo.FourCornerBingo,
     BingoGlobals.DIAGONAL_CARD: DiagonalBingo.DiagonalBingo,
     BingoGlobals.THREEWAY_CARD: ThreewayBingo.ThreewayBingo,
     BingoGlobals.BLOCKOUT_CARD: BlockoutBingo.BlockoutBingo}

    def __init__(self, cr):
        DistributedObject.DistributedObject.__init__(self, cr)
        FSM.FSM.__init__(self, 'DistributedPondBingoManager')
        self.cardId = 0
        self.jackpot = 0
        self.pond = None
        self.pondRequest = None
        self.pendingState = None
        self.card = None
        self.cardRoot = None
        self.phaseStamp = None
        self.initGameState = None
        self.lastCatch = None
        self.markPending = False
        self.typeId = BingoGlobals.NORMAL_CARD
        return

    def generate(self):
        DistributedObject.DistributedObject.generate(self)
        self.accept('gotTimeSync', self.refreshTimer)
        self.notify.debug('generate: DistributedPondBingoManager')

    def __makeCardGui(self):
        if self.card is not None:
            return
        self.cardRoot = aspect2d.attachNewNode(self.uniqueName('bingoCard'), 1)
        try:
            self.card = BingoCardGui.BingoCardGui(parent=self.cardRoot)
        except Exception:
            self.cardRoot.removeNode()
            self.cardRoot = None
            raise

    def disable(self):
        self.ignore('gotTimeSync')
        if self.pondRequest is not None:
            self.cr.relatedObjectMgr.abortRequest(self.pondRequest)
            self.pondRequest = None
        self.pendingState = None
        self.leaveSpot()
        if self.pond is not None and self.pond.getPondBingoManager() is self:
            self.pond.removePondBingoManager()
        self.pond = None
        try:
            if self.card is not None:
                self.card.destroy()
        except Exception:
            self.notify.warning('Bingo card disposal failed:\n%s' % traceback.format_exc())
        finally:
            self.card = None
            if self.cardRoot is not None:
                self.cardRoot.removeNode()
                self.cardRoot = None
            DistributedObject.DistributedObject.disable(self)

    def d_cardUpdate(self, cellId, genus, species):
        self.sendUpdate('cardUpdate', [self.cardId,
         cellId,
         genus,
         species])

    def d_bingoCall(self):
        self.sendUpdate('handleBingoCall', [self.cardId])

    def setCardState(self, cardId, typeId, tileSeed, gameState):
        self.cardId = cardId
        self.typeId = typeId
        self.tileSeed = tileSeed
        self.jackpot = BingoGlobals.getJackpot(typeId)
        self.initGameState = gameState
        # A Playing update already supplied the start stamp. If the payload
        # arrives afterward, finish that same round without restarting its clock.
        if self.state == 'Playing' and self.card and self.card.getGame() is None:
            try:
                self.__startCard()
            except Exception:
                self.notify.warning('Bingo card initialization failed:\n%s' % traceback.format_exc())
                self.leaveSpot()

    def checkForUpdate(self, cellId):
        if self.state == 'Playing' and self.lastCatch is not None and not self.markPending:
            genus, species = self.lastCatch
            self.markPending = True
            self.d_cardUpdate(cellId, genus, species)

    def updateGameState(self, gameState, result):
        if self.state != 'Playing' or not self.card or self.card.getGame() is None:
            return
        self.card.applyGameState(gameState)
        if self.card.checkForBingo():
            self.enableBingo()
        if result != BingoGlobals.MARK_SYNC and self.markPending:
            self.markPending = False
            if result == BingoGlobals.MARK_ACCEPTED:
                self.lastCatch = None
                self.card.stopCellBlinking()
                spot = self.pond.getLocalToonSpot()
                if spot is not None:
                    spot.cleanupFishPanel()
                    spot.hideBootPanel()

    def __generateCard(self):
        self.notify.debug('__generateCard: %s' % self.typeId)
        if self.card.getGame():
            self.card.removeGame()
        game = self.__cardChoice()
        game.setGameState(self.initGameState)
        self.card.addGame(game)
        self.card.generateCard(self.tileSeed, self.pond.getArea())
        color = BingoGlobals.getColor(self.typeId)
        self.card.setProp('image_color', VBase4(color[0], color[1], color[2], color[3]))
        color = BingoGlobals.getButtonColor(self.typeId)
        self.card.bingo.setProp('image_color', VBase4(color[0], color[1], color[2], color[3]))
        self.card.loadCard()

    def showCard(self):
        spot = self.pond.getLocalToonSpot() if self.pond else None
        if (self.card and spot and spot.localToonFishing
                and self.getCurrentOrNextState() in ('WaitCountdown', 'Playing', 'Reward', 'GameOver', 'Intermission')):
            # The cast HUD can be detached temporarily while the Toon remains
            # seated. Only the cast layout needs that HUD to be ready.
            if spot.isBingoGuiReady():
                try:
                    spot.setCastGui(animate=False)
                except Exception:
                    self.notify.warning('Bingo cast layout failed at pond %s:\n%s' %
                                        (self.pond.doId, traceback.format_exc()))
            try:
                self.card.show()
            except Exception:
                if self.isInTransition():
                    raise
                self.notify.warning('Bingo display failed at pond %s:\n%s' % (self.pond.doId, traceback.format_exc()))
                self.leaveSpot()

    def leaveSpot(self):
        if self.cardRoot is not None:
            self.cardRoot.hide()
        try:
            if not self.isInTransition():
                self.cleanup()
        except Exception:
            self.notify.warning('Bingo cleanup failed:\n%s' % traceback.format_exc())
        try:
            if self.pond and self.pond.getPondBingoManager() is self:
                self.pond.resetSpotGui()
        except Exception:
            self.notify.warning('Fishing layout reset failed:\n%s' % traceback.format_exc())

    def __cardChoice(self):
        return self.cardTypeDict.get(self.typeId)()

    def checkForBingo(self):
        if self.state == 'Playing' and self.card.checkForBingo():
            self.d_bingoCall()

    def enableBingo(self):
        self.card.setBingo(DGG.NORMAL, self.checkForBingo)

    def setPondDoId(self, pondId):
        self.pondRequest = self.cr.relatedObjectMgr.requestObjects([pondId], eachCallback=self.__gotPond)

    def __gotPond(self, pond):
        self.pondRequest = None
        self.pond = pond
        pond.setPondBingoManager(self)
        if self.pendingState is not None:
            state, stamp = self.pendingState
            self.pendingState = None
            self.setState(state, stamp)

    def setState(self, state, timeStamp):
        self.notify.debug('State change: %s -> %s' % (self.state, state))
        if self.pond is None:
            self.pendingState = (state, timeStamp)
            return
        if state == 'Off':
            self.leaveSpot()
            return
        try:
            self.__makeCardGui()
            self.cardRoot.show()
            self.request(state, timeStamp)
        except Exception:
            self.notify.warning('Bingo transition to %s failed at pond %s:\n%s' %
                                (state, self.pond.doId, traceback.format_exc()))
            self.leaveSpot()

    def setLastCatch(self, catch):
        if self.state == 'Playing':
            self.lastCatch = catch
            self.markPending = False
            self.card.fishCaught(catch)

    def castingStarted(self):
        self.lastCatch = None
        self.markPending = False
        if self.card:
            self.card.castingStarted()

    def setJackpot(self, jackpot):
        self.jackpot = jackpot

    def enterOff(self):
        self.notify.debug('enterOff: Enter Off State')
        self.phaseStamp = None
        self.initGameState = None
        self.lastCatch = None
        self.markPending = False
        if self.card:
            self.card.stopNextGameTimer()
            self.card.resetGameTimer()
            self.card.hideNextGameTimer()
            self.card.hide()
            self.card.removeGame()
        return

    def filterOff(self, request, args):
        if request == 'Intro':
            return 'Intro'
        elif request == 'WaitCountdown':
            return (request, args)
        elif request == 'Playing':
            return (request, args)
        elif request == 'Intermission':
            return (request, args)
        elif request == 'GameOver':
            return (request, args)
        elif request == 'Reward':
            return ('GameOver', args)
        else:
            self.notify.debug('filterOff: Invalid State Transition from, Off to %s' % request)

    def exitOff(self):
        self.notify.debug('exitOff: Exit Off State')

    def enterIntro(self, args = None):
        self.notify.debug('enterIntro: Enter Intro State')
        self.pond.setSpotGui()

    def filterIntro(self, request, args):
        if request in ('WaitCountdown', 'Playing', 'GameOver'):
            return (request, args)
        else:
            self.notify.debug('filterIntro: Invalid State Transition from Intro to %s' % request)

    def exitIntro(self):
        self.notify.debug('exitIntro: Exit Intro State')

    def enterWaitCountdown(self, timeStamp):
        self.notify.debug('enterWaitCountdown: Enter WaitCountdown State')
        self.phaseStamp = timeStamp[0]
        self.refreshTimer()
        self.showCard()

    def filterWaitCountdown(self, request, args):
        if request in ('Playing', 'GameOver'):
            return (request, args)
        else:
            self.notify.debug('filterOff: Invalid State Transition from WaitCountdown to %s' % request)

    def exitWaitCountdown(self):
        self.notify.debug('exitWaitCountdown: Exit WaitCountdown State')
        self.card.stopNextGameTimer()
        self.card.hideNextGameTimer()

    def enterPlaying(self, timeStamp):
        self.notify.debug('enterPlaying: Enter Playing State')
        self.lastCatch = None
        self.markPending = False
        self.phaseStamp = timeStamp[0]
        if self.initGameState is not None:
            self.__startCard()

    def __startCard(self):
        self.__generateCard()
        self.initGameState = None
        self.card.setJackpotText(str(self.jackpot))
        self.card.enableCard(self.checkForUpdate)
        if self.card.checkForBingo():
            self.enableBingo()
        self.refreshTimer()
        self.showCard()

    def refreshTimer(self):
        state = self.getCurrentOrNextState()
        if state not in ('WaitCountdown', 'Playing') or self.phaseStamp is None:
            return
        if state == 'Playing' and self.card.getGame() is None:
            return
        if globalClockDelta.getUncertainty() is None:
            return
        now = globalClockDelta.globalClock.getRealTime()
        started = globalClockDelta.networkToLocalTime(self.phaseStamp, now, bits=16)
        elapsed = max(0.0, now - started)
        if state == 'WaitCountdown':
            self.card.startNextGameCountdown(max(0.0, BingoGlobals.TIMEOUT_SESSION - elapsed))
            self.card.showNextGameTimer(TTLocalizer.FishBingoNextGame)
        else:
            remaining = max(0.0, BingoGlobals.getGameTime(self.typeId) - elapsed)
            self.card.startGameCountdown(remaining)

    def filterPlaying(self, request, args):
        if request == 'Reward':
            return (request, args)
        elif request == 'GameOver':
            return (request, args)
        else:
            self.notify.debug('filterOff: Invalid State Transition from Playing to %s' % request)

    def exitPlaying(self):
        self.notify.debug('exitPlaying: Exit Playing State')
        self.card.resetGameTimer()

    def enterReward(self, timeStamp):
        self.notify.debug('enterReward: Enter Reward State')
        if self.card:
            self.card.setBingo()
            self.card.removeGame()
            self.card.setGameOver(TTLocalizer.FishBingoVictory)
        spot = self.pond.getLocalToonSpot()
        if spot:
            spot.setJarAmount(self.jackpot)
        self.jackpot = 0
        self.lastCatch = None
        self.showCard()

    def filterReward(self, request, args):
        if request == 'WaitCountdown':
            return (request, args)
        elif request == 'Intermission':
            return (request, args)
        elif request == 'CloseEvent':
            return 'CloseEvent'
        elif request == 'Off':
            return 'Off'
        else:
            self.notify.debug('filterOff: Invalid State Transition from Reward to %s' % request)

    def exitReward(self):
        self.notify.debug('exitReward: Exit Reward State')
        self.card.setGameOver('')

    def enterGameOver(self, timeStamp):
        self.notify.debug('enterGameOver: Enter GameOver State')
        self.card.setBingo()
        self.card.removeGame()
        self.card.setGameOver(TTLocalizer.FishBingoGameOver)
        self.lastCatch = None
        self.showCard()

    def filterGameOver(self, request, args):
        if request == 'WaitCountdown':
            return (request, args)
        elif request == 'Intermission':
            return (request, args)
        elif request == 'CloseEvent':
            return 'CloseEvent'
        elif request == 'Off':
            return 'Off'
        else:
            self.notify.debug('filterOff: Invalid State Transition from GameOver to %s' % request)

    def exitGameOver(self):
        self.notify.debug('exitGameOver: Exit GameOver State')
        self.card.setGameOver('')
        self.card.resetGameTypeText()

    def enterIntermission(self, timeStamp):
        self.notify.debug('enterIntermission: Enter Intermission State')
        self.card.showNextGameTimer(TTLocalizer.FishBingoIntermission)
        self.showCard()
        self.notify.debug('enterIntermission: timestamp %s' % timeStamp[0])
        elapsedTime = globalClockDelta.localElapsedTime(timeStamp[0])
        self.notify.debug('enterIntermission: elapsedTime %s' % elapsedTime)
        waitTime = BingoGlobals.HOUR_BREAK_SESSION - elapsedTime
        self.notify.debug('enterIntermission: waitTime %s' % waitTime)
        self.card.startNextGameCountdown(waitTime)

    def filterIntermission(self, request, args):
        if request == 'WaitCountdown':
            return (request, args)
        elif request == 'Off':
            return 'Off'
        else:
            self.notify.warning('filterOff: Invalid State Transition from GameOver to %s' % request)

    def exitIntermission(self):
        self.notify.debug('enterIntermission: Exit Intermission State')

    def enterCloseEvent(self, timestamp):
        self.notify.debug('enterCloseEvent: Enter CloseEvent State')
        self.card.hide()
        self.pond.resetSpotGui()

    def filterCloseEvent(self, request, args):
        if request == 'Off':
            return 'Off'
        else:
            self.notify.warning('filterOff: Invalid State Transition from GameOver to %s' % request)

    def exitCloseEvent(self):
        self.notify.debug('exitCloseEvent: Exit CloseEvent State')
