from otp.ai.AIBaseGlobal import *
from toontown.toonbase import ToontownGlobals
from direct.task.Task import Task
from panda3d.core import *
from .DistributedNPCToonBaseAI import *
from toontown.quest import Quests

class DistributedNPCToonAI(DistributedNPCToonBaseAI):
    FourthGagVelvetRopeBan = config.GetBool('want-ban-fourth-gag-velvet-rope', 0)

    def __init__(self, air, npcId, questCallback = None, hq = 0):
        DistributedNPCToonBaseAI.__init__(self, air, npcId, questCallback)
        self.hq = hq
        self.tutorial = 0
        self.pendingQuests = {}
        self.pendingTracks = {}
        return

    def getTutorial(self):
        return self.tutorial

    def setTutorial(self, val):
        self.tutorial = val

    def getHq(self):
        return self.hq

    def avatarEnter(self):
        avId = self.air.getAvatarIdFromSender()
        self.notify.debug('avatar enter ' + str(avId))
        self.air.questManager.requestInteract(avId, self)
        DistributedNPCToonBaseAI.avatarEnter(self)

    def chooseQuest(self, questId):
        avId = self.air.getAvatarIdFromSender()
        quests = self.pendingQuests.get(avId)
        if not quests or avId not in self.busy:
            self.notify.warning('chooseQuest: not expecting a choice from %s' % avId)
            return
        if questId == 0:
            del self.pendingQuests[avId]
            self.air.questManager.avatarCancelled(avId)
            self.cancelChoseQuest(avId)
            return
        if questId == 401:
            av = self.air.doId2do.get(avId)
            if av is None:
                return
            if av.getGameAccess() != ToontownGlobals.AccessFull:
                self.air.writeServerEvent('suspicious', avId, 'NPCToonAI.chooseQuest: non-paid player choosing task beyond velvet rope')
                self.sendTimeoutMovie(avId)
                if self.FourthGagVelvetRopeBan:
                    av.ban('fourth gag track velvet rope hacking')
                return
        for quest in quests:
            if questId == quest[0]:
                del self.pendingQuests[avId]
                self.air.questManager.avatarChoseQuest(avId, self, *quest)
                return
        self.air.writeServerEvent('suspicious', avId, 'chooseQuest: quest not offered: %s' % questId)

    def chooseTrack(self, trackId):
        avId = self.air.getAvatarIdFromSender()
        choice = self.pendingTracks.get(avId)
        if choice is None or avId not in self.busy:
            self.notify.warning('chooseTrack: not expecting a choice from %s' % avId)
            return
        questId, tracks = choice
        if trackId == -1:
            del self.pendingTracks[avId]
            self.air.questManager.avatarCancelled(avId)
            self.cancelChoseTrack(avId)
        elif trackId in tracks:
            del self.pendingTracks[avId]
            self.air.questManager.avatarChoseTrack(avId, self, questId, trackId)
        else:
            self.air.writeServerEvent('suspicious', avId, 'chooseTrack: track not offered: %s' % trackId)

    def sendTimeoutMovie(self, avId, task=None):
        if avId not in self.busy:
            return Task.done
        self.sendUpdateToAvatarId(avId, 'setMovie', [NPCToons.QUEST_MOVIE_TIMEOUT,
         self.npcId, avId, [], ClockDelta.globalClockDelta.getRealNetworkTime()])
        self.sendClearMovie(avId)
        return Task.done

    def sendClearMovie(self, avId, task=None):
        self.cancelMovieTimeout(avId)
        self.ignore(self.air.getAvatarExitEvent(avId))
        self.pendingQuests.pop(avId, None)
        self.pendingTracks.pop(avId, None)
        if avId not in self.busy:
            return Task.done
        self.busy.remove(avId)
        self.sendUpdateToAvatarId(avId, 'setMovie', [NPCToons.QUEST_MOVIE_CLEAR,
         self.npcId, avId, [], ClockDelta.globalClockDelta.getRealNetworkTime()])
        return Task.done

    def startMovie(self, avId):
        if avId not in self.busy:
            self.busy.append(avId)
            self.acceptOnce(self.air.getAvatarExitEvent(avId), self.sendClearMovie,
                            extraArgs=[avId])

    def rejectAvatar(self, avId):
        self.startMovie(avId)
        self.sendUpdateToAvatarId(avId, 'setMovie', [NPCToons.QUEST_MOVIE_REJECT,
         self.npcId,
         avId,
         [],
         ClockDelta.globalClockDelta.getRealNetworkTime()])
        if not self.tutorial:
            self.scheduleMovieTimeout(avId, 5.5, self.sendClearMovie)

    def rejectAvatarTierNotDone(self, avId):
        self.startMovie(avId)
        self.sendUpdateToAvatarId(avId, 'setMovie', [NPCToons.QUEST_MOVIE_TIER_NOT_DONE,
         self.npcId,
         avId,
         [],
         ClockDelta.globalClockDelta.getRealNetworkTime()])
        if not self.tutorial:
            self.scheduleMovieTimeout(avId, 5.5, self.sendClearMovie)

    def completeQuest(self, avId, questId, rewardId):
        self.startMovie(avId)
        self.sendUpdateToAvatarId(avId, 'setMovie', [NPCToons.QUEST_MOVIE_COMPLETE,
         self.npcId,
         avId,
         [questId, rewardId, 0],
         ClockDelta.globalClockDelta.getRealNetworkTime()])
        if not self.tutorial:
            self.scheduleMovieTimeout(avId, 60.0, self.sendTimeoutMovie)

    def incompleteQuest(self, avId, questId, completeStatus, toNpcId):
        self.startMovie(avId)
        self.sendUpdateToAvatarId(avId, 'setMovie', [NPCToons.QUEST_MOVIE_INCOMPLETE,
         self.npcId,
         avId,
         [questId, completeStatus, toNpcId],
         ClockDelta.globalClockDelta.getRealNetworkTime()])
        if not self.tutorial:
            self.scheduleMovieTimeout(avId, 60.0, self.sendTimeoutMovie)

    def assignQuest(self, avId, questId, rewardId, toNpcId):
        self.startMovie(avId)
        if self.questCallback:
            self.questCallback()
        self.sendUpdateToAvatarId(avId, 'setMovie', [NPCToons.QUEST_MOVIE_ASSIGN,
         self.npcId,
         avId,
         [questId, rewardId, toNpcId],
         ClockDelta.globalClockDelta.getRealNetworkTime()])
        if not self.tutorial:
            self.scheduleMovieTimeout(avId, 60.0, self.sendTimeoutMovie)

    def presentQuestChoice(self, avId, quests):
        self.startMovie(avId)
        self.pendingQuests[avId] = quests
        flatQuests = []
        for quest in quests:
            flatQuests.extend(quest)

        self.sendUpdateToAvatarId(avId, 'setMovie', [NPCToons.QUEST_MOVIE_QUEST_CHOICE,
         self.npcId,
         avId,
         flatQuests,
         ClockDelta.globalClockDelta.getRealNetworkTime()])
        if not self.tutorial:
            self.scheduleMovieTimeout(avId, 60.0, self.sendTimeoutMovie)

    def presentTrackChoice(self, avId, questId, tracks):
        self.startMovie(avId)
        self.pendingTracks[avId] = (questId, tracks)
        self.sendUpdateToAvatarId(avId, 'setMovie', [NPCToons.QUEST_MOVIE_TRACK_CHOICE,
         self.npcId,
         avId,
         tracks,
         ClockDelta.globalClockDelta.getRealNetworkTime()])
        if not self.tutorial:
            self.scheduleMovieTimeout(avId, 60.0, self.sendTimeoutMovie)

    def cancelChoseQuest(self, avId):
        self.startMovie(avId)
        self.sendUpdateToAvatarId(avId, 'setMovie', [NPCToons.QUEST_MOVIE_QUEST_CHOICE_CANCEL,
         self.npcId,
         avId,
         [],
         ClockDelta.globalClockDelta.getRealNetworkTime()])
        if not self.tutorial:
            self.scheduleMovieTimeout(avId, 60.0, self.sendTimeoutMovie)

    def cancelChoseTrack(self, avId):
        self.startMovie(avId)
        self.sendUpdateToAvatarId(avId, 'setMovie', [NPCToons.QUEST_MOVIE_TRACK_CHOICE_CANCEL,
         self.npcId,
         avId,
         [],
         ClockDelta.globalClockDelta.getRealNetworkTime()])
        if not self.tutorial:
            self.scheduleMovieTimeout(avId, 60.0, self.sendTimeoutMovie)

    def setMovieDone(self):
        avId = self.air.getAvatarIdFromSender()
        self.notify.debug('setMovieDone busy: %s avId: %s' % (self.busy, avId))
        if avId in self.busy:
            self.sendClearMovie(avId)
        elif self.busy:
            self.air.writeServerEvent('suspicious', avId, 'DistributedNPCToonAI.setMovieDone busy with %s' % self.busy)
            self.notify.warning('somebody called setMovieDone that I was not busy with! avId: %s' % avId)
        return
