#!/usr/bin/env bash
#
# Builds the TinyBüro Android app from the top of the repository, so the same
# command works here as in the other QDVC apps:
#
#   scripts/build-app.sh --install --java-home ~/android-studio/jbr
#
# The Android project lives in android/; this passes every option on to
# android/scripts/build-app.sh (see its --help).
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
exec "$HERE/../android/scripts/build-app.sh" "$@"
