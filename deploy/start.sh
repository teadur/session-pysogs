#!/bin/sh
# The key is the community's identity: it is in every link people have joined with. PySOGS quietly
# makes a new one when the file is missing, which would break all of them, so that has to be asked for.
set -eu
umask 077
if [ ! -s key_x25519 ] && [ "${SOGS_NEW_KEY:-}" != yes ]; then
  echo "There is no /data/key_x25519. Restore it from a backup, or see deploy/README.md for a new server." >&2
  exit 1
fi
exec uwsgi /app/uwsgi.ini
