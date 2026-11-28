"""Toon clothing textures, dyes, styles, and tailor collections.

The ordered texture and color lists are indexed by saved Toon DNA.
"""

from typing import NamedTuple

from panda3d.core import VBase4


Shirts = ['phase_3/maps/desat_shirt_1.png',
 'phase_3/maps/desat_shirt_2.png',
 'phase_3/maps/desat_shirt_3.png',
 'phase_3/maps/desat_shirt_4.png',
 'phase_3/maps/desat_shirt_5.png',
 'phase_3/maps/desat_shirt_6.png',
 'phase_3/maps/desat_shirt_7.png',
 'phase_3/maps/desat_shirt_8.png',
 'phase_3/maps/desat_shirt_9.png',
 'phase_3/maps/desat_shirt_10.png',
 'phase_3/maps/desat_shirt_11.png',
 'phase_3/maps/desat_shirt_12.png',
 'phase_3/maps/desat_shirt_13.png',
 'phase_3/maps/desat_shirt_14.png',
 'phase_3/maps/desat_shirt_15.png',
 'phase_3/maps/desat_shirt_16.png',
 'phase_3/maps/desat_shirt_17.png',
 'phase_3/maps/desat_shirt_18.png',
 'phase_3/maps/desat_shirt_19.png',
 'phase_3/maps/desat_shirt_20.png',
 'phase_3/maps/desat_shirt_21.png',
 'phase_3/maps/desat_shirt_22.png',
 'phase_3/maps/desat_shirt_23.png',
 'phase_4/maps/female_shirt1b.png',
 'phase_4/maps/female_shirt2.png',
 'phase_4/maps/female_shirt3.png',
 'phase_4/maps/male_shirt1.png',
 'phase_4/maps/male_shirt2_palm.png',
 'phase_4/maps/male_shirt3c.png',
 'phase_4/maps/shirt_ghost.png',
 'phase_4/maps/shirt_pumkin.png',
 'phase_4/maps/holiday_shirt1.png',
 'phase_4/maps/holiday_shirt2b.png',
 'phase_4/maps/holidayShirt3b.png',
 'phase_4/maps/holidayShirt4.png',
 'phase_4/maps/female_shirt1b.png',
 'phase_4/maps/female_shirt5New.png',
 'phase_4/maps/shirtMale4B.png',
 'phase_4/maps/shirt6New.png',
 'phase_4/maps/shirtMaleNew7.png',
 'phase_4/maps/femaleShirtNew6.png',
 'phase_4/maps/Vday1Shirt5.png',
 'phase_4/maps/Vday1Shirt6SHD.png',
 'phase_4/maps/Vday1Shirt4.png',
 'phase_4/maps/Vday_shirt2c.png',
 'phase_4/maps/shirtTieDyeNew.png',
 'phase_4/maps/male_shirt1.png',
 'phase_4/maps/StPats_shirt1.png',
 'phase_4/maps/StPats_shirt2.png',
 'phase_4/maps/ContestfishingVestShirt2.png',
 'phase_4/maps/ContestFishtankShirt1.png',
 'phase_4/maps/ContestPawShirt1.png',
 'phase_4/maps/CowboyShirt1.png',
 'phase_4/maps/CowboyShirt2.png',
 'phase_4/maps/CowboyShirt3.png',
 'phase_4/maps/CowboyShirt4.png',
 'phase_4/maps/CowboyShirt5.png',
 'phase_4/maps/CowboyShirt6.png',
 'phase_4/maps/4thJulyShirt1.png',
 'phase_4/maps/4thJulyShirt2.png',
 'phase_4/maps/shirt_Cat7_01.png',
 'phase_4/maps/shirt_Cat7_02.png',
 'phase_4/maps/contest_backpack3.png',
 'phase_4/maps/contest_leder.png',
 'phase_4/maps/contest_mellon2.png',
 'phase_4/maps/contest_race2.png',
 'phase_4/maps/PJBlueBanana2.png',
 'phase_4/maps/PJRedHorn2.png',
 'phase_4/maps/PJGlasses2.png',
 'phase_4/maps/tt_t_chr_avt_shirt_valentine1.png',
 'phase_4/maps/tt_t_chr_avt_shirt_valentine2.png',
 'phase_4/maps/tt_t_chr_avt_shirt_desat4.png',
 'phase_4/maps/tt_t_chr_avt_shirt_fishing1.png',
 'phase_4/maps/tt_t_chr_avt_shirt_fishing2.png',
 'phase_4/maps/tt_t_chr_avt_shirt_gardening1.png',
 'phase_4/maps/tt_t_chr_avt_shirt_gardening2.png',
 'phase_4/maps/tt_t_chr_avt_shirt_party1.png',
 'phase_4/maps/tt_t_chr_avt_shirt_party2.png',
 'phase_4/maps/tt_t_chr_avt_shirt_racing1.png',
 'phase_4/maps/tt_t_chr_avt_shirt_racing2.png',
 'phase_4/maps/tt_t_chr_avt_shirt_summer1.png',
 'phase_4/maps/tt_t_chr_avt_shirt_summer2.png',
 'phase_4/maps/tt_t_chr_avt_shirt_golf1.png',
 'phase_4/maps/tt_t_chr_avt_shirt_golf2.png',
 'phase_4/maps/tt_t_chr_avt_shirt_halloween1.png',
 'phase_4/maps/tt_t_chr_avt_shirt_halloween2.png',
 'phase_4/maps/tt_t_chr_avt_shirt_marathon1.png',
 'phase_4/maps/tt_t_chr_avt_shirt_saveBuilding1.png',
 'phase_4/maps/tt_t_chr_avt_shirt_saveBuilding2.png',
 'phase_4/maps/tt_t_chr_avt_shirt_toonTask1.png',
 'phase_4/maps/tt_t_chr_avt_shirt_toonTask2.png',
 'phase_4/maps/tt_t_chr_avt_shirt_trolley1.png',
 'phase_4/maps/tt_t_chr_avt_shirt_trolley2.png',
 'phase_4/maps/tt_t_chr_avt_shirt_winter1.png',
 'phase_4/maps/tt_t_chr_avt_shirt_halloween3.png',
 'phase_4/maps/tt_t_chr_avt_shirt_halloween4.png',
 'phase_4/maps/tt_t_chr_avt_shirt_valentine3.png',
 'phase_4/maps/tt_t_chr_shirt_scientistC.png',
 'phase_4/maps/tt_t_chr_shirt_scientistA.png',
 'phase_4/maps/tt_t_chr_shirt_scientistB.png',
 'phase_4/maps/tt_t_chr_avt_shirt_mailbox.png',
 'phase_4/maps/tt_t_chr_avt_shirt_trashcan.png',
 'phase_4/maps/tt_t_chr_avt_shirt_loonyLabs.png',
 'phase_4/maps/tt_t_chr_avt_shirt_hydrant.png',
 'phase_4/maps/tt_t_chr_avt_shirt_whistle.png',
 'phase_4/maps/tt_t_chr_avt_shirt_cogbuster.png',
 'phase_4/maps/tt_t_chr_avt_shirt_mostCogsDefeated01.png',
 'phase_4/maps/tt_t_chr_avt_shirt_victoryParty01.png',
 'phase_4/maps/tt_t_chr_avt_shirt_victoryParty02.png',
 'phase_4/maps/tt_t_chr_avt_shirt_sellbotIcon.png',
 'phase_4/maps/tt_t_chr_avt_shirt_sellbotVPIcon.png',
 'phase_4/maps/tt_t_chr_avt_shirt_sellbotCrusher.png',
 'phase_4/maps/tt_t_chr_avt_shirt_jellyBeans.png',
 'phase_4/maps/tt_t_chr_avt_shirt_doodle.png',
 'phase_4/maps/tt_t_chr_avt_shirt_halloween5.png',
 'phase_4/maps/tt_t_chr_avt_shirt_halloweenTurtle.png',
 'phase_4/maps/tt_t_chr_avt_shirt_greentoon1.png',
 'phase_4/maps/tt_t_chr_avt_shirt_getConnectedMoverShaker.png',
 'phase_4/maps/tt_t_chr_avt_shirt_racingGrandPrix.png',
 'phase_4/maps/tt_t_chr_avt_shirt_lawbotIcon.png',
 'phase_4/maps/tt_t_chr_avt_shirt_lawbotVPIcon.png',
 'phase_4/maps/tt_t_chr_avt_shirt_lawbotCrusher.png',
 'phase_4/maps/tt_t_chr_avt_shirt_bee.png',
 'phase_4/maps/tt_t_chr_avt_shirt_pirate.png',
 'phase_4/maps/tt_t_chr_avt_shirt_supertoon.png',
 'phase_4/maps/tt_t_chr_avt_shirt_vampire.png',
 'phase_4/maps/tt_t_chr_avt_shirt_dinosaur.png',
 'phase_4/maps/tt_t_chr_avt_shirt_fishing04.png',
 'phase_4/maps/tt_t_chr_avt_shirt_golf03.png',
 'phase_4/maps/tt_t_chr_avt_shirt_mostCogsDefeated02.png',
 'phase_4/maps/tt_t_chr_avt_shirt_racing03.png',
 'phase_4/maps/tt_t_chr_avt_shirt_saveBuilding3.png',
 'phase_4/maps/tt_t_chr_avt_shirt_trolley03.png',
 'phase_4/maps/tt_t_chr_avt_shirt_fishing05.png',
 'phase_4/maps/tt_t_chr_avt_shirt_golf04.png',
 'phase_4/maps/tt_t_chr_avt_shirt_halloween06.png',
 'phase_4/maps/tt_t_chr_avt_shirt_winter03.png',
 'phase_4/maps/tt_t_chr_avt_shirt_halloween07.png',
 'phase_4/maps/tt_t_chr_avt_shirt_winter02.png',
 'phase_4/maps/tt_t_chr_avt_shirt_fishing06.png',
 'phase_4/maps/tt_t_chr_avt_shirt_fishing07.png',
 'phase_4/maps/tt_t_chr_avt_shirt_golf05.png',
 'phase_4/maps/tt_t_chr_avt_shirt_racing04.png',
 'phase_4/maps/tt_t_chr_avt_shirt_racing05.png',
 'phase_4/maps/tt_t_chr_avt_shirt_mostCogsDefeated03.png',
 'phase_4/maps/tt_t_chr_avt_shirt_mostCogsDefeated04.png',
 'phase_4/maps/tt_t_chr_avt_shirt_trolley04.png',
 'phase_4/maps/tt_t_chr_avt_shirt_trolley05.png',
 'phase_4/maps/tt_t_chr_avt_shirt_saveBuilding4.png',
 'phase_4/maps/tt_t_chr_avt_shirt_saveBuilding05.png',
 'phase_4/maps/tt_t_chr_avt_shirt_anniversary.png']
