#!/bin/sh
kit=/mnt/mmc/N-Gage-Menu
trap 'exit 143' TERM HUP
if grep -qxF 'Stock Menu refresh' "$kit/enabled.flag"; then
    menu=stock-menu.bin
    shortcuts=show
else
    menu=menu.bin
    shortcuts=hide
fi
if ! /usr/bin/python3 -B "$kit/shortcuts.py" "$shortcuts"; then
    touch /tmp/ngage-menu.use-stock
    /usr/bin/python3 "$kit/shortcuts.py" show
    exec /mnt/vendor/bin/muos1.bin
fi
"$kit/$menu"
rc=$?
if [ "$rc" -ne 0 ]; then
    printf '%s\n' "$rc" > /tmp/ngage-menu.use-stock
    /usr/bin/python3 "$kit/shortcuts.py" show
    exec /mnt/vendor/bin/muos1.bin
fi

if [ "$menu" = menu.bin ] && [ -s /tmp/.next ] && LC_ALL=C grep -Fq '/mnt/mmc/Roms/N-Gage/' /tmp/.next; then
    /usr/bin/python3 "$kit/route.py" || exit 1
fi
exit 0
