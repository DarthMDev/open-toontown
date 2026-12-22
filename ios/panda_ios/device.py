"""Persistent iOS Device-tab settings and queued requests to the UIKit shell."""
import json
from pathlib import Path

CHOICES = {
    'picture_quality': ('2', '1.5', '1', '0.75'),
    'texture_quality': ('auto', 'hd', 'standard'),
    'smooth_edges': ('1', '0'), 'fps': ('1', '0'),
    'mix_others': ('0', '1'), 'touch_ui': ('auto', 'show', 'hide'),
    'toon_talk_text_size': ('75', '100', '125', '150', '175', '200'),
    'cog_level_font_size': ('100', '125', '150', '175', '200'),
}
DEFAULTS = dict(texture_quality='auto', picture_quality='2', smooth_edges='1', fps='1', mix_others='0',
                touch_ui='auto', stick_sensitivity='100', volume='100',
                toon_talk_text_size='100', cog_level_font_size='100')


class IOSDeviceSettings:
    def __init__(self, path, initial=None):
        self.path = Path(path)
        self.values = dict(DEFAULTS)
        self.pending = []
        self.base = None
        self.texture_status = "Applied at the next game start."
        try:
            saved = json.loads(self.path.read_text())
            if isinstance(saved, dict):
                self.values.update({k: str(v) for k, v in saved.items() if k in DEFAULTS})
        except (OSError, ValueError):
            pass
        for key, value in (initial or {}).items():
            self.set_native(key, value)

    def rows(self):
        spec = json.loads((Path(__file__).parent / 'tta_native/settings-spec.json').read_text())
        rows = []
        for section in spec['sections']:
            for row in section['rows']:
                if row['id'] not in DEFAULTS:
                    continue
                item = dict(row, section=section['title'], type=row.get('type', 'choice'),
                            restart=row.get('restart_note', ''))
                if row["id"] == "texture_quality":
                    item["hint"] = self.texture_status
                rows.append(item)
        return rows

    def get(self, key):
        return self.values.get(key, '')

    def set_native(self, key, value):
        if key not in DEFAULTS:
            return
        value = str(value)
        if key in CHOICES and value not in CHOICES[key]:
            return
        if key in ('volume', 'stick_sensitivity'):
            try:
                lo, hi = (0, 100) if key == 'volume' else (50, 160)
                value = str(max(lo, min(hi, round(float(value)))))
            except (ValueError, OverflowError):
                return
        self.values[key] = value
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix('.tmp')
        tmp.write_text(json.dumps(self.values))
        tmp.replace(self.path)
        if self.base is not None:
            self._apply(key)

    def set(self, key, value):
        self.set_native(key, value)
        if key in DEFAULTS:
            self.pending.append([key, self.get(key)])

    def attachBase(self, base):
        self.base = base
        for key in ('fps', 'volume', 'toon_talk_text_size', 'cog_level_font_size'):
            self._apply(key)

    def _apply(self, key):
        if key == 'fps':
            self.base.setFrameRateMeter(self.get(key) == '1')
        elif key == 'volume':
            for manager in [getattr(self.base, 'musicManager', None), *getattr(self.base, 'sfxManagerList', [])]:
                if manager is not None:
                    manager.setVolume(float(self.get(key)) / 100)
        elif key in ('toon_talk_text_size', 'cog_level_font_size'):
            self.base._updateTextSizes()

    def open(self, what):
        self.pending.append(['open', what])

    def restart(self):
        self.pending.append(['restart', ''])

    def requests(self):
        result, self.pending = self.pending, []
        return json.dumps(result)
