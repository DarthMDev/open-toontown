"""Stage the current website's exact UI assets and edited install movie."""
import hashlib
import os
from pathlib import Path
import shutil
import urllib.request

WEBSITE_REVISION = 'c93e60b4e792410f33b06a84a2548c73cfb64231'
ASSETS = {
    'tta-install-movie.mp4': 'e6ab3db73a8f294d8ef02b0490fe75d6e696470226654a033e701b4ad012abc5',
    'tta-login-bg.jpg': '2c982a3b9f44511debadb289519eecc1bf032e97a57dbfa8e293fb277a955206',
    'tta-play-U.png': '417d66bc43a8c1ff12688e1315bf9bab8d12af5b4488da1d178aae4111919ce5',
    'tta-play-R.png': '3cea042ea0e0eb6a9477ff1149f3b3485aec2513b1c25c7e0a48fda0881f55ec',
    'tta-play-D.png': '170797cb2d2c3339d38021e8abe1cc7bd70df2d1236246a1517aa9209ed81fe8',
    'tta-play-g.png': 'ac1fad17f4083ba4c14e1b3bddf840b7b4ce46c0da43a465be6fe71331f9602c',
    'news.json': 'f77d88710febe1c83f2ccc1a122a2cb7a89a83dd422ea878e8db0306f84886aa',
}


def stage():
    output = Path(__file__).parent / 'ui_bundled/website'
    output.mkdir(parents=True, exist_ok=True)
    supplied = os.environ.get('IOS_WEBSITE_ASSETS_DIR')
    for name, digest in ASSETS.items():
        dest = output / name
        if not dest.is_file() or hashlib.sha256(dest.read_bytes()).hexdigest() != digest:
            part = dest.with_suffix(dest.suffix + '.part')
            if supplied:
                shutil.copyfile(Path(supplied) / name, part)
            else:
                url = 'https://raw.githubusercontent.com/lPuffyy/toontown-anywhere/%s/web/%s' % (WEBSITE_REVISION, name)
                with urllib.request.urlopen(url, timeout=60) as src, part.open('wb') as out:
                    shutil.copyfileobj(src, out)
            if hashlib.sha256(part.read_bytes()).hexdigest() != digest:
                part.unlink()
                raise RuntimeError('Website asset checksum mismatch: ' + name)
            part.replace(dest)
    print('Verified website login assets and edited install movie at ' + WEBSITE_REVISION)


if __name__ == '__main__':
    stage()
