#!/bin/bash

set -o pipefail
set -o nounset
set -e

# IPP also calls this script with 'none' for the shutdown type 'none', and with 'event' for its
# events. Neither may shut the NAS down.
# shellcheck disable=SC2154
case "$action" in
    shutdown | hibernate)
        touch "$(dirname -- "${BASH_SOURCE[0]}")/../lb_timestamp"
        ;;
esac
