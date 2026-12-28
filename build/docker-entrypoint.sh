#!/bin/bash

set -o pipefail
set -o nounset
set -e

installer_url="https://www.eaton.com/content/dam/eaton/products/backup-power-ups-surge-it-power-distribution/power-management-software-connectivity/eaton-intelligent-power-protector/software/ippv1-75/ipp-linux_1.75.183-1_amd64.deb"
installer_sha256="16eb1df27bff587203ed7e3b44c7bff1eb6220acac7bbc269b2cff47978346ac"

if [[ -z "$1" ]]; then
    echo "Missing source directory argument." >&2
    exit 1
fi

# Fetch the installer before the deployment, which takes minutes, so that a failed download ends the
# build at once.

installer_name="${installer_url##*/}"
installer="/toolkit/downloads/$installer_name"
candidate="$installer"

if [[ ! -f "$installer" ]]; then
    candidate="$installer.part"

    if ! curl "$installer_url" \
        --fail \
        --silent \
        --show-error \
        --compressed \
        -H 'User-Agent: Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:142.0) Gecko/20100101 Firefox/142.0' \
        -H 'Accept: text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8' \
        -H 'Accept-Language: en-US,en;q=0.5' \
        -H 'Accept-Encoding: gzip, deflate, br, zstd' \
        --output "$candidate"
    then
        echo "Failed to download the installer from '$installer_url'." >&2
        echo "Please fetch the file in a browser and put it into 'build/downloads' as '$installer_name'." >&2
        exit 1
    fi
fi

found_sha256=$(sha256sum < "$candidate" | cut -d ' ' -f 1)

if [[ "$found_sha256" != "$installer_sha256" ]]; then
    echo "The file 'build/downloads/${candidate##*/}' has the wrong SHA-256." >&2
    echo "Expected: $installer_sha256" >&2
    echo "Found:    $found_sha256" >&2
    exit 1
fi

# Only a verified download gets the name of the installer, which later runs look for.

if [[ "$candidate" != "$installer" ]]; then
    mv "$candidate" "$installer"
fi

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
# We have to copy the project files and the installer to the local filesystem to avoid invalid
# cross-device link errors.

rm -rf /toolkit/source/*
cp -a /toolkit/sources/* /toolkit/source
cp "$installer" "/toolkit/source/$1/package/ipp.deb"

# Build the package.

./PkgCreate.py -v "${TOOLKIT_VER}" -p "${PLATFORM}" -c "$1"

# Move build artifacts to output directory. The toolkit also writes a debug copy of the package.

rm -f "$build_env"/image/packages/*_debug.spk
mv "$build_env"/image/packages/*.spk /toolkit/packages
