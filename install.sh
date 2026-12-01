#!/bin/bash
# Installs (or updates) prose on a Mac or on Linux with one line in Terminal:
#
#   curl -fsSL https://raw.githubusercontent.com/matthewwdavis/prose/main/install.sh | bash
#
# It downloads the newest release into a temporary folder and runs that release's installer
# (install-mac.command on a Mac, install-linux.sh on Linux), the same one the README's
# step-by-step install uses, then deletes the temporary folder. A file downloaded this way isn't
# marked as coming from the internet, so macOS doesn't show its "could not verify" warning.
#
# For testing: PROSE_ZIP_URL (where to download the release from, instead of GitHub's newest);
# the installer's own settings (PROSE_ENV, PROSE_NO_OPEN...) pass through to it.
#
# The whole script is one function, run at the end, so that bash has read all of it before the
# installer starts: when it arrives through a pipe, the installer could otherwise read the rest
# of this script as its own keyboard input.
main() {
  set -eo pipefail
  local url="${PROSE_ZIP_URL:-https://github.com/matthewwdavis/prose/releases/latest/download/prose.zip}"
  local installer
  case "$(uname -s)" in
    Darwin) installer=install-mac.command ;;
    Linux) installer=install-linux.sh ;;
    *) echo "This installs prose on a Mac or on Linux. On Windows, see the README's Install section." >&2
       exit 1 ;;
  esac

  # (not local: the trap runs as the script exits, after main has returned, and needs it then)
  tmp="$(mktemp -d "${TMPDIR:-/tmp}/prose-install.XXXXXX")"
  trap 'rm -rf "$tmp"' EXIT

  printf '\n==> Downloading the newest prose\n'
  curl -fL --progress-bar -o "$tmp/prose.zip" "$url"
  if command -v unzip >/dev/null 2>&1; then
    unzip -q "$tmp/prose.zip" -d "$tmp"
  elif command -v python3 >/dev/null 2>&1; then
    python3 -m zipfile -e "$tmp/prose.zip" "$tmp"
  else
    echo "Unzipping needs unzip or python3; install one with your package manager and run this again." >&2
    exit 1
  fi
  local dir
  dir="$(find "$tmp" -mindepth 1 -maxdepth 1 -type d -name 'prose-*' | head -n 1)"
  if [ -z "$dir" ] || [ ! -f "$dir/$installer" ]; then
    echo "The download didn't contain $installer; please report this (see the README's Feedback section)." >&2
    exit 1
  fi

  # The installer reads the keyboard (its closing "Press Return"), so give it the terminal rather
  # than the pipe this script came through
  if { : </dev/tty; } 2>/dev/null; then
    bash "$dir/$installer" </dev/tty
  else
    bash "$dir/$installer" </dev/null
  fi
}

main "$@"
