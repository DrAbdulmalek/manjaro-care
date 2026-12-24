#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
gui/winix_cascade.py
====================
تشغيل مهام الصيانة داخل نافذة تقدم Winix (gui/winix_progress.py) بأسلوب
«بطاقة مستقلة لكل مهمة» كما في محادثة التصميم
(docs المصدر: مستودع winix-progress — DEEPSEEK_6pqfpo57gzyqfa4he9_PASTE.md).

لماذا **تتالي** لا تنفيذ متوازٍ؟
    مهام الصيانة في manjaro-care تلمس قفل pacman (الحزم اليتيمة، paccache،
    pacman -Sy...) — تشغيلها المتوازي يسبب تنافساً على القفل. لذلك تبدأ كل
    بطاقة عند انتهاء سابقتها (نجاحاً أو فشلاً أو إلغاءً)، مع بقاء مزايا
    النافذة كاملة لكل مهمة: سجل مستقل قابل للتصدير، إلغاء لكل مهمة (يتخطى
    المهمة ويكمل التالي)، وأزرار الإيقاف المؤقت للتوافق مع مهام المستقبل
    التي تستخدم ctrl.tick_pause().

الاستخدام من أي حوار:
    dlg = run_maintenance_in_winix(parent=self, tasks=selected_tasks)
    dlg.exec_()

المهام duck-typed: أي كائن له .name و.run_fn()‎ التي ترجع tuple[bool, str]
(نفس توقيع MaintenanceTask في gui/oneclick_dialog.py).
"""

from __future__ import annotations

from typing import Any

from core.logger import get_logger
from gui.winix_progress import TaskProgressDialog, TaskSpec

log = get_logger("winix_cascade")


class _Cascade:
    """متحكم التتالي: يبني بطاقة لكل مهمة ويبدأ التالية عند انتهائها."""

    def __init__(self, dlg: TaskProgressDialog, tasks: list[Any]):
        self.dlg = dlg
        self.tasks = tasks
        self.index = 0
        self._recorded: set[str] = set()
        # نتائج كل مهمة بالترتيب: {"task": الاسم, "status": ok|failed|canceled}
        self.results: list[dict] = []
        self.cards: dict[str, object] = {}

    # -------------------------------------------------- التشغيل
    def start_next(self) -> None:
        if self.index >= len(self.tasks):
            log.info("اكتمل التتالي: %d مهمة", len(self.results))
            return
        task = self.tasks[self.index]
        task_id = f"task_{self.index}"
        self.index += 1

        spec = TaskSpec(task_id=task_id, title=task.name,
                        worker_factory=self._wrap(task, task_id))
        # Connect completion handlers before starting the worker: short tasks may
        # finish immediately, and a queued Qt signal emitted before connect is lost.
        card = self.dlg.add_task(spec, start=False)
        self.cards[task_id] = card

        # أي نهاية للبطاقة (نجاح/فشل/إلغاء) تفتح الطريق للمهمة التالية —
        # هوية البطاقة مثبتة في الـlambda لأن _Cascade ليس QObjectاً فلا
        # يملك sender()
        card.worker.finished_ok.connect(
            lambda result, tid=task_id: self._advance(
                tid, "ok" if isinstance(result, dict) and result.get("ok") else "failed")
        )
        card.worker.failed.connect(lambda _err, tid=task_id: self._advance(tid, "failed"))
        card.canceled.connect(lambda _tid, tid=task_id: self._advance(tid, "canceled"))
        card.start()

    def _wrap(self, task: Any, task_id: str):
        """يغلف run_fn الذرّية في توقيع worker_factory الخاص بالوحدة."""

        def worker(emit_log, ctrl):
            ctrl.tick_pause()
            if ctrl.is_canceled():
                return None
            ok, log_text = task.run_fn()
            emit_log("info", log_text)
            # مهام الصيانة ذرّية — التقدم 0 ثم 100 عند الانتهاء
            self.cards[task_id].worker.progress.emit(100 if ok else 0)
            return {"ok": ok, "log": log_text, "task": task.name}

        return worker

    def _advance(self, task_id: str, status: str) -> None:
        """يسجل نتيجة مهمة واحدة (مرة واحدة) ثم يبدأ التالية."""
        if task_id in self._recorded:
            return
        self._recorded.add(task_id)
        self.results.append({"task": self.dlg.cards[task_id].spec.title,
                             "status": status})
        log.info("انتهت «%s» بالحالة %s", self.results[-1]["task"], status)
        self.start_next()


def run_maintenance_in_winix(parent, tasks: list[Any]) -> TaskProgressDialog:
    """يفتح نافذة Winix ويشغل المهام بتتالي بطاقات مستقلة (انظر توثيق الوحدة)."""
    dlg = TaskProgressDialog(parent=parent)
    cascade = _Cascade(dlg, tasks)
    dlg._cascade = cascade  # مرجع للاختبارات وحتى لا يُجمع
    cascade.start_next()
    return dlg


def progress_emitter(dlg: TaskProgressDialog, task_id: str):
    """يرجع دالة `emit_progress(pct)` مربوطة بعامل بطاقة المهمة.

    المراجعة الخارجية (2026-11-30) أكدت أن توقيع `worker_factory` الأرشيفي
    يستقبل حجتين (السجل والتحكم) فلا يستطيع العامل إرسال التقدم من داخله —
    والوصول الموثق الوحيد في تصميم الوحدة هو
    `dlg.cards[task_id].worker.progress.emit(...)`. هذا الجسر يغلفه باسم
    واضح دون لمس الملف الأرشيفي المجمد (حارس SHA-256 في الاختبارات).

    الاستخدام داخل دالة عمل ذات حلقة:
        emit_progress = progress_emitter(dlg, "scan")
        for i, pkg in enumerate(items):
            ...
            emit_progress((i + 1) * 100 // len(items))
    ملاحظة: شريط التقدم والرسم البياني للسرعة يُحدَّثان تلقائياً من
    _on_progress في البطاقة (السرعة = تغير التقدم لكل ثانية).
    """
    def emit_progress(pct) -> None:
        dlg.cards[task_id].worker.progress.emit(int(pct))
    return emit_progress
