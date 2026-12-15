#!/bin/sh
set -eu

# Installation is a small transaction. Roll back only paths and identity
# changes made by this invocation, and restore the socket's prior state. Never
# remove existing authority state, policy, or accounting while unwinding.
created_files=""
created_dirs=""
created_group_now=0
created_worker_now=0
added_submitter_now=0
created_markers_now=0
created_policy_now=0
socket_touched_now=0
socket_was_active=0
socket_was_enabled=0
systemd_reload_needed_now=0
install_complete=0

rollback_install() {
    status=$?
    trap - EXIT HUP INT TERM
    if [ "$status" -ne 0 ] && [ "$install_complete" -ne 1 ]; then
        if [ "$socket_touched_now" -eq 1 ]; then
            if [ "$socket_was_active" -eq 0 ]; then
                systemctl stop genetik-research-authority.socket >/dev/null 2>&1 || true
            fi
            if [ "$socket_was_enabled" -eq 0 ]; then
                systemctl disable genetik-research-authority.socket >/dev/null 2>&1 || true
            else
                systemctl enable genetik-research-authority.socket >/dev/null 2>&1 || true
            fi
        fi
        for path in $created_files; do rm -f -- "$path"; done
        if [ "$created_policy_now" -eq 1 ]; then rm -f -- /etc/genetik-authority/policy.json; fi
        if [ "$created_markers_now" -eq 1 ]; then
            rm -f -- /var/lib/genetik-authority/.installer-created-group \
                /var/lib/genetik-authority/.installer-created-worker \
                /var/lib/genetik-authority/.installer-added-submitter \
                /var/lib/genetik-authority/.installer-submitter-login
        fi
        if [ "$added_submitter_now" -eq 1 ]; then
            gpasswd --delete "$submitter" genetik-submit >/dev/null 2>&1 || true
        fi
        if [ "$created_worker_now" -eq 1 ]; then userdel genetik-worker >/dev/null 2>&1 || true; fi
        if [ "$created_group_now" -eq 1 ]; then groupdel genetik-submit >/dev/null 2>&1 || true; fi
        # Reverse order, and only remove directories that this invocation
        # created and that remain empty.  /var/lib/genetik-authority is
        # intentionally excluded so durable history survives rollback.
        for path in $created_dirs; do rmdir -- "$path" >/dev/null 2>&1 || true; done
        if [ "$systemd_reload_needed_now" -eq 1 ]; then
            systemctl daemon-reload >/dev/null 2>&1 || true
        fi
    fi
    exit "$status"
}
trap rollback_install EXIT
trap 'exit 1' HUP INT TERM

remember_dir() {
    [ -d "$1" ] || created_dirs="$1 $created_dirs"
}
install_new_file() {
    source_path=$1
    target_path=$2
    mode=$3
    if [ -e "$target_path" ]; then
        cmp -s "$source_path" "$target_path" || {
            echo "refusing to overwrite differing installed file: $target_path" >&2
            return 1
        }
        return 0
    fi
    install -o root -g root -m "$mode" "$source_path" "$target_path"
    created_files="$target_path $created_files"
}

if [ "$(id -u)" -ne 0 ]; then
    echo "run this installer through one local sudo action" >&2
    exit 2
fi
if [ "$#" -ne 1 ]; then
    echo "usage: sudo $0 SUBMITTER_LOGIN" >&2
    exit 2
fi
submitter=$1
case "$submitter" in *[!A-Za-z0-9_.-]*|'') echo "invalid login" >&2; exit 2;; esac
submitter_uid=$(id -u "$submitter")
[ "$submitter_uid" -gt 0 ] || { echo "root cannot be an authority submitter" >&2; exit 2; }
repo=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd -P)
if [ "$(stat -c %u "$repo")" -ne 0 ] || \
   find "$repo" -type d -perm /0022 -print -quit | grep -q .; then
    echo "installation inputs must come from a root-owned, non-writable reviewed snapshot" >&2
    exit 2
