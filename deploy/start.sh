#!/bin/sh
set -eu
umask 027
mkdir -p /data/rcs/running
for suffix in '' -onward -sprint -descent -hints -seeded -tutorial; do
    touch "/data/milestones$suffix"
done
./crawl -dir /data -builddb
exec python -u webserver/server.py
