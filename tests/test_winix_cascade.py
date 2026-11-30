#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""اختبارات نافذة Winix ومتحكم التتالي (gui/winix_cascade.py).

تعمل بلا شاشة (QT_QPA_PLATFORM=offscreen) مع محاكاة مهام ذرّية فورية.
"""
import hashlib
import os
import threading
import time
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

pytest.importorskip("PyQt5", reason="PyQt5 مطلوبة لاختبارات نافذة Winix")

from PyQt5.QtWidgets import QApplication  # noqa: E402

from gui.winix_cascade import progress_emitter, run_maintenance_in_winix  # noqa: E402
from gui.winix_progress import TaskSpec, TaskState  # noqa: E402

# هاش اللصق الأصلي — يضمن أن نسخة الوحدة داخل manjaro-care حرفية بايت-ببايت
EXPECTED_SHA256 = "0b88e26eb32055e8310a71c375af3de8a50601bd3ce30e7b3461993631bd1846"


@pytest.fixture(scope="module")
def qapp():
    app = QApplication.instance() or QApplication([])
    yield app


def _pump_until(cond, timeout=10.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        QApplication.processEvents()
        if cond():
            return True
        time.sleep(0.01)
    return False


class FakeTask:
    """مهمة ذرّية وهمية بتوقيع MaintenanceTask (name + run_fn)."""

    def __init__(self, name, gate=None, result=(True, "تم")):
        self.name = name
        self.gate = gate
        self.result = result
        self.ran = False

    def run_fn(self):
        if self.gate is not None:
            # تُحسب المهمة «منفَّذة» فقط بعد اجتياز البوابة — الإلغاء أثناء
            # الانتظار يعني أن مفعّل المهمة لم يصل للتنفيذ الفعلي
            self.gate.wait(timeout=5)
        self.ran = True
        return self.result


def test_module_is_verbatim_archive():
    """نسخة gui/winix_progress.py مطابقة للصق المالك بايت-ببايت."""
    module = Path(__file__).resolve().parent.parent / "gui" / "winix_progress.py"
    assert module.exists()
    assert hashlib.sha256(module.read_bytes()).hexdigest() == EXPECTED_SHA256


def test_cascade_runs_in_order(qapp):
    tasks = [FakeTask("أ"), FakeTask("ب"), FakeTask("ج")]
    dlg = run_maintenance_in_winix(parent=None, tasks=tasks)
    assert _pump_until(lambda: len(dlg._cascade.results) == 3)
    assert [t.name for t in tasks] == ["أ", "ب", "ج"]
    assert all(t.ran for t in tasks)
    assert [r["status"] for r in dlg._cascade.results] == ["ok", "ok", "ok"]


def test_cancel_skips_task_but_cascade_continues(qapp):
    gate = threading.Event()
    tasks = [FakeTask("مسدودة", gate=gate), FakeTask("تالية")]
    dlg = run_maintenance_in_winix(parent=None, tasks=tasks)
    assert _pump_until(lambda: "task_0" in dlg.cards)
    dlg.cards["task_0"]._cancel()          # إلغاء البطاقة الأولى
    assert _pump_until(lambda: tasks[1].ran, timeout=5)
    gate.set()                              # تحرير أي انتظار متبقٍ
    assert _pump_until(lambda: len(dlg._cascade.results) == 2)
    # المهمة الملغاة لم تُسجَّل منجزة، والتتالي كمل المهمة التالية
    assert [r["status"] for r in dlg._cascade.results] == ["canceled", "ok"]
    assert dlg.cards["task_0"].state == TaskState.CANCELED
    assert dlg.cards["task_0"].is_finished()


def test_failed_task_reports_failed(qapp):
    tasks = [FakeTask("متعثرة", result=(False, "فشل وهمي"))]
    dlg = run_maintenance_in_winix(parent=None, tasks=tasks)
    assert _pump_until(lambda: len(dlg._cascade.results) == 1)
    assert dlg._cascade.results[0]["status"] == "failed"


def test_cascade_finishes_after_last_task(qapp):
    tasks = [FakeTask("وحيدة")]
    dlg = run_maintenance_in_winix(parent=None, tasks=tasks)
    assert _pump_until(lambda: dlg.btn_close.isEnabled())
    assert dlg._cascade.index == 1          # لا محاولات إضافية بعد الأخيرة


def test_progress_bridge_moves_bar_and_graph(qapp):
    """جسر progress_emitter يحرك شريط التقدم ويغذي الرسم دون لمس الأرشيف.

    مراجعة خارجية (2026-11-30): توقيع worker_factory الأرشيفي يستقبل حجتين
    فقط — هذا الاختبار يثبت أن النمط الموثق (الوصول لعامل البطاقة عبر
    الجسر) يجعل أهم ميزتين (التقدم + السرعة) تعملان فعلاً.
    """
    gate = threading.Event()
    tasks = [FakeTask("متدفقة", gate=gate)]
    dlg = run_maintenance_in_winix(parent=None, tasks=tasks)
    assert _pump_until(lambda: "task_0" in dlg.cards)
    card = dlg.cards["task_0"]
    emit_progress = progress_emitter(dlg, "task_0")

    emit_progress(30)
    assert _pump_until(lambda: card.bar.value() == 30)
    emit_progress(70)
    assert _pump_until(lambda: card.bar.value() == 70)

    # الرسم: _on_progress يبعث سرعة فقط بفارق >= ثانية — نحاكي مرور ثانية
    card._last_ts = time.monotonic() - 1.2
    emit_progress(90)
    assert _pump_until(lambda: len(card.graph.points) >= 1)

    gate.set()  # إنهاء المهمة وتحرير التتالي
    assert _pump_until(lambda: len(dlg._cascade.results) == 1)


def test_archive_factory_signature_is_two_args(qapp):
    """توثيق قيد الأرشيف: worker_factory تستقبل (emit_log, ctrl) حجتين فقط.

    هذا قيد تصميم في الوحدة الأرشيفية المجمدة (لا عيب فيه) — الطريق الموثق
    للتقدم هو عامل البطاقة، والجسر progress_emitter يوفره باسم واضح.
    """
    calls = []

    def inspector(emit_log, ctrl):
        calls.append((emit_log, ctrl))
        return 2

    dlg = run_maintenance_in_winix(parent=None, tasks=[FakeTask("أ")])
    assert _pump_until(lambda: len(dlg._cascade.results) == 1)
    dlg.add_task(
        TaskSpec(task_id="sig", title="توقيع المصنع", worker_factory=inspector),
        start=True,
    )
    assert _pump_until(lambda: len(calls) == 1)
    assert len(calls[0]) == 2               # emit_log + ctrl — بلا حجة تقدم