fi
manifest=$repo/scripts/local_authority_install_manifest.sha256
test -f "$manifest" && test ! -L "$manifest"
(cd "$repo" && sha256sum --check --strict "$manifest")
while IFS=' ' read -r digest relative; do
    case "$relative" in /*|*../*|../*|..|'') echo "unsafe install manifest path" >&2; exit 2;; esac
    [ -f "$repo/$relative" ] && [ ! -L "$repo/$relative" ] || {
        echo "install input is not a regular non-symlink file: $relative" >&2; exit 2;
    }
done < "$manifest"
command -v systemd-analyze >/dev/null
command -v systemctl >/dev/null
marker=/var/lib/genetik-authority
if [ -L "$marker" ] || { [ -e "$marker" ] && [ ! -d "$marker" ]; }; then
    echo "authority state path is not a directory" >&2; exit 2
fi
if [ -d "$marker" ] && { [ "$(stat -c %u "$marker")" -ne 0 ] || \
     find "$marker" -prune -perm /0077 -print -quit | grep -q .; }; then
    echo "existing authority state must be root-owned and private" >&2; exit 2
fi
if [ -L /etc/genetik-authority ] || { [ -e /etc/genetik-authority ] && [ ! -d /etc/genetik-authority ]; } || \
   { [ -d /etc/genetik-authority ] && { \
     [ "$(stat -c %u /etc/genetik-authority)" -ne 0 ] || \
     find /etc/genetik-authority -prune -perm /0022 -print -quit | grep -q .; }; }; then
    echo "existing authority configuration is not safely protected" >&2; exit 2
fi
for directory in /usr/lib/genetik-authority /usr/lib/genetik-authority/scripts \
                 /usr/lib/genetik-authority/research /usr/share/doc/genetik-authority; do
    [ ! -L "$directory" ] || { echo "refusing symlinked install directory: $directory" >&2; exit 2; }
done
if [ -e "$marker/.installer-created-group" ]; then
    created_group=$(cat "$marker/.installer-created-group")
    created_worker=$(cat "$marker/.installer-created-worker")
    added_submitter=$(cat "$marker/.installer-added-submitter")
    recorded_submitter=$(cat "$marker/.installer-submitter-login")
    [ "$recorded_submitter" = "$submitter" ] || {
        echo "this idempotent installation is bound to another submitter account" >&2; exit 2;
    }
else
    created_group=0
    created_worker=0
    added_submitter=0
    if getent group genetik-submit >/dev/null; then
        echo "genetik-submit already exists without this installation's marker" >&2; exit 2
    fi
    if id genetik-worker >/dev/null 2>&1; then
        echo "genetik-worker already exists without this installation's marker" >&2; exit 2
    fi
    if [ -e /usr/lib/genetik-authority ] || \
       [ -e /etc/systemd/system/genetik-research-authority.socket ] || \
       [ -e /etc/systemd/system/genetik-research-authority.service ]; then
        echo "an unrecognized Genetik authority installation already exists" >&2; exit 2
    fi
fi

for file in local_research_authority.py local_research_authority_service.py \
            bounded_process.py research_execution.py scientific_pipeline_preflight.py \
            missed_law_continuation.py research_pipeline.py \
            check_local_research_authority.py qualify_installed_local_research_authority.py \
            submit_local_research_invocation.py; do
    target=/usr/lib/genetik-authority/scripts/$file
    [ ! -L "$target" ] || { echo "refusing symlinked installed component: $target" >&2; exit 2; }
    if [ -e "$target" ] && ! cmp -s "$repo/scripts/$file" "$target"; then
        echo "installed component differs; refusing overwrite: $target" >&2; exit 2
    fi
done
for pair in \
    "$repo/scripts/systemd/genetik-research-authority.socket:/etc/systemd/system/genetik-research-authority.socket" \
    "$repo/scripts/systemd/genetik-research-authority.service:/etc/systemd/system/genetik-research-authority.service"; do
    source=${pair%%:*}; target=${pair#*:}
    [ ! -L "$target" ] || { echo "refusing symlinked unit target: $target" >&2; exit 2; }
    if [ -e "$target" ] && ! cmp -s "$source" "$target"; then
        echo "unit differs from this reviewed release; refusing overwrite: $target" >&2; exit 2
    fi
done
if [ -e /usr/share/doc/genetik-authority/LOCAL_RESEARCH_AUTHORITY.md ] && \
   ! cmp -s "$repo/docs/LOCAL_RESEARCH_AUTHORITY.md" \
     /usr/share/doc/genetik-authority/LOCAL_RESEARCH_AUTHORITY.md; then
    echo "installed documentation differs from this reviewed release" >&2; exit 2
fi
[ ! -L /usr/share/doc/genetik-authority/LOCAL_RESEARCH_AUTHORITY.md ] || {
    echo "refusing symlinked installed documentation" >&2; exit 2;
}
systemd-analyze verify "$repo/scripts/systemd/genetik-research-authority.socket" \
    "$repo/scripts/systemd/genetik-research-authority.service"

if ! getent group genetik-submit >/dev/null; then
    groupadd --system genetik-submit
    created_group=1
    created_group_now=1
fi
if ! id genetik-worker >/dev/null 2>&1; then
    useradd --system --user-group --no-create-home --home-dir /nonexistent \
        --shell /usr/sbin/nologin genetik-worker
    created_worker=1
    created_worker_now=1
fi
if ! id -nG "$submitter" | tr ' ' '\n' | grep -Fxq genetik-submit; then
    usermod --append --groups genetik-submit "$submitter"
    added_submitter=1
    added_submitter_now=1
fi

remember_dir /var/lib/genetik-authority
install -d -o root -g root -m 0700 /var/lib/genetik-authority
if [ ! -e /var/lib/genetik-authority/.installer-created-group ]; then
    created_markers_now=1
    printf '%s\n' "$created_group" > /var/lib/genetik-authority/.installer-created-group
    printf '%s\n' "$created_worker" > /var/lib/genetik-authority/.installer-created-worker
    printf '%s\n' "$added_submitter" > /var/lib/genetik-authority/.installer-added-submitter
    printf '%s\n' "$submitter" > /var/lib/genetik-authority/.installer-submitter-login
    chmod 0600 /var/lib/genetik-authority/.installer-created-group \
        /var/lib/genetik-authority/.installer-created-worker \
        /var/lib/genetik-authority/.installer-added-submitter \
        /var/lib/genetik-authority/.installer-submitter-login
fi

remember_dir /usr/lib/genetik-authority
remember_dir /usr/lib/genetik-authority/scripts
remember_dir /usr/lib/genetik-authority/research
remember_dir /usr/share/doc/genetik-authority
install -d -o root -g root -m 0755 /usr/lib/genetik-authority/scripts
install -d -o root -g root -m 0755 /usr/lib/genetik-authority/research
install -d -o root -g root -m 0755 /usr/share/doc/genetik-authority
for file in local_research_authority.py local_research_authority_service.py \
            bounded_process.py research_execution.py scientific_pipeline_preflight.py \
            missed_law_continuation.py research_pipeline.py \
            check_local_research_authority.py qualify_installed_local_research_authority.py \
            submit_local_research_invocation.py; do
    install_new_file "$repo/scripts/$file" "/usr/lib/genetik-authority/scripts/$file" 0444
done
install_new_file "$repo/docs/LOCAL_RESEARCH_AUTHORITY.md" \
    /usr/share/doc/genetik-authority/LOCAL_RESEARCH_AUTHORITY.md 0444
install_new_file "$repo/scripts/systemd/genetik-research-authority.socket" \
    /etc/systemd/system/genetik-research-authority.socket 0444
install_new_file "$repo/scripts/systemd/genetik-research-authority.service" \
    /etc/systemd/system/genetik-research-authority.service 0444

remember_dir /etc/genetik-authority
install -d -o root -g root -m 0750 /etc/genetik-authority
if [ ! -e /etc/genetik-authority/policy.json ]; then
    created_policy_now=1
    printf '{"schema":1,"authority_id":"jetson-local","policy_revision":1,"submitter_uids":[%s],"delegations":[]}\n' \
        "$submitter_uid" > /etc/genetik-authority/policy.json
    chown root:root /etc/genetik-authority/policy.json
    # The running service must not be able to replace its own authority.
    # Administrators update this file with an atomic root-owned replacement.
    chmod 0400 /etc/genetik-authority/policy.json
fi
python3 -B - <<'PY'
import json
from pathlib import Path
import sys
sys.path.insert(0, "/usr/lib/genetik-authority/scripts")
import local_research_authority as authority
path = Path("/etc/genetik-authority/policy.json")
authority.require_protected_file(path)
authority.validate_policy(json.loads(path.read_bytes()))
PY

systemd_reload_needed_now=1
systemctl daemon-reload
if systemctl is-active --quiet genetik-research-authority.socket; then
    socket_was_active=1
fi
if systemctl is-enabled --quiet genetik-research-authority.socket; then
    socket_was_enabled=1
fi
socket_touched_now=1
systemctl enable --now genetik-research-authority.socket
systemctl is-active --quiet genetik-research-authority.socket
echo "installed; no resource delegation is active (policy delegations is empty)"
echo "new group membership applies after the submitter starts a new login session"
install_complete=1
