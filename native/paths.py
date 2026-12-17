"""Cross-platform path resolution for the native desktop client."""

import os
import sys

from . import APP_NAME


def is_compiled():
    """Return True when running inside a Nuitka/PyInstaller frozen binary."""
    return bool(
        getattr(sys, 'frozen', False)
        or '__compiled__' in globals()
        or hasattr(sys, '__nuitka_binary_dir')
    )


def get_bundle_dir():
    """Return the executable directory when compiled, or the repo root when running from source."""
    if hasattr(sys, '__nuitka_binary_dir'):
        return os.path.abspath(getattr(sys, '__nuitka_binary_dir'))
    if getattr(sys, 'frozen', False) or '__compiled__' in globals():
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def get_user_data_dir(override=None, create=True):
    """Return the writable per-user data directory for settings, logs, and screenshots."""
    path = override or os.environ.get('OT_USER_DATA_DIR')
    if not path:
        if sys.platform == 'win32':
            base = os.environ.get('APPDATA') or os.path.expanduser('~/AppData/Roaming')
        elif sys.platform == 'darwin':
            base = os.path.expanduser('~/Library/Application Support')
        else:
            base = os.environ.get('XDG_DATA_HOME') or os.path.expanduser('~/.local/share')
        path = os.path.join(base, APP_NAME)
    path = os.path.abspath(os.path.expanduser(path))
    if create:
        os.makedirs(path, exist_ok=True)
    return path


def get_etc_dir(override=None):
    """Locate the directory containing Configrc.prc and DC schema files."""
    candidates = []
    if override:
        candidates.append(override)
    env_etc = os.environ.get('OT_ETC_DIR')
    if env_etc:
        candidates.append(env_etc)
    bundle_dir = get_bundle_dir()
    candidates.extend([
        os.path.join(bundle_dir, 'etc'),
        os.path.join(os.getcwd(), 'etc'),
        os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'etc'),
    ])
    for candidate in candidates:
        if candidate and os.path.isfile(os.path.join(candidate, 'Configrc.prc')):
            return os.path.abspath(candidate)
    return os.path.abspath(candidates[0])


def get_resources_dir(override=None):
    """Locate the extracted Toontown resources directory (phase_* and models)."""
    candidates = []
    if override:
        candidates.append(override)
    env_res = os.environ.get('OT_RESOURCES_DIR')
    if env_res:
        candidates.append(env_res)
    bundle_dir = get_bundle_dir()
    user_dir = get_user_data_dir(create=False)
    candidates.extend([
        os.path.join(bundle_dir, 'resources'),
        os.path.join(os.getcwd(), 'resources'),
        os.path.join(user_dir, 'resources'),
    ])
    for candidate in candidates:
        if candidate and os.path.isdir(candidate):
            return os.path.abspath(candidate)
    return os.path.abspath(candidates[0])