BoyShirts = [(0, 0),
 (1, 1),
 (2, 2),
 (3, 3),
 (4, 4),
 (5, 5),
 (8, 8),
 (9, 9),
 (10, 0),
 (11, 0),
 (14, 10),
 (16, 0),
 (17, 0),
 (18, 12),
 (19, 13)]
GirlShirts = [(0, 0),
 (1, 1),
 (2, 2),
 (3, 3),
 (5, 5),
 (6, 6),
 (7, 7),
 (9, 9),
 (12, 0),
 (13, 11),
 (15, 11),
 (16, 0),
 (20, 0),
 (21, 0),
 (22, 0)]


Sleeves = ['phase_3/maps/desat_sleeve_1.png',
 'phase_3/maps/desat_sleeve_2.png',
 'phase_3/maps/desat_sleeve_3.png',
 'phase_3/maps/desat_sleeve_4.png',
 'phase_3/maps/desat_sleeve_5.png',
 'phase_3/maps/desat_sleeve_6.png',
 'phase_3/maps/desat_sleeve_7.png',
 'phase_3/maps/desat_sleeve_8.png',
 'phase_3/maps/desat_sleeve_9.png',
 'phase_3/maps/desat_sleeve_10.png',
 'phase_3/maps/desat_sleeve_15.png',
 'phase_3/maps/desat_sleeve_16.png',
 'phase_3/maps/desat_sleeve_19.png',
 'phase_3/maps/desat_sleeve_20.png',
 'phase_4/maps/female_sleeve1b.png',
 'phase_4/maps/female_sleeve2.png',
 'phase_4/maps/female_sleeve3.png',
 'phase_4/maps/male_sleeve1.png',
 'phase_4/maps/male_sleeve2_palm.png',
 'phase_4/maps/male_sleeve3c.png',
 'phase_4/maps/shirt_Sleeve_ghost.png',
 'phase_4/maps/shirt_Sleeve_pumkin.png',
 'phase_4/maps/holidaySleeve1.png',
 'phase_4/maps/holidaySleeve3.png',
 'phase_4/maps/female_sleeve1b.png',
 'phase_4/maps/female_sleeve5New.png',
 'phase_4/maps/male_sleeve4New.png',
 'phase_4/maps/sleeve6New.png',
 'phase_4/maps/SleeveMaleNew7.png',
 'phase_4/maps/female_sleeveNew6.png',
 'phase_4/maps/Vday5Sleeve.png',
 'phase_4/maps/Vda6Sleeve.png',
 'phase_4/maps/Vday_shirt4sleeve.png',
 'phase_4/maps/Vday2cSleeve.png',
 'phase_4/maps/sleeveTieDye.png',
 'phase_4/maps/male_sleeve1.png',
 'phase_4/maps/StPats_sleeve.png',
 'phase_4/maps/StPats_sleeve2.png',
 'phase_4/maps/ContestfishingVestSleeve1.png',
 'phase_4/maps/ContestFishtankSleeve1.png',
 'phase_4/maps/ContestPawSleeve1.png',
 'phase_4/maps/CowboySleeve1.png',
 'phase_4/maps/CowboySleeve2.png',
 'phase_4/maps/CowboySleeve3.png',
 'phase_4/maps/CowboySleeve4.png',
 'phase_4/maps/CowboySleeve5.png',
 'phase_4/maps/CowboySleeve6.png',
 'phase_4/maps/4thJulySleeve1.png',
 'phase_4/maps/4thJulySleeve2.png',
 'phase_4/maps/shirt_sleeveCat7_01.png',
 'phase_4/maps/shirt_sleeveCat7_02.png',
 'phase_4/maps/contest_backpack_sleeve.png',
 'phase_4/maps/Contest_leder_sleeve.png',
 'phase_4/maps/contest_mellon_sleeve2.png',
 'phase_4/maps/contest_race_sleeve.png',
 'phase_4/maps/PJSleeveBlue.png',
 'phase_4/maps/PJSleeveRed.png',
 'phase_4/maps/PJSleevePurple.png',
 'phase_4/maps/tt_t_chr_avt_shirtSleeve_valentine1.png',
 'phase_4/maps/tt_t_chr_avt_shirtSleeve_valentine2.png',
 'phase_4/maps/tt_t_chr_avt_shirtSleeve_desat4.png',
 'phase_4/maps/tt_t_chr_avt_shirtSleeve_fishing1.png',
 'phase_4/maps/tt_t_chr_avt_shirtSleeve_fishing2.png',
 'phase_4/maps/tt_t_chr_avt_shirtSleeve_gardening1.png',
 'phase_4/maps/tt_t_chr_avt_shirtSleeve_gardening2.png',
 'phase_4/maps/tt_t_chr_avt_shirtSleeve_party1.png',
 'phase_4/maps/tt_t_chr_avt_shirtSleeve_party2.png',
 'phase_4/maps/tt_t_chr_avt_shirtSleeve_racing1.png',
 'phase_4/maps/tt_t_chr_avt_shirtSleeve_racing2.png',
 'phase_4/maps/tt_t_chr_avt_shirtSleeve_summer1.png',
 'phase_4/maps/tt_t_chr_avt_shirtSleeve_summer2.png',
 'phase_4/maps/tt_t_chr_avt_shirtSleeve_golf1.png',
 'phase_4/maps/tt_t_chr_avt_shirtSleeve_golf2.png',
 'phase_4/maps/tt_t_chr_avt_shirtSleeve_halloween1.png',
 'phase_4/maps/tt_t_chr_avt_shirtSleeve_halloween2.png',
 'phase_4/maps/tt_t_chr_avt_shirtSleeve_marathon1.png',
 'phase_4/maps/tt_t_chr_avt_shirtSleeve_saveBuilding1.png',
 'phase_4/maps/tt_t_chr_avt_shirtSleeve_saveBuilding2.png',
 'phase_4/maps/tt_t_chr_avt_shirtSleeve_toonTask1.png',
 'phase_4/maps/tt_t_chr_avt_shirtSleeve_toonTask2.png',
 'phase_4/maps/tt_t_chr_avt_shirtSleeve_trolley1.png',
 'phase_4/maps/tt_t_chr_avt_shirtSleeve_trolley2.png',
 'phase_4/maps/tt_t_chr_avt_shirtSleeve_winter1.png',
 'phase_4/maps/tt_t_chr_avt_shirtSleeve_halloween3.png',
 'phase_4/maps/tt_t_chr_avt_shirtSleeve_halloween4.png',
 'phase_4/maps/tt_t_chr_avt_shirtSleeve_valentine3.png',
 'phase_4/maps/tt_t_chr_shirtSleeve_scientist.png',
 'phase_4/maps/tt_t_chr_avt_shirtSleeve_mailbox.png',
 'phase_4/maps/tt_t_chr_avt_shirtSleeve_trashcan.png',
 'phase_4/maps/tt_t_chr_avt_shirtSleeve_loonyLabs.png',
 'phase_4/maps/tt_t_chr_avt_shirtSleeve_hydrant.png',
 'phase_4/maps/tt_t_chr_avt_shirtSleeve_whistle.png',
 'phase_4/maps/tt_t_chr_avt_shirtSleeve_cogbuster.png',
 'phase_4/maps/tt_t_chr_avt_shirtSleeve_mostCogsDefeated01.png',
 'phase_4/maps/tt_t_chr_avt_shirtSleeve_victoryParty01.png',
 'phase_4/maps/tt_t_chr_avt_shirtSleeve_victoryParty02.png',
 'phase_4/maps/tt_t_chr_avt_shirtSleeve_sellbotIcon.png',
 'phase_4/maps/tt_t_chr_avt_shirtSleeve_sellbotVPIcon.png',
 'phase_4/maps/tt_t_chr_avt_shirtSleeve_sellbotCrusher.png',
 'phase_4/maps/tt_t_chr_avt_shirtSleeve_jellyBeans.png',
 'phase_4/maps/tt_t_chr_avt_shirtSleeve_doodle.png',
 'phase_4/maps/tt_t_chr_avt_shirtSleeve_halloween5.png',
 'phase_4/maps/tt_t_chr_avt_shirtSleeve_halloweenTurtle.png',
 'phase_4/maps/tt_t_chr_avt_shirtSleeve_greentoon1.png',
 'phase_4/maps/tt_t_chr_avt_shirtSleeve_getConnectedMoverShaker.png',
 'phase_4/maps/tt_t_chr_avt_shirtSleeve_racingGrandPrix.png',
 'phase_4/maps/tt_t_chr_avt_shirtSleeve_lawbotIcon.png',
 'phase_4/maps/tt_t_chr_avt_shirtSleeve_lawbotVPIcon.png',
 'phase_4/maps/tt_t_chr_avt_shirtSleeve_lawbotCrusher.png',
 'phase_4/maps/tt_t_chr_avt_shirtSleeve_bee.png',
 'phase_4/maps/tt_t_chr_avt_shirtSleeve_pirate.png',
 'phase_4/maps/tt_t_chr_avt_shirtSleeve_supertoon.png',
 'phase_4/maps/tt_t_chr_avt_shirtSleeve_vampire.png',
 'phase_4/maps/tt_t_chr_avt_shirtSleeve_dinosaur.png',
 'phase_4/maps/tt_t_chr_avt_shirtSleeve_fishing04.png',
 'phase_4/maps/tt_t_chr_avt_shirtSleeve_golf03.png',
 'phase_4/maps/tt_t_chr_avt_shirtSleeve_mostCogsDefeated02.png',
 'phase_4/maps/tt_t_chr_avt_shirtSleeve_racing03.png',
 'phase_4/maps/tt_t_chr_avt_shirtSleeve_saveBuilding3.png',
 'phase_4/maps/tt_t_chr_avt_shirtSleeve_trolley03.png',
 'phase_4/maps/tt_t_chr_avt_shirtSleeve_fishing05.png',
 'phase_4/maps/tt_t_chr_avt_shirtSleeve_golf04.png',
 'phase_4/maps/tt_t_chr_avt_shirtSleeve_halloween06.png',
 'phase_4/maps/tt_t_chr_avt_shirtSleeve_winter03.png',
 'phase_4/maps/tt_t_chr_avt_shirtSleeve_halloween07.png',
 'phase_4/maps/tt_t_chr_avt_shirtSleeve_winter02.png',
 'phase_4/maps/tt_t_chr_avt_shirtSleeve_fishing06.png',
 'phase_4/maps/tt_t_chr_avt_shirtSleeve_fishing07.png',
 'phase_4/maps/tt_t_chr_avt_shirtSleeve_golf05.png',
 'phase_4/maps/tt_t_chr_avt_shirtSleeve_racing04.png',
 'phase_4/maps/tt_t_chr_avt_shirtSleeve_racing05.png',
 'phase_4/maps/tt_t_chr_avt_shirtSleeve_mostCogsDefeated03.png',
 'phase_4/maps/tt_t_chr_avt_shirtSleeve_mostCogsDefeated04.png',
 'phase_4/maps/tt_t_chr_avt_shirtSleeve_trolley04.png',
 'phase_4/maps/tt_t_chr_avt_shirtSleeve_trolley05.png',
 'phase_4/maps/tt_t_chr_avt_shirtSleeve_saveBuilding4.png',
 'phase_4/maps/tt_t_chr_avt_shirtSleeve_saveBuilding05.png',
 'phase_4/maps/tt_t_chr_avt_shirtSleeve_anniversary.png']
