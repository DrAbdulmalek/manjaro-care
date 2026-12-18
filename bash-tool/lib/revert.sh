#!/usr/bin/env bash
# =============================================================================
# manjaro-care :: lib/revert.sh
# مدير التراجع (مستلهم من نظام ChangeSet/RevertStep في optimizerDuck — الأفكار
# فقط بلا أي كود): قبل أي تعديل ملف يُحفظ الأصل في مجلد نسخ لكل تشغيل، مع
# سجل TSV واحد يوثق كل نسخة. التراجع يعيد الملفات بترتيب عكسي (الأحدث أولاً).
#
# الحالة على القرص:
#   /var/lib/manjaro-care/backups/
#     └── <طابع-زمني>-<عملية>/        ← نسخ الشجرة الأصلية (cp -a --parents)
#     journal.tsv                      ← لحظة | تشغيل | الملف | النسخة | الحالة
#
# ملاحظة صلاحيات: المجلد تحت /var/lib فيملكه root — كل الكتابة عبر as_root،
# والقراءة في history عبر as_root أيضاً. للتجارب: MC_BACKUP_ROOT قابل للتجاوز.
# =============================================================================
# shellcheck shell=bash

MC_BACKUP_ROOT="${MC_BACKUP_ROOT:-/var/lib/manjaro-care/backups}"
MC_REVERT_JOURNAL="${MC_BACKUP_ROOT}/journal.tsv"
MC_RUN_TS=""
MC_RUN_ID=""
MC_RUN_DIR=""

_mc_bk_sh() {
  # تنفيذ عبر الجذر عند الحاجة (نفس أسلوب root_sh في common.sh)
  if [ "$(id -u)" = "0" ]; then sh -c "$@"; else sudo sh -c "$@"; fi
}

mc_revert_begin() {
  # mc_revert_begin <اسم العملية> — يفتح مجلد نسخ جديداً لتشغيل واحد.
  # معرّف التشغيل = الطابع + اسم العملية (وهو اسم مجلد النسخ كما في السجل).
  MC_RUN_TS="$(date +%Y%m%d-%H%M%S)"
  MC_RUN_ID="${MC_RUN_TS}-${1}"
  MC_RUN_DIR="${MC_BACKUP_ROOT}/${MC_RUN_ID}"
  _mc_bk_sh 'mkdir -p "$1" && touch "$2"' _ "$MC_RUN_DIR" "$MC_REVERT_JOURNAL" || return 1
  return 0
}

mc_backup_file() {
  # mc_backup_file <ملف...> — نسخة أصلية لكل ملف موجود قبل تعديله + قيد في السجل.
  # الملفات غير الموجودة تُسجَّل بحالة absent ليعرف التراجع ألا يخلق شيئاً.
  [ -n "$MC_RUN_DIR" ] || { err "mc_backup_file: no run opened (call mc_revert_begin first)"; return 1; }
  local f
  for f in "$@"; do
    if _mc_bk_sh 'test -e "$1"' _ "$f"; then
      if _mc_bk_sh 'cp -a --parents "$1" "$2/"' _ "$f" "$MC_RUN_DIR"; then
        _mc_bk_sh 'printf "%s\t%s\t%s\t%s\t%s\n" "$(date +%FT%T)" "$1" "$2" "$3" backup >> "$4"' \
          _ "$MC_RUN_ID" "$f" "${MC_RUN_DIR}${f}" "$MC_REVERT_JOURNAL" \
          && info "backup: $f"
      else
        err "backup failed: $f"
      fi
    else
      _mc_bk_sh 'printf "%s\t%s\t%s\t%s\t%s\n" "$(date +%FT%T)" "$1" "$2" "-" absent >> "$3"' \
        _ "$MC_RUN_ID" "$f" "$MC_REVERT_JOURNAL"
      info "noted absent: $f"
    fi
  done
  return 0
}

