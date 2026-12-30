# One small Crawl 0.35 server for the Fly.io speed test.
FROM python:3.11-bookworm AS runtime
ENV LANG=C.UTF-8 LC_ALL=C.UTF-8 PYTHONDONTWRITEBYTECODE=1 HOME=/data TERM=xterm-256color
RUN apt-get update && apt-get install -y --no-install-recommends liblua5.4-0 libpcre3 && \
    pip install --no-cache-dir 'PyYAML>=6.0.2,<7' 'tornado>=6.5.2,<7'
WORKDIR /game/source

FROM runtime AS build
RUN apt-get install -y --no-install-recommends bison flex pkg-config liblua5.4-dev libpcre3-dev
COPY crawl-ref/ /game/
RUN echo 0.35.0 > util/release_ver && \
    sed -i 's/git describe $(MERGE_BASE) > webserver/cat util\/release_ver > webserver/' Makefile && \
    python util/status-icon-sizes-gen.py rltiles/icon-sizes.txt && \
    make -j4 WEBTILES=y USE_DGAMELAUNCH=y NOWIZARD=y SAVEDIR=/data && \
    ./crawl -gametypes-json && strip crawl

FROM runtime
COPY --from=build /game/source/crawl ./crawl
COPY --from=build /game/source/dat ./dat
COPY --from=build /game/source/webserver ./webserver
COPY --from=build /game/source/util/webtiles-init-player.sh ./util/
COPY --from=build /game/docs /game/docs
COPY --from=build /game/settings /game/settings
COPY deploy/fly/start.sh /game/start.sh
COPY deploy/fly/config.yml ./webserver/config.yml
COPY deploy/fly/games.yaml ./webserver/games.d/base.yaml
RUN ln -s /data/rcs rcs && chmod +x /game/start.sh util/webtiles-init-player.sh
# start.sh takes ownership of the mounted disk, then drops to 3401.
ENTRYPOINT ["/game/start.sh"]
