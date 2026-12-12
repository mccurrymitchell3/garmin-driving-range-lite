#!/bin/sh
set -eu
exec sh "$(dirname -- "$0")/export-common.sh" prod "$@"
