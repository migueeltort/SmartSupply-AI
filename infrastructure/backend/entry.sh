#!/bin/sh
set -eu
SS_DB_PASSWORD=$(cat /run/secrets/db_password)
export SS_DB_PASSWORD
exec "$@"