# Legacy shorts and bottoms are used for NPC outfits.
# TODO remove these once we find a better way to handle these for NPCS

BoyShorts = ['phase_3/maps/desat_shorts_1.png',
 'phase_3/maps/desat_shorts_2.png',
 'phase_3/maps/desat_shorts_4.png',
 'phase_3/maps/desat_shorts_6.png',
 'phase_3/maps/desat_shorts_7.png',
 'phase_3/maps/desat_shorts_8.png',
 'phase_3/maps/desat_shorts_9.png',
 'phase_3/maps/desat_shorts_10.png',
 'phase_4/maps/VdayShorts2.png',
 'phase_4/maps/shorts4.png',
 'phase_4/maps/shorts1.png',
 'phase_4/maps/shorts5.png',
 'phase_4/maps/CowboyShorts1.png',
 'phase_4/maps/CowboyShorts2.png',
 'phase_4/maps/4thJulyShorts1.png',
 'phase_4/maps/shortsCat7_01.png',
 'phase_4/maps/Blue_shorts_1.png',
 'phase_4/maps/Red_shorts_1.png',
 'phase_4/maps/Purple_shorts_1.png',
 'phase_4/maps/tt_t_chr_avt_shorts_winter1.png',
 'phase_4/maps/tt_t_chr_avt_shorts_winter2.png',
 'phase_4/maps/tt_t_chr_avt_shorts_winter3.png',
 'phase_4/maps/tt_t_chr_avt_shorts_winter4.png',
 'phase_4/maps/tt_t_chr_avt_shorts_valentine1.png',
 'phase_4/maps/tt_t_chr_avt_shorts_valentine2.png',
 'phase_4/maps/tt_t_chr_avt_shorts_fishing1.png',
 'phase_4/maps/tt_t_chr_avt_shorts_gardening1.png',
 'phase_4/maps/tt_t_chr_avt_shorts_party1.png',
 'phase_4/maps/tt_t_chr_avt_shorts_racing1.png',
 'phase_4/maps/tt_t_chr_avt_shorts_summer1.png',
 'phase_4/maps/tt_t_chr_avt_shorts_golf1.png',
 'phase_4/maps/tt_t_chr_avt_shorts_halloween1.png',
 'phase_4/maps/tt_t_chr_avt_shorts_halloween2.png',
 'phase_4/maps/tt_t_chr_avt_shorts_saveBuilding1.png',
 'phase_4/maps/tt_t_chr_avt_shorts_trolley1.png',
 'phase_4/maps/tt_t_chr_avt_shorts_halloween4.png',
 'phase_4/maps/tt_t_chr_avt_shorts_halloween3.png',
 'phase_4/maps/tt_t_chr_shorts_scientistA.png',
 'phase_4/maps/tt_t_chr_shorts_scientistB.png',
 'phase_4/maps/tt_t_chr_shorts_scientistC.png',
 'phase_4/maps/tt_t_chr_avt_shorts_cogbuster.png',
 'phase_4/maps/tt_t_chr_avt_shorts_sellbotCrusher.png',
 'phase_4/maps/tt_t_chr_avt_shorts_halloween5.png',
 'phase_4/maps/tt_t_chr_avt_shorts_halloweenTurtle.png',
 'phase_4/maps/tt_t_chr_avt_shorts_greentoon1.png',
 'phase_4/maps/tt_t_chr_avt_shorts_racingGrandPrix.png',
 'phase_4/maps/tt_t_chr_avt_shorts_lawbotCrusher.png',
 'phase_4/maps/tt_t_chr_avt_shorts_bee.png',
 'phase_4/maps/tt_t_chr_avt_shorts_pirate.png',
 'phase_4/maps/tt_t_chr_avt_shorts_supertoon.png',
 'phase_4/maps/tt_t_chr_avt_shorts_vampire.png',
 'phase_4/maps/tt_t_chr_avt_shorts_dinosaur.png',
 'phase_4/maps/tt_t_chr_avt_shorts_golf03.png',
 'phase_4/maps/tt_t_chr_avt_shorts_racing03.png',
 'phase_4/maps/tt_t_chr_avt_shorts_golf04.png',
 'phase_4/maps/tt_t_chr_avt_shorts_golf05.png',
 'phase_4/maps/tt_t_chr_avt_shorts_racing04.png',
 'phase_4/maps/tt_t_chr_avt_shorts_racing05.png']
