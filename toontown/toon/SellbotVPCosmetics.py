"""Client-side animation for the Senior VP (max Sellbot suit) accessories.

Same shape as HolidayCosmetics: each function takes the loaded model and returns update(elapsed), which
Toon.setHolidayAnimation calls every frame. They only move named nodes inside the model:
  hat       lamp-pivot  - the searchlight sweeps slowly from side to side
  backpack  door-hinge  - the chest door pops open every few seconds ...
            door-gear   - ... and a gold gear slides out spinning, then everything closes again
"""

from math import sin, tau


def _ease(value):
    t = max(0, min(1, value))
    return t * t * (3 - 2 * t)


def foremanHatAnimation(model):
    pivot = model.find('**/lamp-pivot')
    if pivot.isEmpty():
        return None
    rest = pivot.getH()

    def update(elapsed):
        pivot.setH(rest + 30 * sin(elapsed * tau / 5.0))

    return update


# timing of one loop of the chest door, in seconds
_CLOSED, _OPENING, _OPEN, _CLOSING = 4.0, 0.35, 1.8, 0.35
_LOOP = _CLOSED + _OPENING + _OPEN + _CLOSING


def vpPackAnimation(model):
    hinge = model.find('**/door-hinge')
    gear = model.find('**/door-gear')
    if hinge.isEmpty() or gear.isEmpty():
        return None
    openH = hinge.getH()                 # the model is saved with the door open
    gearOut = gear.getPos()
    gearIn = gearOut + (0, 0.30, 0)      # tucked back inside the pack
    spinner = gear.getChild(0) if gear.getNumChildren() else gear

    def update(elapsed):
        t = elapsed % _LOOP
        if t < _CLOSED:
            amount = 0.0
        elif t < _CLOSED + _OPENING:
            amount = _ease((t - _CLOSED) / _OPENING)
        elif t < _CLOSED + _OPENING + _OPEN:
            amount = 1.0
        else:
            amount = 1.0 - _ease((t - _CLOSED - _OPENING - _OPEN) / _CLOSING)
        hinge.setH(openH * amount)
        gear.setPos(gearIn + (gearOut - gearIn) * amount)
        gear.setScale(max(0.001, amount))
        spinner.setH(elapsed * 220)        # turns the gear about its own axle

    return update
