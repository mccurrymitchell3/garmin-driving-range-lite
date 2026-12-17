#!/bin/sh
set -eu

# Shared store export implementation; use export.sh or export-beta.sh.
case "${1:-}" in
  prod) jungle=monkey.jungle ;;
  beta) jungle=monkey-beta.jungle ;;
  *) echo "Usage: $0 prod|beta" >&2; exit 2 ;;
esac
variant=$1
if [ "$#" -ne 1 ]; then
  echo "Unexpected arguments" >&2
  exit 2
fi
cd "$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
command -v python3 >/dev/null 2>&1 || { echo "Export failed: Python 3 is required for build validation." >&2; exit 1; }
python3 -m tests.build_config.validate --variant "$variant" --jungle "$jungle"
SDK="${CONNECTIQ_SDK:-$HOME/Library/Application Support/Garmin/ConnectIQ/Sdks/connectiq-sdk-mac-9.2.0-2026-06-09-92a1605b2}"
KEY="${GARMIN_DEVELOPER_KEY:-developer_key}"
fail() { echo "Export failed: $*" >&2; exit 1; }
[ -r "$SDK/bin/monkeybrains.jar" ] || fail "Set CONNECTIQ_SDK to a valid SDK directory."
[ -f "$KEY" ] && [ -r "$KEY" ] || fail "Set GARMIN_DEVELOPER_KEY to your existing signing key."
[ -r "$jungle" ] || fail "Missing $jungle."
[ -r VERSION ] || fail "Missing VERSION."
version=$(cat VERSION)
case "$version" in
  ''|*[!0-9A-Za-z.-]*) fail "Invalid VERSION." ;;
esac
if [ -z "${JAVA_HOME:-}" ]; then
  JAVA_HOME=$(/usr/libexec/java_home -v 17) || fail "JDK 17 not found."
fi
export JAVA_HOME
[ -x "$JAVA_HOME/bin/java" ] || fail "Invalid JAVA_HOME."
mkdir -p exports
stamp=$(date +%Y%m%d-%H%M%S)
output="exports/driving-range-lite-v$version-$variant-$stamp.iq"
# Compile in a private temporary directory on the same filesystem.
work=$(mktemp -d exports/.export.XXXXXXXX)
trap 'rm -rf "$work"' EXIT
trap 'exit 1' HUP INT TERM
echo "Exporting $variant using $jungle (v$version)"
"$JAVA_HOME/bin/java" \
  -Xms128m \
  -Djava.awt.headless=true \
  -Dfile.encoding=UTF-8 \
  -classpath "$SDK/bin/monkeybrains.jar" \
  com.garmin.monkeybrains.Monkeybrains \
  -e -f "$jungle" -o "$work/package.iq" -y "$KEY"
[ -s "$work/package.iq" ] || fail "Compiler produced no package."
# Atomic publication without overwriting an existing timestamped export.
ln "$work/package.iq" "$output" || fail "Cannot publish package (filename may already exist)."
printf 'Export complete: %s/%s\n' "$(pwd)" "$output"
