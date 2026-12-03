# Sourced by the supervisor and app.sh. Save the actual prior value before
# each opt-in write, so app.sh can recover even after a supervisor SIGKILL.
KMS_TUNABLE_STATE=/tmp/kobra-ui-kms-tunables

kms_tunable() {
  local action=$1 name=$2 path=$3 record prior
  record=$KMS_TUNABLE_STATE/$name
  case "$action" in
    restore)
      [ -f "$record" ] || return 0
      read -r prior < "$record" || return 1
      printf '%s\n' "$prior" 2>/dev/null > "$path" || return 1
      rm -f "$record"
      ;;
    apply)
      [ "$4" = 1 ] || return 0
      [ -r "$path" ] && [ -w "$path" ] || return 1
      [ ! -e "$record" ] || return 1
      read -r prior < "$path" || return 1
      (umask 077; mkdir -p "$KMS_TUNABLE_STATE" &&
        printf '%s\n' "$prior" > "$record.tmp" &&
        mv -f "$record.tmp" "$record") || return 1
      printf '%s\n' "$5" 2>/dev/null > "$path"
      ;;
  esac
}

kms_tunables() {
  local failed=0
  kms_tunable "$1" compaction /proc/sys/vm/compaction_proactiveness "${KOBRA_VM_COMPACTION_OFF:-0}" 0 ||
    { echo "KMS tunables: $1 failed for vm.compaction_proactiveness" >&2; failed=1; }
  kms_tunable "$1" vblank /sys/module/drm/parameters/vblankoffdelay "${KOBRA_DRM_VBLANK_200:-0}" 200 ||
    { echo "KMS tunables: $1 failed for drm.vblankoffdelay" >&2; failed=1; }
  kms_tunable "$1" budget_usecs /proc/sys/net/core/netdev_budget_usecs "${KOBRA_NETDEV_BUDGET_USECS_2000:-0}" 2000 ||
    { echo "KMS tunables: $1 failed for netdev_budget_usecs" >&2; failed=1; }
  kms_tunable "$1" budget /proc/sys/net/core/netdev_budget "${KOBRA_NETDEV_BUDGET_64:-0}" 64 ||
    { echo "KMS tunables: $1 failed for netdev_budget" >&2; failed=1; }
  if [ "$1" = restore ] && [ -d "$KMS_TUNABLE_STATE" ]; then
    rmdir "$KMS_TUNABLE_STATE" 2>/dev/null || :
  fi
  return "$failed"
}