mc_revert_run() {
  # mc_revert_run <معرّف-التشغيل> — إعادة ملفات تشغيل واحد بترتيب عكسي
  local run="$1"
  [ -n "$run" ] || { err "usage: revert <run-id> (see: history)"; return 1; }
  local run_dir="${MC_BACKUP_ROOT}/${run}"
  if ! _mc_bk_sh 'test -d "$1"' _ "$run_dir"; then
    err "no such backup run: $run"
    return 1
  fi

  # أسطر هذا التشغيل التي فيها نسخ فعلية — التصفية هنا في bash لا داخل awk
  # (تفادي توسع $2 داخل sh -c)، ثم الاستعادة بالترتيب العكسي
  local all lines=() ts_line r f state
  all="$(_mc_bk_sh 'cat "$1" 2>/dev/null' _ "$MC_REVERT_JOURNAL")"
  while IFS=$'\t' read -r ts_line r f _bak state; do
    [ -n "$ts_line" ] || continue
    { [ "$r" = "$run" ] && [ "$state" = "backup" ]; } && lines+=("${ts_line}"$'\t'"${r}"$'\t'"${f}"$'\t'"${_bak}"$'\t'"${state}")
  done <<< "$all"
  if [ ${#lines[@]} -eq 0 ]; then
    info "run $run has no file backups to restore"
    return 0
  fi

  local n=0 src i
  for (( i=${#lines[@]}-1; i>=0; i-- )); do
    IFS=$'\t' read -r _ts _run f _bak _state <<< "${lines[$i]}"
    [ -n "$f" ] || continue
    src="${MC_BACKUP_ROOT}/${run}${f}"
    if _mc_bk_sh 'test -e "$1"' _ "$src"; then
      if _mc_bk_sh 'mkdir -p "$(dirname "$2")" && cp -a "$1" "$2"' _ "$src" "$f"; then
        ok "restored: $f"
        n=$((n + 1))
      else
        err "restore failed: $f"
      fi
    else
      warn "backup copy missing on disk: $f"
    fi
  done

  # تعليم أسطر هذا التشغيل كـ restored (نسخة مؤقتة ثم استبدال)
  _mc_bk_sh 'awk -F"\t" -v OFS="\t" -v r="$2" "\$2==r && \$5==\"backup\" {\$5=\"restored\"} {print}" "$1" > "$1.tmp" && mv "$1.tmp" "$1"' \
    _ "$MC_REVERT_JOURNAL" "$run"
  info "restore finished ($n file(s)) — run: $run"
  return 0
}

mc_revert_last() {
  # استعادة آخر تشغيل فيه نسخ (أحدث معرّف تشغيل في السجل — الطابع يرتّب نفسه)
  local last
  last="$(_mc_bk_sh 'grep "backup$" "$1" 2>/dev/null | tail -1 | cut -f2' _ "$MC_REVERT_JOURNAL")"
  if [ -z "$last" ]; then
    info "nothing to revert — journal has no backups"
    return 0
  fi
  if ! ask_yes "restore files backed up by run '$last'? (current contents will be replaced)" "n"; then
    info "revert declined"
    return 0
  fi
  mc_revert_run "$last"
}

mc_history() {
  # mc_history [عدد] — عرض آخر النسخ/التراجعات (الأحدث أولاً)
  local n="${1:-20}"
  info "backup root: $MC_BACKUP_ROOT"
  if ! _mc_bk_sh 'test -s "$1"' _ "$MC_REVERT_JOURNAL"; then
    info "journal is empty — no file changes have been backed up yet"
    return 0
  fi
  printf '\n%-20s %-16s %-42s %s\n' "time" "run" "file" "state"
  hr
  _mc_bk_sh 'tail -n "$1" "$2" | tac' _ "$n" "$MC_REVERT_JOURNAL" \
    | while IFS=$'\t' read -r ts run f _bak state; do
        printf '%-20s %-16s %-42s %s\n' "$ts" "$run" "$f" "$state"
      done
  local runs
  runs="$(_mc_bk_sh 'ls -1 "$1" 2>/dev/null | grep -vc journal' _ "$MC_BACKUP_ROOT" | tr -dc '0-9')"
  info "backup runs on disk: ${runs:-0}"
  return 0
}
