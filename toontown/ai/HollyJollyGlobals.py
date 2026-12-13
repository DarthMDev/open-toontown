"""Stable catalog keys and presentation for Holly Jolly Games."""

from enum import IntEnum


TITLE = 'Holly Jolly Games'
DESCRIPTION = 'Complete Golf courses and competitive races to earn holiday rewards.'
REINDEER, ELF = 1, 2
COSTUME_LOOKS = {REINDEER: 'reindeer', ELF: 'elf'}


class Window(IntEnum):
    UPCOMING = 1
    EARNING = 2
    CLAIMING = 3
    CLOSED = 4


class ItemState(IntEnum):
    LOCKED = 0
    AVAILABLE = 1
    DELIVERED = 2
    PENDING = 3
    CLOSET_FULL = 4
    TRUNK_FULL = 5
    NO_TRUNK = 6
    UNAVAILABLE = 7
    ALREADY_OWNED = 8


# ID -> (name, accepted thumbnail, ownership kind, ToonDNA symbol or costume).
# IDs remain stable independently of the display order.
CARDS = {
    1: ('Merry & Bright Outfit', 'merry-bright', 'outfit', 'MERRY_BRIGHT'),
    2: ('Snowflake Outfit', 'snowflake', 'outfit', 'SNOWFLAKE'),
    3: ('Elf Doodle Skin', 'elf-doodle', 'costume', ELF),
    4: ('Santa Christmas Cap', 'santa-cap', 'hat', 'SANTA_CAP'),
    5: ('Winter in a Globe Backpack', 'globe', 'backpack', 'WINTER_GLOBE'),
    6: ('Snowman Outfit', 'snowman', 'outfit', 'SNOWMAN'),
    7: ('Reindeer Doodle Skin', 'reindeer-doodle', 'costume', REINDEER),
    8: ('Bag of Gifts Backpack', 'bag-of-gifts', 'backpack', 'BAG_OF_GIFTS'),
    9: ("Santa's Little Toon Outfit", 'santa-outfit', 'outfit', 'SANTA'),
    10: ('Light-Up Reindeer Antlers', 'antlers', 'hat', 'REINDEER_ANTLERS'),
    11: ('Jack-in-the-Box Surprise Backpack', 'jack-in-the-box', 'backpack', 'CHRISTMAS_SURPRISE'),
}

TIERS = ((1, 5, (1, 2, 3, 4)), (2, 15, (5, 6, 7, 8)), (3, 30, (9, 10, 11)))
