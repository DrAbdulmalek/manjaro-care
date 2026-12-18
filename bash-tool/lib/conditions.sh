#!/usr/bin/env bash
# =============================================================================
# manjaro-care :: lib/conditions.sh
# نظام الشروط (مستلهم من نمط ICondition في optimizerDuck — الفكرة فقط بلا كود):
# لا يُشغَّل أمر حتى تتوفر بيئته. كل أمر يعلن متطلباته، وmc_check_env تتحقق
# منها دفعة واحدة وتفشل برسالة واضحة بدل أخطاء غامضة في منتصف التشغيل.
# =============================================================================
# shellcheck shell=bash

mc_require_cmds() {
  # mc_require_cmds <أمر...> — فشل عند أول أداة مفقودة
  local c missing=""
  for c in "$@"; do
    if ! have "$c"; then
      missing="$missing $c"
    fi
  done
  if [ -n "$missing" ]; then
    err "missing required tools:$missing — install them first (sudo pacman -S$missing)"
    return 1
  fi
  return 0
}

mc_require_systemd() {
  if [ ! -d /run/systemd/system ]; then
    err "systemd is not running — manjaro-care relies on it"
    return 1
  fi
  return 0
}

mc_require_pacman() {
  if [ ! -e /var/lib/pacman/local ]; then
    err "no pacman database (/var/lib/pacman/local) — not an Arch-based system?"
    return 1
  fi
  return 0
}

mc_check_env() {
  # mc_check_env <أمر> — بوابة البيئة لكل أمر؛ تُستدعى من الرئيسي قبل التنفيذ
  local cmd="$1"
  case "$cmd" in
    doctor)
      mc_require_systemd || return 1
      ;;
    fix|clean|update|all)
      mc_require_systemd || return 1
      mc_require_cmds pacman systemctl || return 1
      mc_require_pacman || return 1
      ;;
    sync)
      mc_require_cmds git curl || return 1
      ;;
    history|revert)
      # لا متطلبات خاصة — تعمل أينما وُجدت النسخ
      ;;
    *)
      ;;
  esac
  return 0
}
