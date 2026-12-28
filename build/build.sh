#!/bin/bash

set -o pipefail
set -o nounset
set -e

script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" &> /dev/null && pwd)
source_dir=$(realpath "$script_dir/..")

# Any x86_64 platform works since the 'eaton-ipp-synology' package targets the whole
# platform-family.
toolkit_ver=$(sed -n 's/^all="\(.*\)"$/\1/p' "$source_dir/SynoBuildConf/depends")
platform="epyc7002"
package_name="eaton-ipp-synology"

image_name="eaton-ipp-synology-builder:$toolkit_ver-$platform"

# The container keeps the deployed toolkit and the mounts of its checkout, so each checkout gets a
# container of its own.
container_name="eaton-ipp-synology-builder-$(printf '%s' "$source_dir" | sha256sum | head -c 12)"

force_build=false
force_recreate=false
for arg in "$@"; do
    if [[ "$arg" == "--force-build" ]]; then
        force_build=true
        continue
    fi
    if [[ "$arg" == "--force-recreate" ]]; then
        force_recreate=true
        continue
    fi
done

if [[ "$force_build" == "true" || -z "$(docker images -q "$image_name")" ]]; then
    docker build \
        --build-arg "TOOLKIT_VER=$toolkit_ver" \
        --build-arg "PLATFORM=$platform" \
        -t "$image_name" \
        "$script_dir"
fi

# With stdin at '/dev/null', a start with '--interactive' prints nothing from a container that was
# created with a terminal.
create_options=()
start_options=(--attach)
if [[ -t 0 ]]; then
    create_options+=(--interactive --tty)
    start_options+=(--interactive)
fi

# A checkout that moved to another toolkit version names another image. Its kept container would
# still build with the old toolkit.
container_image=$(docker container inspect --format '{{.Config.Image}}' "$container_name" 2> /dev/null || true)
if $force_build || $force_recreate || [[ "$container_image" != "$image_name" ]]; then
    docker container rm --force "$container_name"

    # The toolkit mounts file systems, which Docker's default AppArmor profile denies even with
    # 'CAP_SYS_ADMIN'.
    docker container create "${create_options[@]}" --name "$container_name" \
        -v "$source_dir:/toolkit/sources/$package_name" \
        -v "$script_dir/downloads:/toolkit/downloads" \
        -v "$script_dir/packages:/toolkit/packages" \
        --cap-add=CAP_SYS_ADMIN \
        --security-opt apparmor=unconfined \
        "$image_name" \
        "/toolkit/sources/$package_name/build/docker-entrypoint.sh" "$package_name"
fi

docker container stop "$container_name"
docker container start "${start_options[@]}" "$container_name"
