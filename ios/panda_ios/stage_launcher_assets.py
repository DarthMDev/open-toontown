"""Stage supplied launcher artwork/movie without committing game assets."""
import os
from pathlib import Path
import shutil


def stage():
    repo = Path(__file__).resolve().parents[2]
    source = Path(os.environ.get('LAUNCHER_RESOURCES_DIR', str(repo.parent / 'toontown-anywhere-launcher/ui/assets')))
    output = Path(__file__).parent / 'ui_bundled/launcher'
    wanted = {'images': ('750x500_bg.png', 'PLAYU.png', 'PLAYD.png', 'FORGOTU.png', 'FORGOTD.png'),
              'video': ('installer_movie.mp4',)}
    for folder, names in wanted.items():
        for name in names:
            src = source / folder / name
            if not src.exists():
                src = source / name
            if not src.is_file():
                raise RuntimeError('Missing launcher asset: %s (set LAUNCHER_RESOURCES_DIR)' % name)
            dest = output / folder / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dest)
    print('Staged launcher skin and native install movie')


if __name__ == '__main__':
    stage()
