#!/bin/sh
set -eu
umask 027
mkdir -p /data/rcs/running /data/0.35
for suffix in '' -onward -sprint -descent -hints -seeded -tutorial; do
    touch "/data/milestones$suffix" "/data/0.35/milestones$suffix"
done
./crawl -dir /data/0.35 -builddb
(cd /game34/source && ./crawl -dir /data -builddb)
exec python -u webserver/server.py
