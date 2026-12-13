#!/usr/bin/env bash
# Source from the checkout root so the next qpdacdock command uses the same paths.
if [[ ${BASH_SOURCE[0]:-} == "$0" ]]; then
    printf 'Run source ./setup.sh [round-name] in the current shell.\n' >&2
    exit 2
fi
if [[ ! -x ./bin/qpdacdock || ! -f config/partlist.yaml ]]; then
    printf 'Run source ./setup.sh from the QPDAC checkout root.\n' >&2
    return 2
fi
if (( $# > 1 )) || [[ $# == 1 && ! ${1:-} =~ ^[a-zA-Z0-9][a-zA-Z0-9._-]*$ ]]; then
    printf 'Usage: source ./setup.sh [round-name]\n' >&2
    return 2
fi

# The review host keeps its runtime, model configuration and rounds beside the repo.
export QPDAC_HOME="${QPDAC_HOME:-${PWD%/*}/home}"
export PI_AGENT_DIR="${PI_AGENT_DIR:-${PWD%/*}/pi-agent}"
export QPDA_SITE_DIR="${QPDA_SITE_DIR:-${PWD%/*}/site}"
case ":$PATH:" in
    *":$PWD/bin:"*) ;;
    *) export PATH="$PWD/bin:$PATH" ;;
esac

# Keep strict mode and the preview's working directory local to this subshell.
(
    set -euo pipefail
    IFS=$'\n\t'
    if [[ ! -r "$PI_AGENT_DIR/models.json" || ! -s "$PI_AGENT_DIR/models.json" ]]; then
        printf 'Missing or unreadable pi configuration at %s/models.json. Set PI_AGENT_DIR.\n' "$PI_AGENT_DIR" >&2
        exit 2
    fi
    if (( $# == 1 )); then
        make round ROUND="../rounds/$1" || exit $?
    fi
    if [[ ! -L reviews || ! -d reviews ]]; then
        printf 'Select a round with source ./setup.sh <round-name>.\n' >&2
        exit 2
    fi
    printf 'Previewing %s\n' "$(cd reviews && pwd -P)"
    exec ./bin/qpdacdock grid all --dry-run
)
