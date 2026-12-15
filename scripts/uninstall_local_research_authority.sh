#!/bin/sh
set -eu
if [ "$(id -u)" -ne 0 ]; then
    echo "run rollback through one local sudo action" >&2
    exit 2
fi
repo=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd -P)
if [ "$(stat -c %u "$repo")" -ne 0 ] || \
   find "$repo" -type d -perm /0022 -print -quit | grep -q .; then
    echo "rollback inputs must come from a root-owned, non-writable reviewed snapshot" >&2
    exit 2
fi
manifest=$repo/scripts/local_authority_install_manifest.sha256
test -f "$manifest" && test ! -L "$manifest" || { echo "install manifest is missing or unsafe; refusing rollback" >&2; exit 2; }
(cd "$repo" && sha256sum --check --strict "$manifest")
if [ -L /var/lib/genetik-authority ] || [ ! -d /var/lib/genetik-authority ] || \
   [ "$(stat -c %u /var/lib/genetik-authority)" -ne 0 ] || \
   find /var/lib/genetik-authority -prune -perm /0077 -print -quit | grep -q .; then
    echo "authority state path is not a protected root-owned directory" >&2
    exit 2
fi
if [ -L /etc/genetik-authority ] || \
   { [ -e /etc/genetik-authority/policy.json ] && [ -L /etc/genetik-authority/policy.json ]; }; then
    echo "authority configuration contains a symlink; refusing rollback" >&2
    exit 2
fi
for file in local_research_authority.py local_research_authority_service.py \
            bounded_process.py research_execution.py scientific_pipeline_preflight.py \
            missed_law_continuation.py research_pipeline.py \
            check_local_research_authority.py qualify_installed_local_research_authority.py \
            submit_local_research_invocation.py; do
    target=/usr/lib/genetik-authority/scripts/$file
    if [ -e "$target" ] && ! cmp -s "$repo/scripts/$file" "$target"; then
        echo "installed component differs; refusing removal: $target" >&2
        exit 2
    fi
done
for pair in \
    "$repo/scripts/systemd/genetik-research-authority.socket:/etc/systemd/system/genetik-research-authority.socket" \
    "$repo/scripts/systemd/genetik-research-authority.service:/etc/systemd/system/genetik-research-authority.service"; do
    source=${pair%%:*}; target=${pair#*:}
    if [ -e "$target" ] && ! cmp -s "$source" "$target"; then
        echo "installed unit differs; refusing removal: $target" >&2
        exit 2
    fi
done
if [ -e /usr/share/doc/genetik-authority/LOCAL_RESEARCH_AUTHORITY.md ] && \
   ! cmp -s "$repo/docs/LOCAL_RESEARCH_AUTHORITY.md" \
     /usr/share/doc/genetik-authority/LOCAL_RESEARCH_AUTHORITY.md; then
    echo "installed documentation differs; refusing removal" >&2
    exit 2
fi
systemctl disable --now genetik-research-authority.socket 2>/dev/null || true
active_units=$(systemctl list-units --all --no-legend --plain 'genetik-research-*.service' | awk '{print $1}')
for unit in $active_units; do
    case "$unit" in
        genetik-research-authority.service) ;;
        *) systemctl stop "$unit" ;;
    esac
done
systemctl stop genetik-research-authority.service 2>/dev/null || true
systemctl daemon-reload
state=/var/lib/genetik-authority
stamp=$(date -u +%Y%m%dT%H%M%SZ)
if [ -f /etc/genetik-authority/policy.json ]; then
    install -d -o root -g root -m 0700 "$state/retired-config-$stamp"
    mv /etc/genetik-authority/policy.json "$state/retired-config-$stamp/policy.json"
    chmod 0600 "$state/retired-config-$stamp/policy.json"
fi
rm -f /etc/systemd/system/genetik-research-authority.socket \
      /etc/systemd/system/genetik-research-authority.service
for file in local_research_authority.py local_research_authority_service.py \
            bounded_process.py research_execution.py scientific_pipeline_preflight.py \
            missed_law_continuation.py research_pipeline.py \
            check_local_research_authority.py qualify_installed_local_research_authority.py \
            submit_local_research_invocation.py; do
    rm -f "/usr/lib/genetik-authority/scripts/$file"
done
rm -f /usr/share/doc/genetik-authority/LOCAL_RESEARCH_AUTHORITY.md
rmdir /usr/lib/genetik-authority/scripts /usr/lib/genetik-authority/research \
      /usr/lib/genetik-authority 2>/dev/null || true
rmdir /usr/share/doc/genetik-authority 2>/dev/null || true
rmdir /etc/genetik-authority 2>/dev/null || true
systemctl daemon-reload
if [ -f "$state/.installer-added-submitter" ] && \
   [ "$(cat "$state/.installer-added-submitter")" = 1 ]; then
    submitter=$(cat "$state/.installer-submitter-login")
    gpasswd --delete "$submitter" genetik-submit || true
fi
cleanup_complete=1
if [ -f "$state/.installer-created-worker" ] && \
   [ "$(cat "$state/.installer-created-worker")" = 1 ]; then
    worker_uid=$(id -u genetik-worker 2>/dev/null || true)
    if [ -n "$worker_uid" ] && ps -U "$worker_uid" -o pid= | read -r _; then
        echo "preserving genetik-worker identity because processes remain" >&2
        cleanup_complete=0
    else
        userdel genetik-worker 2>/dev/null || cleanup_complete=0
    fi
fi
if [ -f "$state/.installer-created-group" ] && \
   [ "$(cat "$state/.installer-created-group")" = 1 ]; then
    if id genetik-worker >/dev/null 2>&1; then
        cleanup_complete=0
    else
        groupdel genetik-submit 2>/dev/null || cleanup_complete=0
    fi
fi
if [ "$cleanup_complete" = 1 ]; then
    rm -f "$state/.installer-created-group" \
          "$state/.installer-created-worker" \
          "$state/.installer-added-submitter" \
          "$state/.installer-submitter-login"
else
    echo "identity cleanup is incomplete; installer markers remain at $state" >&2
fi
echo "units and installed code removed; authority accounting and retired policy preserved at $state"