SHORTS = 0
SKIRT = 1
GirlBottoms = [('phase_3/maps/desat_skirt_1.png', SKIRT),
 ('phase_3/maps/desat_skirt_2.png', SKIRT),
 ('phase_3/maps/desat_skirt_3.png', SKIRT),
 ('phase_3/maps/desat_skirt_4.png', SKIRT),
 ('phase_3/maps/desat_skirt_5.png', SKIRT),
 ('phase_3/maps/desat_shorts_1.png', SHORTS),
 ('phase_3/maps/desat_shorts_5.png', SHORTS),
 ('phase_3/maps/desat_skirt_6.png', SKIRT),
 ('phase_3/maps/desat_skirt_7.png', SKIRT),
 ('phase_3/maps/desat_shorts_10.png', SHORTS),
 ('phase_4/maps/female_skirt1.png', SKIRT),
 ('phase_4/maps/female_skirt2.png', SKIRT),
 ('phase_4/maps/female_skirt3.png', SKIRT),
 ('phase_4/maps/VdaySkirt1.png', SKIRT),
 ('phase_4/maps/skirtNew5.png', SKIRT),
 ('phase_4/maps/shorts5.png', SHORTS),
 ('phase_4/maps/CowboySkirt1.png', SKIRT),
 ('phase_4/maps/CowboySkirt2.png', SKIRT),
 ('phase_4/maps/4thJulySkirt1.png', SKIRT),
 ('phase_4/maps/skirtCat7_01.png', SKIRT),
 ('phase_4/maps/Blue_shorts_1.png', SHORTS),
 ('phase_4/maps/Red_shorts_1.png', SHORTS),
 ('phase_4/maps/Purple_shorts_1.png', SHORTS),
 ('phase_4/maps/tt_t_chr_avt_skirt_winter1.png', SKIRT),
 ('phase_4/maps/tt_t_chr_avt_skirt_winter2.png', SKIRT),
 ('phase_4/maps/tt_t_chr_avt_skirt_winter3.png', SKIRT),
 ('phase_4/maps/tt_t_chr_avt_skirt_winter4.png', SKIRT),
 ('phase_4/maps/tt_t_chr_avt_skirt_valentine1.png', SKIRT),
 ('phase_4/maps/tt_t_chr_avt_skirt_valentine2.png', SKIRT),
 ('phase_4/maps/tt_t_chr_avt_skirt_fishing1.png', SKIRT),
 ('phase_4/maps/tt_t_chr_avt_skirt_gardening1.png', SKIRT),
 ('phase_4/maps/tt_t_chr_avt_skirt_party1.png', SKIRT),
 ('phase_4/maps/tt_t_chr_avt_skirt_racing1.png', SKIRT),
 ('phase_4/maps/tt_t_chr_avt_skirt_summer1.png', SKIRT),
 ('phase_4/maps/tt_t_chr_avt_skirt_golf1.png', SKIRT),
 ('phase_4/maps/tt_t_chr_avt_skirt_halloween1.png', SKIRT),
 ('phase_4/maps/tt_t_chr_avt_skirt_halloween2.png', SKIRT),
 ('phase_4/maps/tt_t_chr_avt_skirt_saveBuilding1.png', SKIRT),
 ('phase_4/maps/tt_t_chr_avt_skirt_trolley1.png', SKIRT),
 ('phase_4/maps/tt_t_chr_avt_skirt_halloween3.png', SKIRT),
 ('phase_4/maps/tt_t_chr_avt_skirt_halloween4.png', SKIRT),
 ('phase_4/maps/tt_t_chr_shorts_scientistA.png', SHORTS),
 ('phase_4/maps/tt_t_chr_shorts_scientistB.png', SHORTS),
 ('phase_4/maps/tt_t_chr_shorts_scientistC.png', SHORTS),
 ('phase_4/maps/tt_t_chr_avt_shorts_cogbuster.png', SHORTS),
 ('phase_4/maps/tt_t_chr_avt_shorts_sellbotCrusher.png', SHORTS),
 ('phase_4/maps/tt_t_chr_avt_shorts_halloween5.png', SHORTS),
 ('phase_4/maps/tt_t_chr_avt_shorts_halloweenTurtle.png', SHORTS),
 ('phase_4/maps/tt_t_chr_avt_skirt_greentoon1.png', SKIRT),
 ('phase_4/maps/tt_t_chr_avt_skirt_racingGrandPrix.png', SKIRT),
 ('phase_4/maps/tt_t_chr_avt_shorts_lawbotCrusher.png', SHORTS),
 ('phase_4/maps/tt_t_chr_avt_shorts_bee.png', SHORTS),
 ('phase_4/maps/tt_t_chr_avt_shorts_pirate.png', SHORTS),
 ('phase_4/maps/tt_t_chr_avt_skirt_pirate.png', SKIRT),
 ('phase_4/maps/tt_t_chr_avt_shorts_supertoon.png', SHORTS),
 ('phase_4/maps/tt_t_chr_avt_shorts_vampire.png', SHORTS),
 ('phase_4/maps/tt_t_chr_avt_shorts_dinosaur.png', SHORTS),
 ('phase_4/maps/tt_t_chr_avt_skirt_golf02.png', SKIRT),
 ('phase_4/maps/tt_t_chr_avt_skirt_racing03.png', SKIRT),
 ('phase_4/maps/tt_t_chr_avt_skirt_golf03.png', SKIRT),
 ('phase_4/maps/tt_t_chr_avt_skirt_golf04.png', SKIRT),
 ('phase_4/maps/tt_t_chr_avt_skirt_racing04.png', SKIRT),
 ('phase_4/maps/tt_t_chr_avt_skirt_racing05.png', SKIRT)]

# Retain the shared list and legacy ordering used by saved DNA and NPC outfits.
Bottoms = GirlBottoms
for short in BoyShorts:
    Bottoms.append((short, SHORTS))

for bottom in Bottoms:
    if Bottoms.count(bottom) > 1:
        Bottoms.remove(bottom)


