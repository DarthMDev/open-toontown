"""Settings the person running the server can change without a rebuild.

They live in one small file, gameconfig.json, in the server's data folder (/ot/data/gameconfig.json), for example
{"gag_xp_boost": 4}. The server looks at the file again whenever it changes (checked every few seconds), so a new value reaches the
next battle. The browser game gets the same file from the web server (/gameconfig.json) when the page starts the game, so players
pick up a change the next time they load the page. Anything missing falls back to the default written in the code.

The web server serves this file to everyone, so keep secrets out of it.
"""
import json
import os
import sys
import time

DEFAULT_FILE = '/ot/data/gameconfig.json'
LOCAL_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                          'data', 'gameconfig.json')
RECHECK_SECONDS = 5.0

_server = {'checked': 0.0, 'mtime': None, 'data': {}}
_browser = {'data': None}
_env = {'raw': None, 'data': None}


def resetCache():
    _server['checked'] = 0.0
    _server['mtime'] = None
    _server['data'] = {}
    _browser['data'] = None
    _env['raw'] = None
    _env['data'] = None


def _isNumber(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _configPath():
    envPath = os.environ.get('OT_GAMECONFIG_FILE')
    if envPath:
        return envPath
    if os.path.exists(DEFAULT_FILE):
        return DEFAULT_FILE
    return LOCAL_FILE


def _serverData():
    now = time.time()
    if now - _server['checked'] < RECHECK_SECONDS:
        return _server['data']
    _server['checked'] = now
    path = _configPath()
    try:
        mtime = os.stat(path).st_mtime
    except OSError:
        _server['mtime'] = None
        _server['data'] = {}                  # no file: every setting is back to its default
        return _server['data']
    key = (path, mtime)
    if key != _server['mtime']:
        try:
            with open(path) as f:
                data = json.load(f)
            _server['data'] = data if isinstance(data, dict) else {}
            _server['mtime'] = key
        except (OSError, ValueError):
            pass                              # half-written or invalid: keep the last good settings
    return _server['data']


def _browserData():
    if _browser['data'] is None:
        try:
            import platform
            text = str(platform.window.ttr.gameConfig or '')     # the page fetched gameconfig.json before it started the game
        except Exception:
            text = os.environ.get('OT_GAMECONFIG') or ''
        try:
            data = json.loads(text or '{}')
        except ValueError:
            data = {}
        _browser['data'] = data if isinstance(data, dict) else {}
    return _browser['data']


def _envData():
    if os.environ.get('OT_NATIVE_CLIENT') != '1':
        return None
    raw = os.environ.get('OT_GAMECONFIG')
    if not raw:
        return None
    if raw != _env['raw']:
        try:
            data = json.loads(raw)
            _env['data'] = data if isinstance(data, dict) else {}
        except ValueError:
            _env['data'] = {}
        _env['raw'] = raw
    return _env['data']


def get(key, default):
    """The setting called key, or default when it is missing or is not a sensible value (a number must be 0 or more)."""
    if sys.platform == 'emscripten':
        data = _browserData()
    else:
        envData = _envData()
        data = envData if envData is not None else _serverData()
    value = data.get(key)
    if _isNumber(default):
        return value if _isNumber(value) and value >= 0 else default
    return default if value is None else value
