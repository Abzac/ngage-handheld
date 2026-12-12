#!/bin/sh
set -eu
card=$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)
setup="$card/N-Gage Setup"
[ -f "$setup/wizard.py" ] || setup="/mnt/mmc/N-Gage Setup"
export NGAGE_SETUP_DIR="$setup"
runtime=/mnt/mmc/N-Gage-PoC
export NGAGE_APP_NAME="N-Gage Menu"
cd "$setup"
if [ ! -f "$runtime/.ngvm-test" ] || [ ! -f "$setup/.setup-prompt-seen" ]; then
    python3 -B "$setup/wizard.py" first >"$setup/setup.log" 2>&1
fi
[ -f "$runtime/.ngvm-test" ] || exit 0
exec python3 -B "$runtime/settings/game_display.py" /usr/bin/python3 -B "$setup/library.py" >"$setup/menu.log" 2>&1