ClothesColors = [VBase4(0.933594, 0.265625, 0.28125, 1.0),
 VBase4(0.863281, 0.40625, 0.417969, 1.0),
 VBase4(0.710938, 0.234375, 0.4375, 1.0),
 VBase4(0.992188, 0.480469, 0.167969, 1.0),
 VBase4(0.996094, 0.898438, 0.320312, 1.0),
 VBase4(0.550781, 0.824219, 0.324219, 1.0),
 VBase4(0.242188, 0.742188, 0.515625, 1.0),
 VBase4(0.433594, 0.90625, 0.835938, 1.0),
 VBase4(0.347656, 0.820312, 0.953125, 1.0),
 VBase4(0.191406, 0.5625, 0.773438, 1.0),
 VBase4(0.285156, 0.328125, 0.726562, 1.0),
 VBase4(0.460938, 0.378906, 0.824219, 1.0),
 VBase4(0.546875, 0.28125, 0.75, 1.0),
 VBase4(0.570312, 0.449219, 0.164062, 1.0),
 VBase4(0.640625, 0.355469, 0.269531, 1.0),
 VBase4(0.996094, 0.695312, 0.511719, 1.0),
 VBase4(0.832031, 0.5, 0.296875, 1.0),
 VBase4(0.992188, 0.480469, 0.167969, 1.0),
 VBase4(0.550781, 0.824219, 0.324219, 1.0),
 VBase4(0.433594, 0.90625, 0.835938, 1.0),
 VBase4(0.347656, 0.820312, 0.953125, 1.0),
 VBase4(0.96875, 0.691406, 0.699219, 1.0),
 VBase4(0.996094, 0.957031, 0.597656, 1.0),
 VBase4(0.855469, 0.933594, 0.492188, 1.0),
 VBase4(0.558594, 0.589844, 0.875, 1.0),
 VBase4(0.726562, 0.472656, 0.859375, 1.0),
 VBase4(0.898438, 0.617188, 0.90625, 1.0),
 VBase4(1.0, 1.0, 1.0, 1.0),
 VBase4(0.0, 0.2, 0.956862, 1.0),
 VBase4(0.972549, 0.094117, 0.094117, 1.0),
 VBase4(0.447058, 0.0, 0.90196, 1.0)]

