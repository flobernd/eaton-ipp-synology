#!/bin/bash

set -euo pipefail

root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)

# A fresh clone takes its modes from the index, so the modes of the working tree do not count.
not_executable=$(
    git -C "$root" ls-files --stage -z | while IFS= read -r -d '' entry; do
        file=${entry#*$'\t'}
        if [[ "$entry" == "100644 "* ]] && head -c 2 -- "$root/$file" | grep -q '^#!'; then
            echo "$file"
        fi
    done
)
if [[ -n "$not_executable" ]]; then
    echo "These files start with '#!' and need the mode 100755 in the index:" >&2
    echo "$not_executable" >&2
    exit 1
fi

# The ID names the image, so two runs with different Dockerfiles do not take each other's image.
# A provenance attestation gives each build an ID of its own, so each run would leave an untagged
# image behind.
image=$(docker build --quiet --provenance=false - < "$root/tests/Dockerfile")

# Each container has a loopback interface of its own, so two runs do not meet on the fixed port of
# the proxy. The capabilities let a test create further network namespaces.
docker run --rm --network none --cap-add NET_ADMIN --cap-add SYS_ADMIN \
    --volume "$root:/src:ro" --workdir /src/tests "$image" \
    sh -euc '
        cmake -DCMAKE_BUILD_TYPE=Release -S /src/package/src -B /tmp/build
        cmake --build /tmp/build
        python3 -m unittest discover --verbose
    '
