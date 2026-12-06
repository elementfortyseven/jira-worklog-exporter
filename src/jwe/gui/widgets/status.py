"""Export footer widget anchored at the bottom of MainWindow (JWE-39 restyle)."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from jwe.gui.widgets.chip import Chip
from jwe.i18n import DEFAULT_LANG, t


class _Counter(QWidget):
    """Stacked accent number + uppercase unit label (JWE-39)."""

    def __init__(self, unit_key: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._unit_key = unit_key

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)

        self.num_lbl = QLabel("0")
        self.num_lbl.setObjectName("counterN")

        self.unit_lbl = QLabel()
        self.unit_lbl.setObjectName("counterL")

        layout.addWidget(self.num_lbl)
        layout.addWidget(self.unit_lbl)

    def update_count(self, n: int, lang: str) -> None:
        self.num_lbl.setText(str(n))
        self.unit_lbl.setText(t(self._unit_key, lang).upper())

    def retranslate(self, lang: str, current_n: int) -> None:
        self.num_lbl.setText(str(current_n))
        self.unit_lbl.setText(t(self._unit_key, lang).upper())


class StatusWidget(QWidget):
    """Export button, cancel, idle chip, counters, progress bar, log, result row."""

    _MAX_LOG_LINES = 50

    cancel_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("exportFooter")
        self._lang: str = DEFAULT_LANG
        self._issues_seen: int = 0
        self._worklogs_written: int = 0
        self._build_ui()

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 12, 16, 12)
        outer.setSpacing(8)

        # Row 1: export button + cancel button + idle chip + status label
        btn_row = QWidget()
        btn_layout = QHBoxLayout(btn_row)
        btn_layout.setContentsMargins(0, 0, 0, 0)
        btn_layout.setSpacing(12)
        self.export_btn = QPushButton()
        self.export_btn.setObjectName("primaryBtn")
        self.export_btn.setEnabled(False)
        btn_layout.addWidget(self.export_btn)
        self.cancel_btn = QPushButton()
        self.cancel_btn.setObjectName("ghostBtn")
        self.cancel_btn.setVisible(False)
        self.cancel_btn.clicked.connect(self.cancel_requested)
        btn_layout.addWidget(self.cancel_btn)
        self._idle_chip = Chip()
        self._idle_chip.setVisible(False)
        btn_layout.addWidget(self._idle_chip)
        self.status_label = QLabel(t("status.label.not_ready", DEFAULT_LANG))
        btn_layout.addWidget(self.status_label, 1)
        outer.addWidget(btn_row)

        # Row 2: counters (hidden until export starts)
        self._counter_row = QWidget()
        counter_layout = QHBoxLayout(self._counter_row)
        counter_layout.setContentsMargins(0, 0, 0, 0)
        counter_layout.setSpacing(22)
        self._issue_counter = _Counter("status.counter.issues_unit")
        self._worklog_counter = _Counter("status.counter.worklogs_unit")
        # Backward-compat aliases: existing tests and MainWindow reference these.
        self.issue_label = self._issue_counter.num_lbl
        self.worklog_label = self._worklog_counter.num_lbl
        counter_layout.addWidget(self._issue_counter)
        counter_layout.addWidget(self._worklog_counter)
        counter_layout.addStretch()
        self._counter_row.setVisible(False)
        outer.addWidget(self._counter_row)

        # Row 3: progress bar (hidden until export starts)
        self.progress_bar = QProgressBar()
        self.progress_bar.setObjectName("exportProgress")
        self.progress_bar.setRange(0, 0)
        self.progress_bar.setTextVisible(False)
        # app.qss rounds the bar and its chunk with 3px (= half of this height);
        # Qt draws no rounding at all for oversized QSS radii such as 999px.
        self.progress_bar.setFixedHeight(6)
        self.progress_bar.setVisible(False)
        outer.addWidget(self.progress_bar)

        # Row 4: log panel (hidden until export starts)
        self.log_panel = QTextEdit()
        self.log_panel.setObjectName("exportLog")
        self.log_panel.setReadOnly(True)
        self.log_panel.setFixedHeight(80)
        self.log_panel.setVisible(False)
        outer.addWidget(self.log_panel)

        # Row 5: result row (hidden until export finishes)
        self._result_row = QWidget()
        result_layout = QHBoxLayout(self._result_row)
        result_layout.setContentsMargins(0, 0, 0, 0)
        result_layout.setSpacing(10)
        self._result_badge = QLabel("✓")
        self._result_badge.setObjectName("resultBadge")
        self._result_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._result_badge.setFixedSize(22, 22)
        self._result_done_label = QLabel()
        self._result_done_label.setObjectName("resultDone")
        self._result_path_label = QLabel()
        self._result_path_label.setObjectName("resultPath")
        self.open_csv_btn = QPushButton()
        self.open_folder_btn = QPushButton()
        result_layout.addWidget(self._result_badge)
        result_layout.addWidget(self._result_done_label)
        result_layout.addWidget(self._result_path_label)
        result_layout.addStretch()
        result_layout.addWidget(self.open_csv_btn)
        result_layout.addWidget(self.open_folder_btn)
        self._result_row.setVisible(False)
        outer.addWidget(self._result_row)

        self.retranslate_ui(DEFAULT_LANG)

    # ------------------------------------------------------------------
    # Public API (called by MainWindow._update_export_btn)
    # ------------------------------------------------------------------

    def set_export_enabled(self, enabled: bool) -> None:
        self.export_btn.setEnabled(enabled)
        self._idle_chip.setVisible(enabled)
        self.status_label.setVisible(not enabled)
        if enabled:
            self._idle_chip.set_state("ok", t("status.ready", self._lang))

    def set_status_text(self, text: str) -> None:
        self.status_label.setText(text)

    # ------------------------------------------------------------------
    # Progress display lifecycle
    # ------------------------------------------------------------------

    def start_progress_display(self) -> None:
        """Show progress widgets, reset values, and start the progress bar marquee."""
        self._issues_seen = 0
        self._worklogs_written = 0
        self._issue_counter.update_count(0, self._lang)
        self._worklog_counter.update_count(0, self._lang)
        self.log_panel.clear()
        self.progress_bar.setRange(0, 0)
        self._counter_row.setVisible(True)
        self.progress_bar.setVisible(True)
        self.log_panel.setVisible(True)
        self.cancel_btn.setEnabled(True)
        self.cancel_btn.setVisible(True)
        self._result_row.setVisible(False)

    def stop_progress_display(self) -> None:
        """Hide all progress widgets and reset content.

        Call this as the first step of _on_export_clicked to reset from any
        previous run before calling start_progress_display().
        """
        self._counter_row.setVisible(False)
        self.progress_bar.setVisible(False)
        self.log_panel.setVisible(False)
        self.progress_bar.setRange(0, 1)
        self.progress_bar.setValue(0)
        self._issues_seen = 0
        self._worklogs_written = 0
        self._issue_counter.update_count(0, self._lang)
        self._worklog_counter.update_count(0, self._lang)
        self.log_panel.clear()
        self.cancel_btn.setVisible(False)
        self._result_row.setVisible(False)

    def on_progress_done(self) -> None:
        """Stop the marquee animation; keep counter and log visible for the user to read."""
        self.progress_bar.setRange(0, 1)
        self.progress_bar.setValue(1)

    def disable_cancel_btn(self) -> None:
        """Disable the cancel button (keep visible) to signal cancellation is pending."""
        self.cancel_btn.setEnabled(False)

    def hide_cancel_btn(self) -> None:
        """Hide the cancel button."""
        self.cancel_btn.setVisible(False)

    def show_result_buttons(self, csv_path: str) -> None:
        """Make the result row visible after a successful export."""
        if csv_path:
            self._result_path_label.setText(Path(csv_path).name)
        self._result_done_label.setText(t("status.result.done", self._lang).upper())
        self._result_row.setVisible(True)

    # ------------------------------------------------------------------
    # Slots wired to ExportWorker signals
    # ------------------------------------------------------------------

    def on_progress_updated(self, issues_seen: int, worklogs_written: int) -> None:
        self._issues_seen = issues_seen
        self._worklogs_written = worklogs_written
        self._issue_counter.update_count(issues_seen, self._lang)
        self._worklog_counter.update_count(worklogs_written, self._lang)

    def append_log_line(self, text: str) -> None:
        """Append *text* to the log panel; keep at most _MAX_LOG_LINES lines."""
        current = self.log_panel.toPlainText()
        lines = current.splitlines() if current else []
        lines.append(text)
        if len(lines) > self._MAX_LOG_LINES:
            lines = lines[-self._MAX_LOG_LINES:]
        self.log_panel.setPlainText("\n".join(lines))
        sb = self.log_panel.verticalScrollBar()
        sb.setValue(sb.maximum())

    # ------------------------------------------------------------------
    # i18n
    # ------------------------------------------------------------------

    def retranslate_ui(self, lang: str) -> None:
        """Update all translatable strings for *lang*."""
        self._lang = lang
        self.export_btn.setText(t("status.btn.export", lang))
        self.cancel_btn.setText(t("status.btn.cancel", lang))
        self.open_csv_btn.setText(t("status.btn.open_csv", lang))
        self.open_folder_btn.setText(t("status.btn.open_folder", lang))
        self._issue_counter.retranslate(lang, self._issues_seen)
        self._worklog_counter.retranslate(lang, self._worklogs_written)
        self._result_done_label.setText(t("status.result.done", lang).upper())
        if self._idle_chip.isVisible():
            self._idle_chip.set_state("ok", t("status.ready", lang))
        # status_label is managed by MainWindow via set_status_text; not retranslated here