ShirtStyles = {
    # name : [ shirtIdx, sleeveIdx, [(ShirtColorIdx, sleeveColorIdx), ... ]]
    # -------------------------------------------------------------------------
    # Boy styles
    # -------------------------------------------------------------------------
    # solid
    'bss1': [0, 0, [(0, 0), (1, 1), (2, 2), (3, 3), (4, 4), (5, 5), (6, 6),
                    (7, 7), (8, 8), (9, 9), (10, 10), (11, 11), (12, 12),
                    (27, 27)]],
    # single stripe
    'bss2': [1, 1, [(0, 0), (1, 1), (2, 2), (3, 3), (4, 4), (5, 5), (6, 6),
                    (7, 7), (8, 8), (9, 9), (10, 10), (11, 11), (12, 12)]],
    # collar
    'bss3': [2, 2, [(0, 0), (1, 1), (2, 2), (3, 3), (4, 4), (5, 5), (6, 6),
                    (7, 7), (8, 8), (9, 9), (10, 10), (11, 11), (12, 12)]],
    # double stripe
    'bss4': [3, 3, [(0, 0), (1, 1), (2, 2), (3, 3), (4, 4), (5, 5), (6, 6),
                    (7, 7), (8, 8), (9, 9), (10, 10), (11, 11), (12, 12)]],
    # multiple stripes
    'bss5': [4, 4, [(0, 0), (1, 1), (2, 2), (3, 3), (4, 4), (5, 5), (6, 6),
                    (9, 9), (10, 10), (11, 11), (12, 12)]],
    # collar w/ pocket
    'bss6': [5, 5, [(0, 0), (1, 1), (2, 2), (3, 3), (4, 4), (5, 5), (6, 6),
                    (7, 7), (8, 8), (9, 9), (10, 10), (11, 11), (12, 12)]],
    # hawaiian
    'bss7': [8, 8, [(0, 0), (1, 1), (2, 2), (3, 3), (4, 4), (5, 5), (6, 6),
                    (8, 8), (9, 9), (11, 11), (12, 12), (27, 27)]],
    # collar w/ 2 pockets
    'bss8': [9, 9, [(0, 0), (1, 1), (2, 2), (3, 3), (4, 4), (5, 5), (6, 6),
                    (7, 7), (8, 8), (9, 9), (10, 10), (11, 11), (12, 12)]],
    # bowling shirt
    'bss9': [10, 0, [(0, 0), (1, 1), (2, 2), (3, 3), (4, 4), (5, 5), (6, 6),
                     (7, 7), (8, 8), (9, 9), (10, 10), (11, 11), (12, 12),
                     (27, 27)]],
    # vest (special)
    'bss10': [11, 0, [(0, 0), (1, 1), (2, 2), (3, 3), (4, 4), (5, 5), (6, 6),
                      (7, 7), (8, 8), (9, 9), (10, 10), (11, 11), (12, 12),
                      (27, 27)]],
    # collar w/ ruffles
    'bss11': [14, 10, [(0, 0), (1, 1), (2, 2), (3, 3), (4, 4), (5, 5), (6, 6),
                       (7, 7), (8, 8), (9, 9), (10, 10), (11, 11), (12, 12)]],
    # soccer jersey (special)
    'bss12': [16, 0, [(27, 27), (27, 4), (27, 5), (27, 6), (27, 7),
                      (27, 8), (27, 9)]],
    # lightning bolt (special)
    'bss13': [17, 0, [(0, 0), (1, 1), (2, 2), (3, 3), (4, 4), (5, 5), (6, 6),
                      (7, 7), (8, 8), (9, 9), (10, 10), (11, 11), (12, 12)]],
    # jersey 19 (special)
    'bss14': [18, 12, [(0, 0), (1, 1), (2, 2), (3, 3), (4, 4), (5, 5), (6, 6),
                       (8, 8), (9, 9), (11, 11), (12, 12), (27, 27)]],
    # guayavera
    'bss15': [19, 13, [(0, 0), (1, 1), (2, 2), (3, 3), (4, 4), (5, 5), (6, 6),
                       (7, 7), (8, 8), (9, 9), (10, 10), (11, 11), (12, 12),
                       (27, 27)]],
    # -------------------------------------------------------------------------
    # Girl styles
    # -------------------------------------------------------------------------
    # solid
    'gss1': [0, 0, [(0, 0), (1, 1), (2, 2), (3, 3), (4, 4), (5, 5), (6, 6),
                    (7, 7), (8, 8), (9, 9), (11, 11), (12, 12), (21, 21),
                    (22, 22), (23, 23), (24, 24), (25, 25), (26, 26),
                    (27, 27)]],
    # single stripe
    'gss2': [1, 1, [(0, 0), (1, 1), (2, 2), (3, 3), (4, 4), (5, 5), (6, 6),
                    (7, 7), (8, 8), (9, 9), (11, 11), (12, 12), (21, 21),
                    (22, 22), (23, 23), (24, 24), (25, 25), (26, 26)]],
    # collar
    'gss3': [2, 2, [(0, 0), (1, 1), (2, 2), (3, 3), (4, 4), (5, 5), (6, 6),
                    (7, 7), (8, 8), (9, 9), (11, 11), (12, 12), (21, 21),
                    (22, 22), (23, 23), (24, 24), (25, 25), (26, 26)]],
    # double stripes
    'gss4': [3, 3, [(0, 0), (1, 1), (2, 2), (3, 3), (4, 4), (5, 5), (6, 6),
                    (7, 7), (8, 8), (9, 9), (11, 11), (12, 12), (21, 21),
                    (22, 22), (23, 23), (24, 24), (25, 25), (26, 26)]],
    # collar w/ pocket
    'gss5': [5, 5, [(0, 0), (1, 1), (2, 2), (3, 3), (4, 4), (5, 5), (6, 6),
                    (7, 7), (8, 8), (9, 9), (11, 11), (12, 12), (21, 21),
                    (22, 22), (23, 23), (24, 24), (25, 25), (26, 26)]],
    # flower print
    'gss6': [6, 6, [(0, 0), (1, 1), (2, 2), (3, 3), (4, 4), (5, 5), (6, 6),
                    (7, 7), (8, 8), (9, 9), (11, 11), (12, 12), (21, 21),
                    (22, 22), (23, 23), (24, 24), (25, 25), (26, 26)]],
    # flower trim (special)
    'gss7': [7, 7, [(0, 0), (1, 1), (2, 2), (3, 3), (4, 4), (5, 5), (6, 6),
                    (7, 7), (8, 8), (9, 9), (11, 11), (12, 12), (21, 21),
                    (22, 22), (23, 23), (24, 24), (25, 25), (26, 26)]],
    # collar w/ 2 pockets
    'gss8': [9, 9, [(0, 0), (1, 1), (2, 2), (3, 3), (4, 4), (5, 5), (6, 6),
                    (7, 7), (8, 8), (9, 9), (11, 11), (12, 12), (21, 21),
                    (22, 22), (23, 23), (24, 24), (25, 25), (26, 26)]],
    # denim vest (special)
    'gss9': [12, 0, [(27, 27)]],
    # peasant
    'gss10': [13, 11, [(0, 0), (1, 1), (2, 2), (3, 3), (4, 4), (5, 5), (6, 6),
                       (7, 7), (8, 8), (9, 9), (10, 10), (11, 11), (12, 12),
                       (21, 21), (22, 22), (23, 23), (24, 24), (25, 25),
                       (26, 26)]],
    # peasant w/ mid stripe
    'gss11': [15, 11, [(0, 0), (1, 1), (2, 2), (3, 3), (4, 4), (5, 5), (6, 6),
                       (7, 7), (8, 8), (9, 9), (10, 10), (11, 11), (12, 12),
                       (21, 21), (22, 22), (23, 23), (24, 24), (25, 25),
                       (26, 26)]],
    # soccer jersey (special)
    'gss12': [16, 0, [(27, 27), (27, 4), (27, 5), (27, 6), (27, 7),
                      (27, 8), (27, 9)]],
    # hearts
    'gss13': [20, 0, [(0, 0), (1, 1), (2, 2), (3, 3), (4, 4), (5, 5), (6, 6),
                      (7, 7), (8, 8), (9, 9), (10, 10), (11, 11), (12, 12),
                      (21, 21), (22, 22), (23, 23), (24, 24), (25, 25),
                      (26, 26)]],
    # stars (special)
    'gss14': [21, 0, [(0, 0), (1, 1), (2, 2), (3, 3), (4, 4), (5, 5), (6, 6),
                      (7, 7), (8, 8), (9, 9), (10, 10), (11, 11), (12, 12),
                      (21, 21), (22, 22), (23, 23), (24, 24), (25, 25),
                      (26, 26)]],
    # flower
    'gss15': [22, 0, [(0, 0), (1, 1), (2, 2), (3, 3), (4, 4), (5, 5), (6, 6),
                      (7, 7), (8, 8), (9, 9), (10, 10), (11, 11), (12, 12),
                      (21, 21), (22, 22), (23, 23), (24, 24), (25, 25),
                      (26, 26)]],

    # Special Catalog-only shirts.

    # yellow hooded - Series 1
    'c_ss1': [25, 16, [(27, 27), ]],

    # yellow with palm tree - Series 1
    'c_ss2': [27, 18, [(27, 27), ]],

    # purple with stars - Series 2
    'c_ss3': [38, 27, [(27, 27), ]],

    # blue stripes (boys only) - Series 1
    'c_bss1': [26, 17, [(27, 27), ]],

    # orange (boys only) - Series 1
    'c_bss2': [28, 19, [(27, 27), ]],

    # lime green with stripe (boys only) - Series 2
    'c_bss3': [37, 26, [(27, 27), ]],

    # red kimono with checkerboard (boys only) - Series 2
    'c_bss4': [39, 28, [(27, 27), ]],

    # blue with yellow stripes (girls only) - Series 1
    'c_gss1': [23, 14, [(27, 27), ]],

    # pink and beige with flower (girls only) - Series 1
    'c_gss2': [24, 15, [(27, 27), ]],

    # Blue and gold with wavy stripes (girls only) - Series 2
    'c_gss3': [35, 24, [(27, 27), ]],

    # Blue and pink with bow (girls only) - Series 2
    'c_gss4': [36, 25, [(27, 27), ]],

    # Aqua kimono white stripe (girls only) - UNUSED
    'c_gss5': [40, 29, [(27, 27), ]],

    # Tie dye shirt (boys and girls) - Series 3
    'c_ss4': [45, 34, [(27, 27), ]],

    # light blue with blue and white stripe (boys only) - Series 3
    'c_ss5': [46, 35, [(27, 27), ]],

    # cowboy shirt 1-6 : Series 4
    'c_ss6': [52, 41, [(27, 27), ]],
    'c_ss7': [53, 42, [(27, 27), ]],
    'c_ss8': [54, 43, [(27, 27), ]],
    'c_ss9': [55, 44, [(27, 27), ]],
    'c_ss10': [56, 45, [(27, 27), ]],
    'c_ss11': [57, 46, [(27, 27), ]],

    # Special Holiday-themed shirts.

    # Halloween ghost
    'hw_ss1': [29, 20, [(27, 27), ]],
    # Halloween pumpkin
    'hw_ss2': [30, 21, [(27, 27), ]],

    'hw_ss3': [114, 101, [(27, 27)]],
    'hw_ss4': [115, 102, [(27, 27)]],
    'hw_ss5': [122, 109, [(27, 27)]],
    'hw_ss6': [123, 110, [(27, 27)]],
    'hw_ss7': [124, 111, [(27, 27)]],
    'hw_ss8': [125, 112, [(27, 27)]],
    'hw_ss9': [126, 113, [(27, 27)]],
    # Winter Holiday
    'wh_ss1': [31, 22, [(27, 27), ]],
    # Winter Holiday
    'wh_ss2': [32, 22, [(27, 27), ]],
    # Winter Holiday
    'wh_ss3': [33, 23, [(27, 27), ]],
    # Winter Holiday
    'wh_ss4': [34, 23, [(27, 27), ]],

    # Valentines day, pink with red hearts (girls)
    'vd_ss1': [41, 30, [(27, 27), ]],
    # Valentines day, red with white hearts
    'vd_ss2': [42, 31, [(27, 27), ]],
    # Valentines day, white with winged hearts (boys)
    'vd_ss3': [43, 32, [(27, 27), ]],
    # Valentines day, pink with red flamed heart
    'vd_ss4': [44, 33, [(27, 27), ]],
    # 2009 Valentines day, white with red cupid
    'vd_ss5': [69, 58, [(27, 27), ]],
    # 2009 Valentines day, blue with green and red hearts
    'vd_ss6': [70, 59, [(27, 27), ]],
    # 2010 Valentines day, red with white wings
    'vd_ss7': [96, 85, [(27, 27), ]],
    # St Pat's Day, four leaf clover shirt
    'sd_ss1': [47, 36, [(27, 27), ]],
    # St Pat's Day, pot o gold shirt
    'sd_ss2': [48, 37, [(27, 27), ]],
    'sd_ss3': [116, 103, [(27, 27)]],

    # T-Shirt Contest, Fishing Vest
    'tc_ss1': [49, 38, [(27, 27), ]],
    # T-Shirt Contest, Fish Bowl
    'tc_ss2': [50, 39, [(27, 27), ]],
    # T-Shirt Contest, Paw Print
    'tc_ss3': [51, 40, [(27, 27), ]],
    # T-Shirt Contest, Backpack
    'tc_ss4': [62, 51, [(27, 27), ]],
    # T-Shirt Contest, Lederhosen
    'tc_ss5': [63, 52, [(27, 27), ]],
    # T-Shirt Contest, Watermelon
    'tc_ss6': [64, 53, [(27, 27), ]],
    # T-Shirt Contest, Race Shirt
    'tc_ss7': [65, 54, [(27, 27), ]],

    # July 4th, Flag
    'j4_ss1': [58, 47, [(27, 27), ]],
    # July 4th, Fireworks
    'j4_ss2': [59, 48, [(27, 27), ]],

    # Catalog series 7, Green w/ yellow buttons
    'c_ss12': [60, 49, [(27, 27), ]],

    # Catalog series 7, Purple w/ big flower
    'c_ss13': [61, 50, [(27, 27), ]],

    # Pajama series
    'pj_ss1': [66, 55, [(27, 27), ]],  # Blue Banana Pajama shirt
    'pj_ss2': [67, 56, [(27, 27), ]],  # Red Horn Pajama shirt
    'pj_ss3': [68, 57, [(27, 27), ]],  # Purple Glasses Pajama shirt

    # Special Award Clothes
    'sa_ss1': [71, 60, [(27, 27), ]],
    'sa_ss2': [72, 61, [(27, 27), ]],
    'sa_ss3': [73, 62, [(27, 27), ]],
    'sa_ss4': [74, 63, [(27, 27), ]],
    'sa_ss5': [75, 64, [(27, 27), ]],
    'sa_ss6': [76, 65, [(27, 27), ]],
    'sa_ss7': [77, 66, [(27, 27), ]],
    'sa_ss8': [78, 67, [(27, 27), ]],
    'sa_ss9': [79, 68, [(27, 27), ]],
    'sa_ss10': [80, 69, [(27, 27), ]],
    'sa_ss11': [81, 70, [(27, 27), ]],
    'sa_ss12': [82, 71, [(27, 27), ]],
    'sa_ss13': [83, 72, [(27, 27), ]],
    'sa_ss14': [84, 73, [(27, 27), ]],
    'sa_ss15': [85, 74, [(27, 27), ]],
    'sa_ss16': [86, 75, [(27, 27), ]],
    'sa_ss17': [87, 76, [(27, 27), ]],
    'sa_ss18': [88, 77, [(27, 27), ]],
    'sa_ss19': [89, 78, [(27, 27), ]],
    'sa_ss20': [90, 79, [(27, 27), ]],
    'sa_ss21': [91, 80, [(27, 27), ]],
    'sa_ss22': [92, 81, [(27, 27), ]],
    'sa_ss23': [93, 82, [(27, 27), ]],
    'sa_ss24': [94, 83, [(27, 27), ]],
    'sa_ss25': [95, 84, [(27, 27), ]],
    'sa_ss26': [106, 93, [(27, 27), ]],  # Most Cogs Defeated Shirt
    'sa_ss27': [110, 97, [(27, 27)]],
    'sa_ss28': [111, 98, [(27, 27)]],
    'sa_ss29': [120, 107, [(27, 27)]],
    'sa_ss30': [121, 108, [(27, 27)]],
    'sa_ss31': [118, 105, [(27, 27)]],
    'sa_ss32': [127, 114, [(27, 27)]],
    'sa_ss33': [128, 115, [(27, 27)]],
    'sa_ss34': [129, 116, [(27, 27)]],
    'sa_ss35': [130, 117, [(27, 27)]],
    'sa_ss36': [131, 118, [(27, 27)]],
    'sa_ss37': [132, 119, [(27, 27)]],
    'sa_ss38': [133, 120, [(27, 27)]],
    'sa_ss39': [134, 121, [(27, 27)]],
    'sa_ss40': [135, 122, [(27, 27)]],
    'sa_ss41': [136, 123, [(27, 27)]],
    'sa_ss42': [137, 124, [(27, 27)]],
    'sa_ss43': [138, 125, [(27, 27)]],
    'sa_ss44': [139, 126, [(27, 27)]],
    'sa_ss45': [140, 127, [(27, 27)]],
    'sa_ss46': [141, 128, [(27, 27)]],
    'sa_ss47': [142, 129, [(27, 27)]],
    'sa_ss48': [143, 130, [(27, 27)]],
    'sa_ss49': [144, 116, [(27, 27)]],
    'sa_ss50': [145, 131, [(27, 27)]],
    'sa_ss51': [146, 133, [(27, 27)]],
    'sa_ss52': [147, 134, [(27, 27)]],
    'sa_ss53': [148, 135, [(27, 27)]],
    'sa_ss54': [149, 136, [(27, 27)]],
    'sa_ss55': [150, 137, [(27, 27)]],
    # Scientists
    'sc_1': [97, 86, [(27, 27), ]],
    'sc_2': [98, 86, [(27, 27), ]],
    'sc_3': [99, 86, [(27, 27), ]],

    # Silly Story Shirts
    'sil_1': [100, 87, [(27, 27), ]],  # Silly Mailbox Shirt
    'sil_2': [101, 88, [(27, 27), ]],  # Silly Trashcan Shirt
    'sil_3': [102, 89, [(27, 27), ]],  # Loony Labs Shirt
    'sil_4': [103, 90, [(27, 27), ]],  # Silly Hydrant Shirt
    'sil_5': [104, 91, [(27, 27), ]],  # Sillymeter Whistle Shirt
    'sil_6': [105, 92, [(27, 27), ]],  # Silly Cogbuster Shirt
    'sil_7': [107, 94, [(27, 27), ]],  # Victory Party Shirt 1
    'sil_8': [108, 95, [(27, 27), ]],  # Victory Party Shirt 2
    # name : [ shirtIdx, sleeveIdx, [(ShirtColorIdx, sleeveColorIdx), ... ]]

    'emb_us1': [103, 90, [(27, 27)]],
    'emb_us2': [100, 87, [(27, 27)]],
    'emb_us3': [101, 88, [(27, 27)]],
    'sb_1': [109, 96, [(27, 27)]],
    'jb_1': [112, 99, [(27, 27)]],
    'jb_2': [113, 100, [(27, 27)]],
    'ugcms': [117, 104, [(27, 27)]],
    'lb_1': [119, 106, [(27, 27)]]
}
BottomStyles = {
    # name : [ bottomIdx, [bottomColorIdx, ...]]
    # -------------------------------------------------------------------------
    # Boy styles (shorts)
    # -------------------------------------------------------------------------
    # plain w/ pockets
    'bbs1': [5, [0, 1, 2, 4, 6, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19,
                 20]],
    # belt
    'bbs2': [79, [0, 1, 2, 4, 6, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19,
                  20]],
    # cargo
    'bbs3': [80, [0, 1, 2, 4, 6, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19,
                  20]],
    # hawaiian
    'bbs4': [81, [0, 1, 2, 4, 6, 8, 9, 11, 12, 13, 15, 16, 17, 18, 19, 20,
                  27]],
    # side stripes (special)
    'bbs5': [82, [0, 1, 2, 4, 6, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19,
                  20]],
    # soccer shorts
    'bbs6': [83, [0, 1, 2, 4, 6, 9, 10, 11, 12, 14, 15, 16, 17, 18, 19, 20,
                  27]],
    # side flames (special)
    'bbs7': [84, [0, 1, 2, 4, 6, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18,
                  20, 27]],
    # denim
    'bbs8': [9, [0, 1, 2, 4, 6, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19,
                 20, 27]],
    # Valentines shorts
    'vd_bs1': [85, [27, ]],
    # Green with red heart
    'vd_bs2': [86, [27, ]],
    # Blue denim with green and red heart
    'vd_bs3': [87, [27, ]],

    # Catalog only shorts
    # Orange with blue side stripes
    'c_bs1': [88, [27, ]],

    # Blue with gold cuff stripes
    'c_bs2': [89, [27, ]],

    # Green stripes - series 7
    'c_bs5': [90, [27, ]],

    # St. Pats leprechaun shorts
    'sd_bs1': [15, [27, ]],
    'sd_bs2': [49, [27]],

    # Pajama shorts
    'pj_bs1': [20, [27, ]],  # Blue Banana Pajama pants
    'pj_bs2': [21, [27, ]],  # Red Horn Pajama pants
    'pj_bs3': [22, [27, ]],  # Purple Glasses Pajama pants

    # Winter Holiday Shorts
    'wh_bs1': [91, [27, ]],  # Winter Holiday Shorts Style 1
    'wh_bs2': [92, [27, ]],  # Winter Holiday Shorts Style 2
    'wh_bs3': [93, [27, ]],  # Winter Holiday Shorts Style 3
    'wh_bs4': [94, [27, ]],  # Winter Holiday Shorts Style 4

    # Halloween Holiday Shorts
    'hw_bs1': [54, [27]],
    'hw_bs2': [55, [27]],
    'hw_bs5': [56, [27]],
    'hw_bs6': [57, [27]],
    'hw_bs7': [58, [27]],

    # -------------------------------------------------------------------------
    # Girl styles (shorts and skirts)
    # -------------------------------------------------------------------------
    # skirts
    # -------------------------------------------------------------------------
    # solid
    'gsk1': [0, [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 11, 12, 21, 22, 23, 24, 25,
                 26, 27]],
    # polka dots (special)
    'gsk2': [1, [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 11, 12, 21, 22, 23, 24, 25,
                 26]],
    # vertical stripes
    'gsk3': [2, [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 11, 12, 21, 22, 23, 24, 25,
                 26]],
    # horizontal stripe
    'gsk4': [3, [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 11, 12, 21, 22, 23, 24, 25,
                 26]],
    # flower print
    'gsk5': [4, [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 11, 12, 21, 22, 23, 24, 25,
                 26]],
    # 2 pockets (special)
    'gsk6': [7, [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 11, 12, 21, 22, 23, 24, 25,
                 26, 27]],
    # denim
    'gsk7': [8, [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 11, 12, 21, 22, 23, 24, 25,
                 26, 27]],

    # shorts
    # -------------------------------------------------------------------------
    # plain w/ pockets
    'gsh1': [5, [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 11, 12, 21, 22, 23, 24, 25,
                 26, 27]],
    # flower
    'gsh2': [6, [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 11, 12, 21, 22, 23, 24, 25,
                 26, 27]],
    # denim
    'gsh3': [9, [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 11, 12, 21, 22, 23, 24, 25,
                 26, 27]],

    # Special catalog-only skirts and shorts.

    # blue skirt with tan border and button
    'c_gsk1': [10, [27, ]],

    # purple skirt with pink and ribbon
    'c_gsk2': [11, [27, ]],

    # teal skirt with yellow and star
    'c_gsk3': [12, [27, ]],

    # Valentines skirt (note, do not name with gsk, otherwise NPC might randomly get this skirt)
    # red skirt with hearts
    'vd_gs1': [13, [27, ]],
    # Pink flair skirt with polka hearts
    'vd_gs2': [27, [27, ]],
    # Blue denim skirt with green and red heart
    'vd_gs3': [28, [27, ]],

    # rainbow skirt - Series 3
    'c_gsk4': [14, [27, ]],

    # St. Pats day shorts
    'sd_gs1': [15, [27, ]],
    'sd_gs2': [48, [27]],

    # Western skirts
    'c_gsk5': [16, [27, ]],
    'c_gsk6': [17, [27, ]],

    # Western shorts
    'c_bs3': [12, [27, ]],
    'c_bs4': [13, [27, ]],

    # July 4th shorts
    'j4_bs1': [14, [27, ]],

    # July 4th Skirt
    'j4_gs1': [18, [27, ]],

    # Blue with flower - series 7
    'c_gsk7': [19, [27, ]],

    # pajama shorts
    'pj_gs1': [20, [27, ]],  # Blue Banana Pajama pants
    'pj_gs2': [21, [27, ]],  # Red Horn Pajama pants
    'pj_gs3': [22, [27, ]],  # Purple Glasses Pajama pants

    # Winter Holiday Skirts
    'wh_gsk1': [23, [27, ]],  # Winter Holiday Skirt Style 1
    'wh_gsk2': [24, [27, ]],  # Winter Holiday Skirt Style 2
    'wh_gsk3': [25, [27, ]],  # Winter Holiday Skirt Style 3
    'wh_gsk4': [26, [27, ]],  # Winter Holiday Skirt Style 4

    # Special award clothes
    'sa_bs1': [25, [27, ]],
    'sa_bs2': [26, [27, ]],
    'sa_bs3': [27, [27, ]],
    'sa_bs4': [28, [27, ]],
    'sa_bs5': [29, [27, ]],
    'sa_bs6': [30, [27, ]],
    'sa_bs7': [31, [27, ]],
    'sa_bs8': [32, [27, ]],
    'sa_bs9': [33, [27, ]],
    'sa_bs10': [34, [27, ]],
    'sa_bs11': [35, [27, ]],
    'sa_bs12': [36, [27, ]],
    'sa_bs13': [41, [27]],
    'sa_bs14': [46, [27]],
    'sa_bs15': [45, [27]],
    'sa_bs16': [52, [27]],
    'sa_bs17': [53, [27]],
    'sa_bs18': [54, [27]],
    'sa_bs19': [55, [27]],
    'sa_bs20': [56, [27]],
    'sa_bs21': [57, [27]],
    # Special award clothes
    'sa_gs1': [29, [27, ]],
    'sa_gs2': [30, [27, ]],
    'sa_gs3': [31, [27, ]],
    'sa_gs4': [32, [27, ]],
    'sa_gs5': [33, [27, ]],
    'sa_gs6': [34, [27, ]],
    'sa_gs7': [35, [27, ]],
    'sa_gs8': [36, [27, ]],
    'sa_gs9': [37, [27, ]],
    'sa_gs10': [38, [27, ]],
    'sa_gs11': [39, [27, ]],
    'sa_gs12': [40, [27, ]],
    'sa_gs13': [45, [27]],
    'sa_gs14': [50, [27]],
    'sa_gs15': [49, [27]],
    'sa_gs16': [57, [27]],
    'sa_gs17': [58, [27]],
    'sa_gs18': [59, [27]],
    'sa_gs19': [60, [27]],
    'sa_gs20': [61, [27]],
    'sa_gs21': [62, [27]],
    # Scientists
    'sc_bs1': [37, [27, ]],
    'sc_bs2': [38, [27, ]],
    'sc_bs3': [39, [27, ]],

    'sc_gs1': [41, [27, ]],
    'sc_gs2': [42, [27, ]],
    'sc_gs3': [43, [27, ]],

    'sil_bs1': [40, [27, ]],  # Silly Cogbuster Shorts
    'sil_gs1': [44, [27, ]],  # Silly Cogbuster Shorts
    'hw_bs3': [42, [27]],
    'hw_gs3': [46, [27]],
    'hw_bs4': [43, [27]],
    'hw_gs4': [47, [27]],
    'hw_gs1': [51, [27]],
    'hw_gs2': [52, [27]],
    'hw_gs5': [54, [27]],
    'hw_gs6': [55, [27]],
    'hw_gs7': [56, [27]],
    'hw_gsk1': [53, [27]]
}
MAKE_A_TOON = 1
TAMMY_TAILOR = 2004
LONGJOHN_LEROY = 1007
TAILOR_HARMONY = 4008
BONNIE_BLOSSOM = 5007
WARREN_BUNDLES = 3008
WORNOUT_WAYLON = 9010
TailorCollections = {
    # TailorId: [ [ Shirts ], [ Bottoms ] ]
    MAKE_A_TOON : [ ['bss1', 'bss2', 'gss1', 'gss2'],
                    ['bbs1', 'bbs2', 'gsk1', 'gsh1'] ],
    TAMMY_TAILOR : [ ['bss1', 'bss2', 'gss1', 'gss2'],
                        ['bbs1', 'bbs2', 'gsk1', 'gsh1'] ],
    LONGJOHN_LEROY : [ ['bss3', 'bss4', 'bss14', 'gss3', 'gss4', 'gss14'],
                        ['bbs3', 'bbs4', 'gsk2', 'gsh2'] ],
    TAILOR_HARMONY : [ ['bss5', 'bss6', 'bss10', 'gss5', 'gss6', 'gss9'],
                        ['bbs5', 'gsk3', 'gsh3'] ],
    BONNIE_BLOSSOM : [ ['bss7', 'bss8', 'bss12', 'gss8', 'gss10', 'gss12'],
                        ['bbs6', 'gsk4', 'gsk5'] ],
    WARREN_BUNDLES : [ ['bss9','bss13', 'gss7', 'gss11'],
                        ['bbs7', 'gsk6'] ],
    WORNOUT_WAYLON : [ ['bss11', 'bss15', 'gss13', 'gss15'],
                        ['bbs8', 'gsk7'] ],
}
SHIRTS = 0
BOTTOMS = 1


