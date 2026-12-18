#!/usr/bin/env bash
# =============================================================================
# manjaro-care :: lib/risk.sh
# نظام تصنيف المخاطر (مستلهم من أنماط optimizerDuck — الأفكار فقط، بلا كود):
# كل أمر يُصنَّف safe / caution / expert، ويُعرض مستواه بلون مميز قبل التشغيل
# ليقرر المستخدم وعياً. لا تغيير أي سلوك تنفيذي هنا — تصنيف وعرض فقط.
# =============================================================================
# shellcheck shell=bash

# risk: safe    → قراءة فقط أو أثر يُرجع بلا ألم
# risk: caution → يغيّر النظام لكنه روتيني ويُسأل عنه المستخدم
# risk: expert  → قد يترك النظام بحالة أسوأ إن نُفذ في السياق الخطأ

declare -A MC_RISK_LEVEL=()
declare -A MC_RISK_DESC=()

mc_risk_register() {
  # mc_risk_register <أمر> <safe|caution|expert> <وصف قصير>
  MC_RISK_LEVEL["$1"]="$2"
  MC_RISK_DESC["$1"]="$3"
}

mc_risk_init() {
  mc_risk_register doctor  safe    "فحص صحي — قراءة فقط"
  mc_risk_register sync    safe    "رفع تقارير إلى مستودع خاص"
  mc_risk_register history safe    "عرض سجل النسخ الاحتياطية والتراجعات"
  mc_risk_register fix     caution "إصلاحات — يسأل قبل كل خطوة خطرة"
  mc_risk_register clean   caution "تنظيف — يحذف كاشاً ويتيمات (روتيني)"
  mc_risk_register update  caution "ترقية النظام — تعديل واسع لكن روتيني"
  mc_risk_register revert  caution "استعادة نسخة احتياطية — تستبدل الملفات الحالية"
  mc_risk_register all     expert  "صيانة كاملة: doctor → fix → clean → update"
}

mc_risk_of() { printf '%s' "${MC_RISK_LEVEL["$1"]:-unknown}"; }

mc_risk_color() {
  # يطبع اسم متغير اللون المناسب للمستوى (للاستخدام مع ${!var})
  case "$1" in
    safe)    printf 'C_GREEN' ;;
    caution) printf 'C_YELLOW' ;;
    expert)  printf 'C_RED' ;;
    *)       printf 'C_DIM' ;;
  esac
}

mc_risk_banner() {
  # يعرض مستوى مخاطر الأمر الحالي في الطرفية وفي ملخص التقرير
  local cmd="$1" level color desc
  level="$(mc_risk_of "$cmd")"
  desc="${MC_RISK_DESC[$cmd]:-}"
  color="$(mc_risk_color "$level")"
  local label
  case "$level" in
    safe)    label="آمن" ;;
    caution) label="حذر" ;;
    expert)  label="خبير" ;;
    *)       label="غير مصنّف" ;;
  esac
  printf '%s[خطر: %s]%s %s — %s\n' "${!color}" "$label" "$C_RESET" "$cmd" "$desc"
  if [ -n "$MC_SUMMARY" ]; then
    sum_line "risk: **$label** ($level) — $desc"
  fi
  return 0
}

mc_risk_list() {
  # جدول كل الأوامر المصنّفة (للاستخدام في help)
  local c
  for c in doctor sync history fix clean update revert all; do
    [ -n "${MC_RISK_LEVEL[$c]:-}" ] || continue
    printf '  %-8s %s\n' "$c" "${MC_RISK_DESC[$c]}"
  done
}
