#!/bin/sh
# Install the BetterLyrics provider into the running Music Assistant container.
#
# Portable across HAOS (BusyBox ash) and Supervised installs. Uses curl + tar
# instead of git so it runs on HAOS, where git is not available.
#
# Usage:
#   sh install_provider.sh [--force] [--ref REF] [--ma-id ID]
#                          [--python-version VER] [--config-dir DIR]
#                          [--no-restart] [--no-stage]
#

set -eu

REPO_OWNER="Bluscream"
REPO_NAME="music-assistant-betterlyrics"
PROVIDER_DIR="better_lyrics"

REF="main"
FORCE=0
MA_ID=""
PYTHON_VERSION=""
CONFIG_DIR=""
NO_RESTART=0
NO_STAGE=0

log()  { printf '[%s] %s\n' "$(date '+%Y-%m-%d %H:%M:%S')" "$*"; }
die()  { printf 'ERROR: %s\n' "$*" >&2; exit 1; }
need() { command -v "$1" >/dev/null 2>&1 || die "required command not found: $1"; }

need_docker() {
    command -v docker >/dev/null 2>&1 && return 0
    die "the 'docker' command was not found.
This installer must run from a shell that can reach the host Docker daemon."
}

usage() {
    cat <<EOF
Usage: sh install_provider.sh [options]

Options:
  --force, -f               Skip overwrite prompts
  --ref REF                 Git ref (branch/tag/commit) to download (default: main)
  --ma-id ID                Music Assistant container ID (default: auto-detect)
  --python-version VER      MA Python version, e.g. python3.13 (default: auto-detect)
  --config-dir DIR          /config directory on the host
                            (default: auto-detect HAOS vs. Supervised)
  --no-restart              Skip the docker restart at the end
  --no-stage                Skip copying to /config/custom_components/mass/providers
  --help, -h                Show this help
EOF
}

while [ $# -gt 0 ]; do
    case "$1" in
        --force|-f) FORCE=1 ;;
        --ref) shift; REF="${1:-}" ;;
        --ma-id) shift; MA_ID="${1:-}" ;;
        --python-version) shift; PYTHON_VERSION="${1:-}" ;;
        --config-dir) shift; CONFIG_DIR="${1:-}" ;;
        --no-restart) NO_RESTART=1 ;;
        --no-stage) NO_STAGE=1 ;;
        --help|-h) usage; exit 0 ;;
        *) die "unknown option: $1 (try --help)" ;;
    esac
    shift || true
done

# --- Preflight ---------------------------------------------------------------

log "Preflight checks..."
need curl
need tar
need mkdir
need cp
need rm
need_docker

# --- Detect MA container -----------------------------------------------------

if [ -z "$MA_ID" ]; then
    MA_ID="$(docker ps --format '{{.Names}}' 2>/dev/null \
             | grep -E '^addon_[0-9a-f]+_music_assistant$' \
             | head -n1 || true)"
    if [ -z "$MA_ID" ]; then
        MA_ID="music-assistant"
        log "WARN: could not auto-detect HA Addon container; trying default '$MA_ID'."
    else
        log "Detected MA container: $MA_ID"
    fi
fi

# Confirm the MA container actually exists before we go further.
docker inspect "$MA_ID" >/dev/null 2>&1 \
    || die "MA container '$MA_ID' not found. Pass --ma-id ID with the right name."

# --- Detect Python version ---------------------------------------------------

if [ -z "$PYTHON_VERSION" ]; then
    PYTHON_VERSION="$(docker exec "$MA_ID" sh -c 'ls /app/venv/lib/ 2>/dev/null' \
                      | grep -E '^python3\.[0-9]+$' \
                      | head -n1 || true)"
    if [ -z "$PYTHON_VERSION" ]; then
        PYTHON_VERSION="python3.14"
        log "WARN: could not auto-detect Python version; using fallback '$PYTHON_VERSION'."
    else
        log "Detected MA Python version: $PYTHON_VERSION"
    fi
fi

DST_DIR="/app/venv/lib/$PYTHON_VERSION/site-packages/music_assistant/providers"

# --- Detect /config directory (for staging) ---------------------------------

