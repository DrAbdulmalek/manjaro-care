#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Regression tests for the scanner's read-only orchestration contract."""

from core.module_base import ScanResult
from core.scanner import run_full_scan


class _ProbeModule:
    name = "Synthetic probe"
    slug = "synthetic-probe"

    def __init__(self, *, fail: bool = False) -> None:
        self.fail = fail
        self.scan_calls = 0

    def scan(self) -> ScanResult:
        self.scan_calls += 1
        if self.fail:
            raise RuntimeError("synthetic scan failure")
        return ScanResult(module_name=self.name)

    def preview(self):
        raise AssertionError("run_full_scan must not request a preview")

    def apply(self):
        raise AssertionError("run_full_scan must never apply a system change")


def test_full_scan_calls_only_scan_and_isolates_module_failures() -> None:
    first = _ProbeModule()
    broken = _ProbeModule(fail=True)
    last = _ProbeModule()

    report = run_full_scan([first, broken, last])

    assert [first.scan_calls, broken.scan_calls, last.scan_calls] == [1, 1, 1]
    assert len(report.results) == 3
    assert report.results[0].error is None
    assert report.results[1].error == "synthetic scan failure"
    assert report.results[2].error is None
