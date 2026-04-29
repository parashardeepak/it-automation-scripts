#!/usr/bin/env bash
# ----------------------------------------------------------------------
# hardening_checker.sh
# CIS-aligned baseline checks for Linux servers (Ubuntu/RHEL).
#
# Runs a set of read-only checks and emits a report indicating PASS/FAIL
# for each control. Intended for periodic compliance auditing — does not
# make any changes.
#
# Usage:
#   ./hardening_checker.sh                    # human-readable
#   ./hardening_checker.sh --json             # JSON output
#   ./hardening_checker.sh --output report.txt
# ----------------------------------------------------------------------

set -euo pipefail

OUTPUT=""
JSON=0
PASS=0
FAIL=0
WARN=0
RESULTS=()

while [[ $# -gt 0 ]]; do
    case "$1" in
        --json) JSON=1; shift ;;
        --output) OUTPUT="$2"; shift 2 ;;
        --help|-h)
            grep '^#' "$0" | sed 's/^#//'
            exit 0
            ;;
        *) echo "Unknown arg: $1" >&2; exit 2 ;;
    esac
done

check() {
    local id="$1" desc="$2" status="$3" detail="$4"
    case "$status" in
        PASS) ((PASS++)); colour="\033[32m" ;;
        FAIL) ((FAIL++)); colour="\033[31m" ;;
        WARN) ((WARN++)); colour="\033[33m" ;;
    esac
    if [[ $JSON -eq 1 ]]; then
        RESULTS+=("{\"id\":\"$id\",\"desc\":\"$desc\",\"status\":\"$status\",\"detail\":\"${detail//\"/\\\"}\"}")
    else
        printf "${colour}[%s]\033[0m %-6s %s\n" "$status" "$id" "$desc"
        [[ -n "$detail" ]] && printf "         %s\n" "$detail"
    fi
}

run_checks() {
    # 1.1 - SSH root login disabled
    if grep -Eq '^\s*PermitRootLogin\s+(no|prohibit-password)' /etc/ssh/sshd_config 2>/dev/null; then
        check "SSH-1" "SSH root login disabled" "PASS" ""
    else
        check "SSH-1" "SSH root login disabled" "FAIL" "PermitRootLogin not set to no/prohibit-password"
    fi

    # 1.2 - SSH password authentication disabled
    if grep -Eq '^\s*PasswordAuthentication\s+no' /etc/ssh/sshd_config 2>/dev/null; then
        check "SSH-2" "SSH password authentication disabled" "PASS" ""
    else
        check "SSH-2" "SSH password authentication disabled" "WARN" "Consider key-based auth only"
    fi

    # 2.1 - Firewall enabled
    if command -v ufw >/dev/null && ufw status | grep -q "Status: active"; then
        check "FW-1" "UFW firewall active" "PASS" ""
    elif command -v firewall-cmd >/dev/null && firewall-cmd --state 2>/dev/null | grep -q running; then
        check "FW-1" "firewalld active" "PASS" ""
    else
        check "FW-1" "Host firewall active" "FAIL" "Neither ufw nor firewalld is running"
    fi

    # 3.1 - Automatic updates configured
    if [[ -f /etc/apt/apt.conf.d/20auto-upgrades ]] || \
       systemctl is-enabled dnf-automatic.timer >/dev/null 2>&1; then
        check "PATCH-1" "Automatic updates configured" "PASS" ""
    else
        check "PATCH-1" "Automatic updates configured" "WARN" "No unattended upgrades / dnf-automatic detected"
    fi

    # 4.1 - Password aging
    max_days=$(grep -E '^PASS_MAX_DAYS' /etc/login.defs 2>/dev/null | awk '{print $2}')
    if [[ -n "$max_days" && "$max_days" -le 90 ]]; then
        check "AUTH-1" "PASS_MAX_DAYS <= 90" "PASS" "Currently $max_days"
    else
        check "AUTH-1" "PASS_MAX_DAYS <= 90" "FAIL" "Currently ${max_days:-unset}"
    fi

    # 5.1 - World-writable files in critical paths
    ww=$(find /etc /usr/local/bin -xdev -type f -perm -0002 2>/dev/null | wc -l)
    if [[ "$ww" -eq 0 ]]; then
        check "FS-1" "No world-writable files in /etc, /usr/local/bin" "PASS" ""
    else
        check "FS-1" "No world-writable files in /etc, /usr/local/bin" "FAIL" "$ww file(s) found"
    fi

    # 5.2 - /tmp mounted noexec/nosuid/nodev (best practice)
    if findmnt -no OPTIONS /tmp 2>/dev/null | grep -q "noexec"; then
        check "FS-2" "/tmp mounted with noexec" "PASS" ""
    else
        check "FS-2" "/tmp mounted with noexec" "WARN" "Consider mounting /tmp with noexec,nosuid,nodev"
    fi

    # 6.1 - Auditd installed and running
    if systemctl is-active auditd >/dev/null 2>&1; then
        check "LOG-1" "auditd running" "PASS" ""
    else
        check "LOG-1" "auditd running" "FAIL" "auditd is not active"
    fi

    # 7.1 - Empty password accounts
    empty=$(awk -F: '($2 == "" ) { print $1 }' /etc/shadow 2>/dev/null | wc -l)
    if [[ "$empty" -eq 0 ]]; then
        check "AUTH-2" "No accounts with empty password" "PASS" ""
    else
        check "AUTH-2" "No accounts with empty password" "FAIL" "$empty account(s) with empty password"
    fi

    # 8.1 - UID 0 accounts (only root should have UID 0)
    uid0=$(awk -F: '($3 == 0) { print $1 }' /etc/passwd | grep -v '^root$' || true)
    if [[ -z "$uid0" ]]; then
        check "AUTH-3" "Only root has UID 0" "PASS" ""
    else
        check "AUTH-3" "Only root has UID 0" "FAIL" "Other UID 0: $uid0"
    fi
}

main() {
    if [[ $JSON -eq 0 ]]; then
        echo "==========================================================="
        echo "  Linux Hardening Check  -  $(date)"
        echo "  Host: $(hostname)   OS: $(uname -srm)"
        echo "==========================================================="
    fi

    run_checks

    if [[ $JSON -eq 1 ]]; then
        printf '{"host":"%s","timestamp":"%s","summary":{"pass":%d,"fail":%d,"warn":%d},"results":[%s]}\n' \
            "$(hostname)" "$(date -Iseconds)" "$PASS" "$FAIL" "$WARN" \
            "$(IFS=,; echo "${RESULTS[*]}")"
    else
        echo
        echo "Summary: PASS=$PASS  FAIL=$FAIL  WARN=$WARN"
    fi
}

if [[ -n "$OUTPUT" ]]; then
    main | tee "$OUTPUT"
else
    main
fi

exit $(( FAIL > 0 ? 1 : 0 ))