if [ "$NO_STAGE" -ne 1 ] && [ -z "$CONFIG_DIR" ]; then
    if [ -d /mnt/data/supervisor/homeassistant ]; then
        CONFIG_DIR="/mnt/data/supervisor/homeassistant"
        log "Detected HAOS config path: $CONFIG_DIR"
    elif [ -d /usr/share/hassio/homeassistant ]; then
        CONFIG_DIR="/usr/share/hassio/homeassistant"
        log "Detected Supervised config path: $CONFIG_DIR"
    else
        log "WARN: could not detect HAOS/Supervised /config path; skipping staging step."
        NO_STAGE=1
    fi
fi

# --- Download repo tarball --------------------------------------------------

TMPDIR="$(mktemp -d 2>/dev/null || mktemp -d -t mip)"
trap 'rm -rf "$TMPDIR"' EXIT INT TERM

TARBALL_URL="https://codeload.github.com/$REPO_OWNER/$REPO_NAME/tar.gz/$REF"
log "Downloading $TARBALL_URL"
curl -fsSL "$TARBALL_URL" -o "$TMPDIR/repo.tar.gz" \
    || die "download failed (check --ref or your network)"

log "Extracting..."
tar -xzf "$TMPDIR/repo.tar.gz" -C "$TMPDIR" \
    || die "extraction failed (corrupt archive?)"

# GitHub names the folder after the ref, without the "v" of a version tag.
SRC_ROOT=""
for dir in "$TMPDIR/$REPO_NAME-"*; do
    [ -d "$dir/$PROVIDER_DIR" ] && SRC_ROOT="$dir"
done
[ -n "$SRC_ROOT" ] || die "$PROVIDER_DIR/ not found in the downloaded archive"

# --- Stage to /config -------------------------------------------------------

if [ "$NO_STAGE" -ne 1 ]; then
    STAGE_DIR="$CONFIG_DIR/custom_components/mass/providers"
    STAGE_TARGET="$STAGE_DIR/$PROVIDER_DIR"

    if [ -e "$STAGE_TARGET" ]; then
        if [ "$FORCE" -ne 1 ]; then
            # With "curl ... | sh" the script itself is on stdin, so ask on the terminal.
            (: </dev/tty) 2>/dev/null \
                || die "$STAGE_TARGET already exists (use --force to overwrite it)"
            printf '%s already exists. Overwrite? [y/N] ' "$STAGE_TARGET"
            read -r reply </dev/tty
            case "$reply" in
                y|Y|yes|YES) ;;
                *) die "aborted by user (use --force to skip this prompt)" ;;
            esac
        fi
        log "Removing existing $STAGE_TARGET"
        rm -rf "$STAGE_TARGET"
    fi

    log "Staging to $STAGE_TARGET"
    mkdir -p "$STAGE_DIR"
    cp -R "$SRC_ROOT/$PROVIDER_DIR" "$STAGE_TARGET"
fi

# --- Copy into MA container -------------------------------------------------

log "Copying provider into $MA_ID:$DST_DIR/"
# Remove any stale copy inside the container so docker cp doesn't merge into it.
docker exec "$MA_ID" rm -rf "$DST_DIR/$PROVIDER_DIR" 2>/dev/null || true

docker cp "$SRC_ROOT/$PROVIDER_DIR" "$MA_ID:$DST_DIR/" \
    || die "docker cp failed. Is the MA container running?"
log "Provider files copied OK"

# Music Assistant installs the Python packages listed in manifest.json when it loads the provider.

# --- Restart MA -------------------------------------------------------------

if [ "$NO_RESTART" -ne 1 ]; then
    log "Restarting $MA_ID..."
    docker restart "$MA_ID" >/dev/null \
        || die "docker restart failed"
    log "MA restarted. It may take ~10s to come back up."
else
    log "Skipping restart (--no-restart). Run 'docker restart $MA_ID' to apply."
fi

# --- Done -------------------------------------------------------------------

cat <<EOF

Install complete.

Next steps:
  1. Open Music Assistant Settings -> Integration/Plugins -> Add
     and select "BetterLyrics".
  2. Configure your options (API key, duration tolerance).
EOF
