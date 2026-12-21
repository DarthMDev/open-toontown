#!/bin/sh
cd ..

export LOGIN_TOKEN=dev

python3.11 -m native.main --resources resources
