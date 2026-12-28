#!/usr/bin/env bash
#
# Builds a TinyBüro app from the top of the repository. Each app has its own
# script, which works the same as in the other QDVC apps when run from its
# own folder:
#
#   android/scripts/build-app.sh --install --java-home ~/android-studio/jbr
#   macos/scripts/build-app.sh --install
#
# From here, name the platform first:
#
#   scripts/build-app.sh android --install --java-home ~/android-studio/jbr
#   scripts/build-app.sh mac --install
#
# Without a platform, the options go to the Android script (as before the
# Mac app existed).
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

case "${1:-}" in
    mac|macos)
        shift
        exec "$HERE/../macos/scripts/build-app.sh" "$@" ;;
    android)
        shift
        exec "$HERE/../android/scripts/build-app.sh" "$@" ;;
    -h|--help)
        sed -n '2,17p' "$0"
        exit 0 ;;
    *)
        echo "==> Building the Android app (use 'scripts/build-app.sh mac …' for the Mac app)"
        exec "$HERE/../android/scripts/build-app.sh" "$@" ;;
esac
