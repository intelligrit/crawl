#!/bin/sh
set -eu
umask 027
if [ "$(id -u)" = 0 ]; then
    chown 3401:3401 /data
    exec setpriv --reuid=3401 --regid=3401 --clear-groups "$0"
fi
mkdir -p /data/rcs/running /data/0.35
for suffix in '' -onward -sprint -descent -hints -seeded -tutorial; do
    touch "/data/0.35/milestones$suffix"
done
./crawl -dir /data/0.35 -builddb
exec python -u webserver/server.py
