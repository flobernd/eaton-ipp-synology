FROM debian:trixie-slim

# hadolint ignore=DL3008
RUN set -eux; \
    apt-get update; \
    apt-get install -y --no-install-recommends \
        cmake \
        gcc \
        iproute2 \
        jq \
        libc6-dev \
        make \
        nut-client \
        openssl \
        python3 \
    ; \
    rm -rf /var/lib/apt/lists/*
