#!/bin/bash

set -o pipefail
set -o nounset
set -e

ipp_url="https://www.eaton.com/content/dam/eaton/products/backup-power-ups-surge-it-power-distribution/power-management-software-connectivity/eaton-intelligent-power-protector/software/eaton-ipp-linux-2-00-1019.deb"
ipp_sha256="3ef08b580f50b947037f1cf4511fcc563b3b35e22acfeb87294d4f86b079dee5"

libusb_url="https://github.com/libusb/libusb/releases/download/v1.0.30/libusb-1.0.30.tar.bz2"
libusb_sha256="fea36f34f9156400209595e300840767ab1a385ede1dc7ee893015aea9c6dbaf"

ipp_file="/toolkit/downloads/${ipp_url##*/}"
libusb_file="/toolkit/downloads/${libusb_url##*/}"

if [[ -z "$1" ]]; then
    echo "Missing source directory argument." >&2
    exit 1
fi

fetch() {
    local url="$1"
    local sha256="$2"
    local file="$3"

    local candidate="$file"

    if [[ ! -f "$file" ]]; then
        candidate="$file.part"

        # The release page of libusb answers with a redirect.
        if ! curl "$url" \
            --fail \
            --location \
            --silent \
            --show-error \
            --compressed \
            -H 'User-Agent: Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:142.0) Gecko/20100101 Firefox/142.0' \
            -H 'Accept: text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8' \
            -H 'Accept-Language: en-US,en;q=0.5' \
            -H 'Accept-Encoding: gzip, deflate, br, zstd' \
            --output "$candidate"
        then
            echo "Failed to download '$url'." >&2
            echo "Please fetch the file in a browser and put it into 'build/downloads' as '${file##*/}'." >&2
            exit 1
        fi
    fi

    local found_sha256
    found_sha256=$(sha256sum < "$candidate" | cut -d ' ' -f 1)

    if [[ "$found_sha256" != "$sha256" ]]; then
        echo "The file 'build/downloads/${candidate##*/}' has the wrong SHA-256." >&2
        echo "Expected: $sha256" >&2
        echo "Found:    $found_sha256" >&2
        exit 1
    fi

    # Only a verified download gets the final name, which later runs look for.
    if [[ "$candidate" != "$file" ]]; then
        mv "$candidate" "$file"
    fi
}

# Fetch the files before the deployment, which takes minutes, so that a failed download ends the
# build at once.

fetch "$ipp_url" "$ipp_sha256" "$ipp_file"
fetch "$libusb_url" "$libusb_sha256" "$libusb_file"

# Deploying the environment requires 'CAP_SYS_ADMIN'. We do it at runtime at the first start. The
# marker is written last, so an interrupted deployment starts over at the next run.

build_env="/toolkit/build_env/ds.${PLATFORM}-${TOOLKIT_VER}"

if [[ ! -f "$build_env/.deployed" ]]; then

    if ! capsh --print | grep -q 'cap_sys_admin.*ep'; then
        echo "Missing CAP_SYS_ADMIN privilege." >&2
        echo "Please make sure to run the container as root and use: '--cap-add=CAP_SYS_ADMIN'." >&2
        exit 1
    fi

    ./EnvDeploy -v "${TOOLKIT_VER}" -p "${PLATFORM}" -D
    touch "$build_env/.deployed"
fi

# The Synology Toolkit attempts to hardlink the package source files to the chroot.
# We have to copy the project files and the downloads to the local filesystem to avoid invalid
# cross-device link errors.

rm -rf /toolkit/source/*
cp -a /toolkit/sources/* /toolkit/source
cp "$ipp_file" "/toolkit/source/$1/package/ipp.deb"
cp "$libusb_file" "/toolkit/source/$1/package/libusb.tar.bz2"

# Build the package.

./PkgCreate.py -v "${TOOLKIT_VER}" -p "${PLATFORM}" -c "$1"

# Move build artifacts to output directory. The toolkit also writes a debug copy of the package.

rm -f "$build_env"/image/packages/*_debug.spk
mv "$build_env"/image/packages/*.spk /toolkit/packages
