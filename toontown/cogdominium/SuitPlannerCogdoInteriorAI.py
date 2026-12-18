from toontown.building.SuitPlannerInteriorAI import SuitPlannerInteriorAI

class SuitPlannerCogdoInteriorAI(SuitPlannerInteriorAI):

    def __init__(self, cogdoLayout, bldgLevel, bldgTrack, zone):
        self._cogdoLayout = cogdoLayout
        SuitPlannerInteriorAI.__init__(self, self._cogdoLayout.getNumGameFloors(), bldgLevel, bldgTrack, zone, respectInvasions = 0)

    def _genSuitInfos(self, numFloors, bldgLevel, bldgTrack):
        SuitPlannerInteriorAI._genSuitInfos(self, self._cogdoLayout.getNumFloors(), bldgLevel, bldgTrack)
        if bldgTrack == 'm' and self.suitInfos:
            active = self.suitInfos[-1].get('activeSuits', [])
            if active:
                boss = max(active, key=lambda d: d['level'])
                boss['type'] = 6
                boss['level'] = max(6, min(10, boss['level']))
