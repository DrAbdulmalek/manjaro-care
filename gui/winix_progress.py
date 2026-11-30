# -*- coding: utf-8 -*-
"""
winix_progress.py — نافذة تقدم مهام بأسلوب Winix Copy (مستلهمة لـ manjaro-care)
مبنية بـ PyQt5 — قابلة للدمج مباشرة في واجهة manjaro-care الرسومية.

المزايا:
  • بطاقة مستقلة لكل مهمة (متعدد المهام في نافذة واحدة)
  • إيقاف مؤقت / استئناف / إلغاء لكل مهمة
  • رسم بياني حي لسرعة المهمة
  • سجل تفصيلي قابل للنسخ والتصدير
  • تغيّر لون البطاقة حسب الحالة (تشغيل/إيقاف/فشل/اكتمال)

الاستخدام البسيط:
    from winix_progress import TaskProgressDialog, TaskSpec

    dlg = TaskProgressDialog(parent=self)
    dlg.add_task(TaskSpec(
        task_id="scan",
        title="فحص النظام",
        worker_factory=lambda emit, ctrl: my_scan_function(emit, ctrl),
    ))
    dlg.exec_()
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional

from PyQt5.QtCore import Qt, QThread, pyqtSignal
from PyQt5.QtGui import QColor, QPainter, QPen
from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QWidget, QLabel,
    QProgressBar, QPushButton, QPlainTextEdit, QScrollArea,
    QApplication, QSizePolicy, QMessageBox,
)


# ---------------------------------------------------------------------------
# حالات المهمة
# ---------------------------------------------------------------------------
class TaskState:
    RUNNING = "running"
    PAUSED = "paused"
    DONE = "done"
    FAILED = "failed"
    CANCELED = "canceled"


_STATE_TEXT = {
    TaskState.RUNNING: "قيد التشغيل",
    TaskState.PAUSED: "متوقف مؤقتاً",
    TaskState.DONE: "اكتمل",
    TaskState.FAILED: "فشل",
    TaskState.CANCELED: "تم الإلغاء",
}

_STATE_COLOR = {
    TaskState.RUNNING: "#2196F3",
    TaskState.PAUSED: "#FFC107",
    TaskState.DONE: "#4CAF50",
    TaskState.FAILED: "#F44336",
    TaskState.CANCELED: "#9E9E9E",
}


# ---------------------------------------------------------------------------
# تعريف المهمة
# ---------------------------------------------------------------------------
@dataclass
class TaskSpec:
    task_id: str
    title: str
    # الدالة المُنفِّذة: تستقبل دالتين:
    #   emit(level, message)   -> لإرسال سجل/تقدم من داخل العمل
    #   ctrl.is_canceled()     -> للتحقق من طلب الإلغاء
    # وترجع قيمة عند الانتهاء
    worker_factory: Callable
    log_lines: List[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# عامل المهمة (يعمل في Thread منفصل)
# ---------------------------------------------------------------------------
class TaskWorker(QThread):
    progress = pyqtSignal(int)          # 0..100
    log = pyqtSignal(str)               # سطر سجل
    speed = pyqtSignal(float)           # عناصر/ثانية
    finished_ok = pyqtSignal(object)    # نتيجة المهمة
    failed = pyqtSignal(str)            # رسالة الخطأ

    def __init__(self, spec: TaskSpec, parent=None):
        super().__init__(parent)
        self.spec = spec
        self._canceled = False
        self._paused = False

    # تحكم
    def cancel(self):
        self._canceled = True

    def set_paused(self, paused: bool):
        self._paused = paused

    def _wait_if_paused(self):
        while self._paused and not self._canceled:
            self.msleep(100)

    # منطقة التنفيذ
    def run(self):
        ctrl = _Control(self)
        try:
            result = self.spec.worker_factory(
                lambda level, msg: self.log.emit(msg), ctrl
            )
            if not self._canceled:
                self.finished_ok.emit(result)
        except Exception as exc:  # noqa: BLE001
            self.failed.emit(str(exc))


class _Control:
    """كائن يُمرَّر للدالة المنفِّذة لتمكين الإلغاء والإيقاف المؤقت."""

    def __init__(self, worker: TaskWorker):
        self._w = worker

    def is_canceled(self) -> bool:
        return self._w._canceled

    def wait_if_paused(self):
        self._w._wait_if_paused()

    def tick_pause(self):
        """استدعِها داخل حلقات العمل الطويلة للاستجابة للإيقاف/الإلغاء."""
        self._w._wait_if_paused()


# ---------------------------------------------------------------------------
# الرسم البياني الحي للسرعة
# ---------------------------------------------------------------------------
class SpeedGraph(QWidget):
    def __init__(self, max_points: int = 120, parent=None):
        super().__init__(parent)
        self.max_points = max_points
        self.points: List[float] = []
        self.setMinimumHeight(48)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def add_point(self, value: float):
        self.points.append(value)
        if len(self.points) > self.max_points:
            self.points.pop(0)
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        rect = self.rect().adjusted(4, 4, -4, -4)
        # خلفية
        painter.fillRect(self.rect(), QColor("#1e1e1e") if self._dark() else QColor("#FAFAFA"))
        if len(self.points) < 2:
            painter.end()
            return
        vmax = max(self.points) or 1.0
        pen = QPen(QColor("#2196F3"), 2)
        painter.setPen(pen)
        step = rect.width() / (self.max_points - 1)
        for i in range(1, len(self.points)):
            x1 = rect.left() + step * (self.max_points - len(self.points) + i - 1)
            x2 = rect.left() + step * (self.max_points - len(self.points) + i)
            y1 = rect.bottom() - (self.points[i - 1] / vmax) * rect.height()
            y2 = rect.bottom() - (self.points[i] / vmax) * rect.height()
            painter.drawLine(int(x1), int(y1), int(x2), int(y2))
        painter.end()

    @staticmethod
    def _dark() -> bool:
        try:
            app = QApplication.instance()
            return app and app.palette().window().color().lightness() < 128
        except Exception:
            return False


# ---------------------------------------------------------------------------
# بطاقة مهمة واحدة
# ---------------------------------------------------------------------------
class TaskCard(QWidget):
    canceled = pyqtSignal(str)

    def __init__(self, spec: TaskSpec, parent=None):
        super().__init__(parent)
        self.spec = spec
        self.state = TaskState.RUNNING
        self._last_count = 0
        self._last_ts = time.monotonic()

        self.worker = TaskWorker(spec)
        self.worker.progress.connect(self._on_progress)
        self.worker.log.connect(self._on_log)
        self.worker.finished_ok.connect(self._on_ok)
        self.worker.failed.connect(self._on_fail)

        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 8)

        # الصف العلوي: العنوان + الحالة
        top = QHBoxLayout()
        self.title_lbl = QLabel(self.spec.title)
        self.title_lbl.setStyleSheet("font-weight: bold;")
        self.state_lbl = QLabel(_STATE_TEXT[self.state])
        self.state_lbl.setStyleSheet(f"color: {_STATE_COLOR[self.state]};")
        top.addWidget(self.title_lbl)
        top.addStretch(1)
        top.addWidget(self.state_lbl)
        layout.addLayout(top)

        # شريط التقدم
        self.bar = QProgressBar()
        self.bar.setRange(0, 100)
        self.bar.setValue(0)
        layout.addWidget(self.bar)

        # الرسم البياني للسرعة
        self.graph = SpeedGraph()
        self.worker.speed.connect(self.graph.add_point)
        layout.addWidget(self.graph)

        # السجل التفصيلي
        self.log_view = QPlainTextEdit()
        self.log_view.setReadOnly(True)
        self.log_view.setMaximumBlockCount(1000)
        self.log_view.setMinimumHeight(80)
        for line in self.spec.log_lines:
            self.log_view.appendPlainText(line)
        layout.addWidget(self.log_view)

        # أزرار التحكم
        btns = QHBoxLayout()
        self.btn_pause = QPushButton("إيقاف مؤقت")
        self.btn_cancel = QPushButton("إلغاء")
        self.btn_export = QPushButton("تصدير السجل")
        btns.addWidget(self.btn_pause)
        btns.addWidget(self.btn_cancel)
        btns.addStretch(1)
        btns.addWidget(self.btn_export)
        layout.addLayout(btns)

        self.btn_pause.clicked.connect(self._toggle_pause)
        self.btn_cancel.clicked.connect(self._cancel)
        self.btn_export.clicked.connect(self._export_log)

        self.setStyleSheet(
            "TaskCard { border: 1px solid #666; border-radius: 6px; }"
        )

    # -------------------------------------------------- أحداث العامل
    def _on_progress(self, value: int):
        self.bar.setValue(value)
        # حساب السرعة تقريبياً من التقدم
        now = time.monotonic()
        delta = now - self._last_ts
        if delta >= 1.0:
            self.worker.speed.emit(max(0, value - self._last_count) / delta)
            self._last_count, self._last_ts = value, now

    def _on_log(self, msg: str):
        self.log_view.appendPlainText(msg)

    def _on_ok(self, result):
        self._set_state(TaskState.DONE)
        self.log_view.appendPlainText("✔ اكتملت المهمة بنجاح.")

    def _on_fail(self, err: str):
        self._set_state(TaskState.FAILED)
        self.log_view.appendPlainText(f"✖ فشلت المهمة: {err}")

    # -------------------------------------------------- تحكم
    def _set_state(self, state: str):
        self.state = state
        self.state_lbl.setText(_STATE_TEXT[state])
        self.state_lbl.setStyleSheet(f"color: {_STATE_COLOR[state]};")
        finished = state in (TaskState.DONE, TaskState.FAILED, TaskState.CANCELED)
        self.btn_pause.setEnabled(not finished)
        self.btn_cancel.setEnabled(not finished)

    def _toggle_pause(self):
        if self.state == TaskState.RUNNING:
            self.worker.set_paused(True)
            self._set_state(TaskState.PAUSED)
            self.btn_pause.setText("استئناف")
        elif self.state == TaskState.PAUSED:
            self.worker.set_paused(False)
            self._set_state(TaskState.RUNNING)
            self.btn_pause.setText("إيقاف مؤقت")

    def _cancel(self):
        self.worker.cancel()
        self._set_state(TaskState.CANCELED)
        self.canceled.emit(self.spec.task_id)

    def _export_log(self):
        from PyQt5.QtWidgets import QFileDialog
        path, _ = QFileDialog.getSaveFileName(
            self, "تصدير السجل", f"{self.spec.task_id}.log", "Log files (*.log);;All files (*)"
        )
        if path:
            with open(path, "w", encoding="utf-8") as f:
                f.write(self.log_view.toPlainText())

    def start(self):
        self.worker.start()

    def is_finished(self) -> bool:
        return self.state in (TaskState.DONE, TaskState.FAILED, TaskState.CANCELED)


# ---------------------------------------------------------------------------
# النافذة الرئيسية (تجمع البطاقات)
# ---------------------------------------------------------------------------
class TaskProgressDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("تقدم عمليات الصيانة")
        self.resize(560, 640)
        self.cards: Dict[str, TaskCard] = {}

        layout = QVBoxLayout(self)
        hint = QLabel("يمكنك إيقاف أي مهمة مؤقتاً أو إلغاؤها بشكل مستقل.")
        hint.setStyleSheet("color: gray;")
        layout.addWidget(hint)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.container = QWidget()
        self.cards_layout = QVBoxLayout(self.container)
        self.cards_layout.addStretch(1)
        self.scroll.setWidget(self.container)
        layout.addWidget(self.scroll)

        bottom = QHBoxLayout()
        self.btn_close = QPushButton("إغلاق")
        self.btn_close.setEnabled(False)
        self.btn_close.clicked.connect(self.close)
        bottom.addStretch(1)
        bottom.addWidget(self.btn_close)
        layout.addLayout(bottom)

    def add_task(self, spec: TaskSpec, start: bool = True) -> TaskCard:
        if spec.task_id in self.cards:
            raise ValueError(f"task_id موجود مسبقاً: {spec.task_id}")
        card = TaskCard(spec)
        card.canceled.connect(self._maybe_close_ready)
        card.worker.finished_ok.connect(self._maybe_close_ready)
        card.worker.failed.connect(self._maybe_close_ready)
        # إدراج البطاقة فوق الـ stretch
        self.cards_layout.insertWidget(self.cards_layout.count() - 1, card)
        self.cards[spec.task_id] = card
        if start:
            card.start()
        return card

    def _maybe_close_ready(self, *_):
        if all(c.is_finished() for c in self.cards.values()):
            self.btn_close.setEnabled(True)

    def closeEvent(self, event):
        # تأكد من إلغاء أي مهمة ما زالت تعمل
        for card in self.cards.values():
            if not card.is_finished():
                card.worker.cancel()
                card.worker.wait(2000)
        super().closeEvent(event)


# ---------------------------------------------------------------------------
# مثال تجريبي مستقل
# ---------------------------------------------------------------------------
def _demo_worker(emit_log, ctrl):
    """مهمة وهمية: عدّ من 0 إلى 100 مع سجلات دورية."""
    import random
    for i in range(101):
        ctrl.tick_pause()
        if ctrl.is_canceled():
            return None
        time.sleep(0.05)
        if i % 10 == 0:
            emit_log("info", f"الخطوة {i}/100")
    return {"scanned": 100}


if __name__ == "__main__":
    import sys
    app = QApplication(sys.argv)
    dlg = TaskProgressDialog()
    dlg.add_task(TaskSpec(task_id="demo", title="فحص تجريبي", worker_factory=_demo_worker))
    dlg.add_task(TaskSpec(task_id="demo2", title="تنظيف تجريبي", worker_factory=_demo_worker))
    dlg.exec_()
