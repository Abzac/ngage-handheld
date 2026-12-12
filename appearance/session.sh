#!/bin/sh
# Build a fresh isolated RetroArch configuration from the latest private display choice.
set -eu
cd /mnt/mmc/N-Gage-PoC
test -f .ngvm-test
ui="$PWD/appearance"
state="$ui/session.cfg"
overlay="$ui/frames/Neutral.cfg"
enabled=true
shader=true
get_value() {
    awk -F '"' -v key="$1" '$1 == key " = " { print $2; exit }' "$state"
}
if test -s "$state"; then
    last=$(get_value input_overlay)
    # This firmware shortens paths below / to ~/ when it saves a config.
    case "$last" in '~'/mnt/*) last=${last#?};; esac
    case "$last" in "$ui/frames/Neutral.cfg"|"$ui/frames/QD-Silver.cfg"|"$ui/frames/QD-Copper.cfg"|"$ui/frames/Classic.cfg") overlay="$last";; esac
    case "$(get_value input_overlay_enable)" in false) enabled=false;; esac
    case "$(get_value video_shader_enable)" in false) shader=false;; esac
fi
{
    awk '$1 != "config_save_on_exit" && $1 != "video_shader_dir" && $1 != "overlay_directory" &&
         $1 != "input_overlay" && $1 != "input_overlay_enable" && $1 != "video_shader_enable" {print}'          test.cfg cards-exit.cfg "$ui/visual.cfg"
    printf 'config_save_on_exit = "true"\n'
    [ -s "$overlay" ] || enabled=false
    printf 'overlay_directory = "%s/frames"\ninput_overlay = "%s"\ninput_overlay_enable = "%s"\n' "$ui" "$overlay" "$enabled"
    printf 'video_shader_dir = "%s/shaders"\nvideo_shader_enable = "%s"\n' "$ui" "$shader"
    printf 'custom_viewport_x = "144"\ncustom_viewport_y = "32"\ncustom_viewport_width = "352"\ncustom_viewport_height = "416"\n'
} >"$state.new"
mv "$state.new" "$state"
if [ "$shader" = true ]; then
    preset="$ui/shaders/N-Gage-Soft.glslp"
    # Keep the saved core's softness but always render in one pass, directly
    # to the 2x viewport. A saved intermediate pass scale is unnecessary.
    for stored in "$PWD/home/NGVM/NGVM.glslp" "$ui/shaders/presets/NGVM/NGVM.glslp" "$PWD/home/retroarch/config/NGVM/NGVM.glslp"; do
        [ -r "$stored" ] || continue
        value=$(awk -F '=' '$1 ~ /^[[:space:]]*NGAGE_SOFTNESS[[:space:]]*$/ {
            v=$2; gsub(/[[:space:]"]/, "", v)
            if (v ~ /^[0-9]+([.][0-9]+)?$/ && v+0 <= 100) print v+0
            exit
        }' "$stored")
        if [ -n "$value" ]; then
            preset="$ui/shaders/N-Gage-Session.glslp"
            { cat "$ui/shaders/N-Gage-Soft.glslp"; printf 'NGAGE_SOFTNESS = "%s"\n' "$value"; } >"$preset.new"
            mv "$preset.new" "$preset"
        fi
        break
    done
    printf '%s\n' "$preset"
fi