MakeAToonShirts = []
MakeAToonBottoms = []
for style in TailorCollections[MAKE_A_TOON][SHIRTS]:
    index = ShirtStyles[style][0]
    MakeAToonShirts.append(index)
for style in TailorCollections[MAKE_A_TOON][BOTTOMS]:
    index = BottomStyles[style][0]
    MakeAToonBottoms.append(index)


class ClothingPiece(NamedTuple):
    texture: str
    fallbackTexture: str
    color: VBase4


def _entryOrDefault(entries, index):
    try:
        return entries[index]
    except (IndexError, TypeError):
        return entries[0]


def getClothingTorso(torso, bottomIndex):
    """Match a clothed torso to the selected bottom for a local outfit edit."""
    _, bottomType = _entryOrDefault(Bottoms, bottomIndex)
    if torso[1] == 's' and bottomType == SKIRT:
        return torso[0] + 'd'
    if torso[1] == 'd' and bottomType == SHORTS:
        return torso[0] + 's'
    return torso


def getOutfit(style):
    """Resolve shirt, sleeves, and bottom from the current DNA indices."""
    shirt = ClothingPiece(
        _entryOrDefault(Shirts, style.topTex),
        Shirts[0],
        _entryOrDefault(ClothesColors, style.topTexColor),
    )
    sleeves = ClothingPiece(
        _entryOrDefault(Sleeves, style.sleeveTex),
        Sleeves[0],
        _entryOrDefault(ClothesColors, style.sleeveTexColor),
    )
    bottom = ClothingPiece(
        _entryOrDefault(Bottoms, style.botTex)[0],
        Bottoms[0][0],
        _entryOrDefault(ClothesColors, style.botTexColor),
    )
    return shirt, sleeves, bottom
