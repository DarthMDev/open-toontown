"""Jolly Ranger's local presentation rig and approved Santa look."""

from panda3d.otp import NametagGroup
from toontown.toon import NPCToons, Toon, ToonDNA
from toontown.toonbase import TTLocalizer


FLIPPY = 2001  # The existing Toon Hall character.
SANTA_OUTFIT = (ToonDNA.SANTA_SHIRT, ToonDNA.SANTA_SLEEVES, ToonDNA.SANTA_BOY_SHORTS,
                ToonDNA.SANTA_CAP, ToonDNA.BAG_OF_GIFTS, 'scs2')


def makeFlippy(outfit=SANTA_OUTFIT):
    shirt, sleeves, shorts, hat, backpack, shoes = outfit
    dna = ToonDNA.ToonDNA()
    dna.newToonFromProperties(*NPCToons.NPCToonDict[FLIPPY][2])
    dna.topTex, dna.sleeveTex, dna.botTex = shirt, sleeves, shorts
    dna.topTexColor = dna.sleeveTexColor = dna.botTexColor = ToonDNA.SANTA_TINT

    actor = Toon.Toon()
    actor.setName(TTLocalizer.ChristmasFlippyName)
    actor.setPickable(0)
    actor.setPlayerType(NametagGroup.CCNonPlayer)
    actor.setDNAString(dna.makeNetString())
    actor.setHat(hat, 0, 0)
    actor.setBackpack(backpack, 0, 0)
    actor.setShoes(*ToonDNA.ShoesStyles[shoes])
    actor.animFSM.request('neutral')
    return actor
