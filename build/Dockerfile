FROM debian:trixie-slim

# Environment

ARG TOOLKIT_VER
ARG PLATFORM

ENV TOOLKIT_VER=${TOOLKIT_VER}
ENV PLATFORM=${PLATFORM}

# Set up runtime dependencies

# hadolint ignore=DL3008
RUN set -eux; \
    apt-get update; \
    apt-get install -y --no-install-recommends \
        ca-certificates \
        cifs-utils \
        curl \
        libcap2-bin \
        python3 \
        python3-pip \
        xz-utils \
    ; \
    rm -rf /var/lib/apt/lists/*

# hadolint ignore=DL3003,DL3008
RUN set -eux; \
    \
    apt-get update; \
    apt-get install -y --no-install-recommends \
        git \
        wget \
    ; \
    \
    mkdir -p /toolkit && cd /toolkit; \
    git clone https://github.com/SynologyOpenSource/pkgscripts-ng; \
    cd /toolkit/pkgscripts-ng; \
    git checkout "DSM${TOOLKIT_VER}"; \
    mkdir -p /toolkit/source; \
    mkdir -p /toolkit/sources; \
    mkdir -p /toolkit/packages; \
    mkdir -p /toolkit/toolkit_tarballs && cd /toolkit/toolkit_tarballs; \
    wget --progress=dot:giga "https://global.synologydownload.com/download/ToolChain/toolkit/${TOOLKIT_VER}/base/base_env-${TOOLKIT_VER}.txz"; \
    wget --progress=dot:giga "https://global.synologydownload.com/download/ToolChain/toolkit/${TOOLKIT_VER}/${PLATFORM}/ds.${PLATFORM}-${TOOLKIT_VER}.env.txz"; \
    wget --progress=dot:giga "https://global.synologydownload.com/download/ToolChain/toolkit/${TOOLKIT_VER}/${PLATFORM}/ds.${PLATFORM}-${TOOLKIT_VER}.dev.txz"; \
    apt-get purge -y --auto-remove \
        git \
        wget \
    ; \
    apt-get clean; \
    rm -rf /var/lib/apt/lists/*;

# 'build.sh' runs the entrypoint of the mounted checkout, which calls the toolkit from this
# directory.

WORKDIR /toolkit/pkgscripts-ng
