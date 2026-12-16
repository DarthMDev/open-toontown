from enum import IntEnum

from direct.showbase.PythonUtil import lerp
from toontown.pets import PetTricks


VIEW = -1
DNA_FIELDS = ('setHead', 'setEars', 'setNose', 'setTail', 'setBodyTexture',
              'setColor', 'setColorScale', 'setEyeColor', 'setGender')


class Status(IntEnum):
    READY = 0
    NO_PET = 1
    UNAVAILABLE = 2
    LOCKED = 3


def trainingStats(trick, aptitude):
    low, high = PetTricks.TrickHeals[trick]
    healing = lerp(low, high, aptitude)
    current = int(healing)
    maxed = current == high
    # Aptitudes arrive in ten-thousandths. Round off floating-point noise
    # before the UI truncates to whole percentages.
    mastery = round(aptitude * 100, 2)
    nextLaff = 100 if maxed else round((healing - current) * 100, 2)
    return current, mastery, nextLaff, maxed
