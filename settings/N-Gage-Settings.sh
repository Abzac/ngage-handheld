#!/bin/sh
set -eu
cd /mnt/mmc/N-Gage-PoC
test -f .ngvm-test
exec python3 -u settings/menu.py >logs/settings-app.log 2>&1
