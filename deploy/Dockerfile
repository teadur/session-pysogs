# PySOGS from this checkout, on Debian packages. Build from the top of the repository:
#   docker build -f deploy/Dockerfile .
FROM debian:bookworm-slim
ENV DEBIAN_FRONTEND=noninteractive PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY deploy/session-foundation.gpg /usr/share/keyrings/session-foundation.gpg
RUN chmod 644 /usr/share/keyrings/session-foundation.gpg \
 && apt-get -q update && apt-get -q install -y --no-install-recommends ca-certificates \
 && echo "deb [signed-by=/usr/share/keyrings/session-foundation.gpg] https://deb.session.foundation bookworm main" \
      >/etc/apt/sources.list.d/session.list \
 && apt-get -q update && apt-get -q install -y --no-install-recommends \
      python3 python3-oxenmq python3-oxenc python3-session-util python3-coloredlogs \
      python3-uwsgidecorators python3-flask python3-cryptography python3-nacl python3-pil \
      python3-protobuf python3-openssl python3-qrcode python3-better-profanity \
      python3-sqlalchemy python3-sqlalchemy-utils uwsgi-core uwsgi-plugin-python3 \
 && rm -rf /var/lib/apt/lists/*
COPY sogs /app/sogs
COPY deploy/uwsgi.ini deploy/start.sh /app/
ENV PYTHONPATH=/app
# Everything the server writes is here: sogs.ini, key_x25519, sogs.db and uploads/.
WORKDIR /data
USER 1000:1000
CMD ["/app/start.sh"]
