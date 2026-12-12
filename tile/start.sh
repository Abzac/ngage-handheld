#!/bin/sh
kit=/mnt/mmc/N-Gage/Menu
trap 'exit 143' TERM HUP
"$kit/menu.bin"
rc=$?
if [ "$rc" -ne 0 ]; then
    printf '%s\n' "$rc" > /tmp/ngage-menu.use-stock
    exec /mnt/vendor/bin/muos1.bin
fi
if [ -s /tmp/.next ] && LC_ALL=C grep -Fq '/mnt/mmc/Roms/N-Gage/' /tmp/.next; then
    /usr/bin/python3 "$kit/route.py" || exit 1
fi
exit 0
