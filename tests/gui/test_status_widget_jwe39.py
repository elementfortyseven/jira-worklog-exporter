"""Tests for StatusWidget -- JWE-39 export footer restyle."""

from __future__ import annotations

import pytest
from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QFontInfo, QIcon, QImage, QTextBlockFormat

from jwe.gui.theme.tokens import Accent, Status, Text
from jwe.gui.widgets.status import StatusWidget


def _line_colors(widget: StatusWidget) -> list[str]:
    """Foreground colour (lower-case #rrggbb) of each log line's first fragment."""
    colors: list[str] = []
    block = widget.log_panel.document().begin()
    while block.isValid():
        fragment = block.begin().fragment()
        colors.append(fragment.charFormat().foreground().color().name())
        block = block.next()
    return colors


def _icon_image(icon: QIcon, size: int, mode: QIcon.Mode = QIcon.Mode.Normal) -> QImage:
    return icon.pixmap(size, size, mode).toImage()


def _export_btn_at_right(widget: StatusWidget) -> bool:
    row = widget._main_row
    return row.indexOf(widget.export_btn) == row.count() - 1


@pytest.fixture
def widget(qtbot) -> StatusWidget:
    w = StatusWidget()
    qtbot.addWidget(w)
    w.show()
    qtbot.waitExposed(w)
    return w


# ---------------------------------------------------------------------------
# Widget-level objectName
# ---------------------------------------------------------------------------


class TestExportFooterObjectName:
    def test_widget_objectname(self, widget: StatusWidget) -> None:
        assert widget.objectName() == "exportFooter"


# ---------------------------------------------------------------------------
# Button objectNames
# ---------------------------------------------------------------------------


class TestButtonObjectNames:
    def test_export_btn_has_primary_objectname(self, widget: StatusWidget) -> None:
        assert widget.export_btn.objectName() == "primaryBtn"

    def test_cancel_btn_has_ghost_objectname(self, widget: StatusWidget) -> None:
        assert widget.cancel_btn.objectName() == "ghostBtn"


# ---------------------------------------------------------------------------
# Counter subwidget structure
# ---------------------------------------------------------------------------


class TestCounterStructure:
    def test_has_issue_counter(self, widget: StatusWidget) -> None:
        assert hasattr(widget, "_issue_counter")

    def test_has_worklog_counter(self, widget: StatusWidget) -> None:
        assert hasattr(widget, "_worklog_counter")

    def test_issue_counter_num_lbl_objectname(self, widget: StatusWidget) -> None:
        assert widget._issue_counter.num_lbl.objectName() == "counterN"

    def test_issue_counter_unit_lbl_objectname(self, widget: StatusWidget) -> None:
        assert widget._issue_counter.unit_lbl.objectName() == "counterL"

    def test_worklog_counter_num_lbl_objectname(self, widget: StatusWidget) -> None:
        assert widget._worklog_counter.num_lbl.objectName() == "counterN"

    def test_worklog_counter_unit_lbl_objectname(self, widget: StatusWidget) -> None:
        assert widget._worklog_counter.unit_lbl.objectName() == "counterL"

    def test_issue_label_alias_matches_counter_num_lbl(
        self, widget: StatusWidget
    ) -> None:
        assert widget.issue_label is widget._issue_counter.num_lbl

    def test_worklog_label_alias_matches_counter_num_lbl(
        self, widget: StatusWidget
    ) -> None:
        assert widget.worklog_label is widget._worklog_counter.num_lbl


# ---------------------------------------------------------------------------
# Counter updates via on_progress_updated
# ---------------------------------------------------------------------------


class TestCounterUpdates:
    def test_issue_num_updated(self, widget: StatusWidget) -> None:
        widget.on_progress_updated(7, 42)
        assert widget._issue_counter.num_lbl.text() == "7"

    def test_worklog_num_updated(self, widget: StatusWidget) -> None:
        widget.on_progress_updated(7, 42)
        assert widget._worklog_counter.num_lbl.text() == "42"

    def test_zero_counts_shown(self, widget: StatusWidget) -> None:
        widget.on_progress_updated(0, 0)
        assert widget._issue_counter.num_lbl.text() == "0"
        assert widget._worklog_counter.num_lbl.text() == "0"

    def test_large_counts_shown(self, widget: StatusWidget) -> None:
        widget.on_progress_updated(1234, 56789)
        assert widget._issue_counter.num_lbl.text() == "1234"
        assert widget._worklog_counter.num_lbl.text() == "56789"


# ---------------------------------------------------------------------------
# Progress bar
# ---------------------------------------------------------------------------


class TestProgressBar:
    def test_progress_bar_objectname(self, widget: StatusWidget) -> None:
        assert widget.progress_bar.objectName() == "exportProgress"

    def test_progress_bar_height(self, widget: StatusWidget) -> None:
        assert widget.progress_bar.maximumHeight() == 6


# ---------------------------------------------------------------------------
# Log panel
# ---------------------------------------------------------------------------


class TestLogPanel:
    def test_log_panel_objectname(self, widget: StatusWidget) -> None:
        assert widget.log_panel.objectName() == "exportLog"


# ---------------------------------------------------------------------------
# Result row new elements
# ---------------------------------------------------------------------------


class TestResultRowElements:
    def test_result_badge_exists(self, widget: StatusWidget) -> None:
        assert hasattr(widget, "_result_badge")

    def test_result_badge_objectname(self, widget: StatusWidget) -> None:
        assert widget._result_badge.objectName() == "resultBadge"

    def test_result_badge_text_is_checkmark(self, widget: StatusWidget) -> None:
        assert widget._result_badge.text() == "✓"

    def test_result_done_label_exists(self, widget: StatusWidget) -> None:
        assert hasattr(widget, "_result_done_label")

    def test_result_done_label_objectname(self, widget: StatusWidget) -> None:
        assert widget._result_done_label.objectName() == "resultDone"

    def test_result_path_label_exists(self, widget: StatusWidget) -> None:
        assert hasattr(widget, "_result_path_label")

    def test_result_path_label_objectname(self, widget: StatusWidget) -> None:
        assert widget._result_path_label.objectName() == "resultPath"

    def test_result_path_label_empty_initially(self, widget: StatusWidget) -> None:
        assert widget._result_path_label.text() == ""


# ---------------------------------------------------------------------------
# show_result_buttons sets path and done label
# ---------------------------------------------------------------------------


class TestShowResultButtons:
    def test_show_result_buttons_sets_path_basename(
        self, widget: StatusWidget
    ) -> None:
        widget.show_result_buttons("/some/dir/jira_worklogs_2026.csv")
        assert widget._result_path_label.text() == "jira_worklogs_2026.csv"

    def test_show_result_buttons_path_is_basename_not_full(
        self, widget: StatusWidget
    ) -> None:
        widget.show_result_buttons("/some/dir/out.csv")
        assert "/" not in widget._result_path_label.text()

    def test_show_result_buttons_sets_done_label_non_empty(
        self, widget: StatusWidget
    ) -> None:
        widget.show_result_buttons("/out.csv")
        assert widget._result_done_label.text() != ""

    def test_show_result_buttons_done_label_is_uppercase(
        self, widget: StatusWidget
    ) -> None:
        widget.show_result_buttons("/out.csv")
        text = widget._result_done_label.text()
        assert text == text.upper()

    def test_path_not_set_before_show_result_buttons(
        self, widget: StatusWidget
    ) -> None:
        # show_result_buttons not called yet — path label must be empty.
        assert widget._result_path_label.text() == ""


# ---------------------------------------------------------------------------
# Idle chip / status_label toggle
# ---------------------------------------------------------------------------


class TestIdleChip:
    def test_idle_chip_hidden_initially(self, widget: StatusWidget) -> None:
        assert not widget._idle_chip.isVisible()

    def test_status_label_visible_initially(self, widget: StatusWidget) -> None:
        assert widget.status_label.isVisible()

    def test_set_export_enabled_true_shows_chip(self, widget: StatusWidget) -> None:
        widget.set_export_enabled(True)
        assert widget._idle_chip.isVisible()

    def test_set_export_enabled_true_hides_status_label(
        self, widget: StatusWidget
    ) -> None:
        widget.set_export_enabled(True)
        assert not widget.status_label.isVisible()

    def test_set_export_enabled_false_hides_chip(self, widget: StatusWidget) -> None:
        widget.set_export_enabled(True)
        widget.set_export_enabled(False)
        assert not widget._idle_chip.isVisible()

    def test_set_export_enabled_false_shows_status_label(
        self, widget: StatusWidget
    ) -> None:
        widget.set_export_enabled(True)
        widget.set_export_enabled(False)
        assert widget.status_label.isVisible()

    def test_idle_chip_ok_variant_when_enabled(self, widget: StatusWidget) -> None:
        widget.set_export_enabled(True)
        assert widget._idle_chip.property("variant") == "ok"

    def test_idle_chip_still_hidden_when_disabled(self, widget: StatusWidget) -> None:
        # Never enabled — chip must stay hidden even after multiple disable calls.
        widget.set_export_enabled(False)
        assert not widget._idle_chip.isVisible()


# ---------------------------------------------------------------------------
# retranslate_ui covers new elements
# ---------------------------------------------------------------------------


class TestRetranslateUiNewElements:
    def test_issue_unit_en(self, widget: StatusWidget) -> None:
        widget.retranslate_ui("en")
        assert widget._issue_counter.unit_lbl.text() == "ISSUES"

    def test_issue_unit_de(self, widget: StatusWidget) -> None:
        widget.retranslate_ui("de")
        assert widget._issue_counter.unit_lbl.text() == "VORGÄNGE"

    def test_worklog_unit_en(self, widget: StatusWidget) -> None:
        widget.retranslate_ui("en")
        assert widget._worklog_counter.unit_lbl.text() == "WORKLOGS"

    def test_worklog_unit_de(self, widget: StatusWidget) -> None:
        widget.retranslate_ui("de")
        assert widget._worklog_counter.unit_lbl.text() == "WORKLOGS"

    def test_retranslate_updates_chip_when_visible(self, widget: StatusWidget) -> None:
        widget.set_export_enabled(True)
        # Chip shows "READY TO EXPORT" in EN (prototype wording); after
        # switching to DE it must update.
        widget.retranslate_ui("de")
        assert widget._idle_chip.isVisible()
        # Chip label is set via set_state, which uppercases.
        from jwe.i18n import t
        expected = t("status.label.ready", "de").upper()
        assert widget._idle_chip._label.text() == expected

    def test_retranslate_does_not_show_chip_when_hidden(
        self, widget: StatusWidget
    ) -> None:
        # Chip is hidden (export not enabled) — retranslate must not show it.
        widget.retranslate_ui("de")
        assert not widget._idle_chip.isVisible()


# ---------------------------------------------------------------------------
# Footer phases (acceptance follow-up): idle / running / done / stopped
# ---------------------------------------------------------------------------


class TestFooterPhaseIdle:
    def test_phase_idle_initially(self, widget: StatusWidget) -> None:
        assert widget.phase == "idle"

    def test_status_label_objectname(self, widget: StatusWidget) -> None:
        assert widget.status_label.objectName() == "footerStatus"

    def test_footer_styled_background_enabled(self, widget: StatusWidget) -> None:
        # Without it Qt never paints the #exportFooter gradient and top border
        # for a Python QWidget subclass (confirmed by an offscreen probe render).
        assert widget.testAttribute(Qt.WidgetAttribute.WA_StyledBackground)

    def test_export_btn_visible_in_idle(self, widget: StatusWidget) -> None:
        assert widget.export_btn.isVisible()

    def test_export_btn_left_in_idle(self, widget: StatusWidget) -> None:
        # Index 0 is the (hidden) counter row, so the button comes first visibly.
        assert widget._main_row.indexOf(widget.export_btn) == 1

    def test_export_btn_large_in_idle(self, widget: StatusWidget) -> None:
        assert widget.export_btn.property("large") is True

    def test_stop_progress_display_returns_to_idle(self, widget: StatusWidget) -> None:
        widget.start_progress_display()
        widget.on_progress_done()
        widget.stop_progress_display()
        assert widget.phase == "idle"
        assert widget._main_row.indexOf(widget.export_btn) == 1
        assert widget.export_btn.property("large") is True
        assert not widget._counter_row.isVisible()


class TestFooterPhaseRunning:
    def test_phase_running_after_start(self, widget: StatusWidget) -> None:
        widget.start_progress_display()
        assert widget.phase == "running"

    def test_export_btn_hidden_while_running(self, widget: StatusWidget) -> None:
        widget.start_progress_display()
        assert not widget.export_btn.isVisible()

    def test_counters_lead_the_main_row(self, widget: StatusWidget) -> None:
        widget.start_progress_display()
        assert widget._main_row.indexOf(widget._counter_row) == 0
        assert widget._counter_row.isVisible()

    def test_cancel_btn_last_in_main_row_while_running(self, widget: StatusWidget) -> None:
        widget.start_progress_display()
        row = widget._main_row
        assert row.indexOf(widget.cancel_btn) == row.count() - 1

    def test_chip_hidden_while_running_even_if_enabled(self, widget: StatusWidget) -> None:
        widget.start_progress_display()
        widget.set_export_enabled(True)
        assert not widget._idle_chip.isVisible()

    def test_status_label_hidden_while_running_even_if_disabled(self, widget: StatusWidget) -> None:
        widget.start_progress_display()
        widget.set_export_enabled(False)
        assert not widget.status_label.isVisible()


class TestFooterPhaseDone:
    @pytest.fixture
    def done(self, widget: StatusWidget) -> StatusWidget:
        widget.start_progress_display()
        widget.on_progress_updated(128, 814)
        widget.on_progress_done()
        return widget

    def test_phase_done_after_success(self, done: StatusWidget) -> None:
        assert done.phase == "done"

    def test_export_btn_visible_after_done(self, done: StatusWidget) -> None:
        assert done.export_btn.isVisible()

    def test_export_btn_right_after_done(self, done: StatusWidget) -> None:
        assert _export_btn_at_right(done)

    def test_export_btn_not_large_after_done(self, done: StatusWidget) -> None:
        assert done.export_btn.property("large") is False

    def test_cancel_hidden_by_on_progress_done(self, done: StatusWidget) -> None:
        # No hide_cancel_btn() call: on_progress_done alone must hide it.
        assert not done.cancel_btn.isVisible()

    def test_progress_bar_full_after_done(self, done: StatusWidget) -> None:
        bar = done.progress_bar
        assert bar.value() == bar.maximum() == 1

    def test_counters_keep_final_values(self, done: StatusWidget) -> None:
        assert done.issue_label.text() == "128"
        assert done.worklog_label.text() == "814"

    def test_chip_hidden_after_done_even_if_enabled(self, done: StatusWidget) -> None:
        done.set_export_enabled(True)
        assert not done._idle_chip.isVisible()

    def test_status_label_shown_after_done_when_disabled(self, done: StatusWidget) -> None:
        done.set_export_enabled(False)
        assert done.status_label.isVisible()

    def test_status_label_hidden_after_done_when_enabled(self, done: StatusWidget) -> None:
        done.set_export_enabled(True)
        assert not done.status_label.isVisible()

    def test_result_buttons_replace_the_log(self, done: StatusWidget) -> None:
        done.show_result_buttons("/tmp/out.csv")
        assert not done.log_panel.isVisible()
        assert done._result_row.isVisible()


class TestFooterPhaseStopped:
    @pytest.fixture
    def stopped(self, widget: StatusWidget) -> StatusWidget:
        widget.start_progress_display()
        widget.on_progress_updated(3, 7)
        widget.on_progress_done(success=False)
        return widget

    def test_phase_stopped_after_failure(self, stopped: StatusWidget) -> None:
        assert stopped.phase == "stopped"

    def test_progress_bar_hidden_when_stopped(self, stopped: StatusWidget) -> None:
        assert not stopped.progress_bar.isVisible()

    def test_progress_bar_not_full_when_stopped(self, stopped: StatusWidget) -> None:
        assert stopped.progress_bar.value() == 0

    def test_log_visible_when_stopped(self, stopped: StatusWidget) -> None:
        assert stopped.log_panel.isVisible()

    def test_export_btn_right_when_stopped(self, stopped: StatusWidget) -> None:
        assert stopped.export_btn.isVisible()
        assert _export_btn_at_right(stopped)

    def test_counters_keep_partial_values_when_stopped(self, stopped: StatusWidget) -> None:
        assert stopped._counter_row.isVisible()
        assert stopped.issue_label.text() == "3"

    def test_result_row_hidden_when_stopped(self, stopped: StatusWidget) -> None:
        assert not stopped._result_row.isVisible()


# ---------------------------------------------------------------------------
# Log colour-coding and counts()
# ---------------------------------------------------------------------------


class TestLogColours:
    @pytest.mark.parametrize(
        "kind, color",
        [
            ("plain", Text.SECONDARY),
            ("accent", Accent.BASE),
            ("muted", Text.TERTIARY),
            ("ok", Status.OK),
            ("error", Status.ERR),
        ],
    )
    def test_kind_sets_line_colour(self, widget: StatusWidget, kind: str, color: str) -> None:
        widget.append_log_line("line", kind)  # type: ignore[arg-type]
        assert _line_colors(widget) == [color.lower()]

    def test_default_kind_is_plain(self, widget: StatusWidget) -> None:
        widget.append_log_line("line")
        assert _line_colors(widget) == [Text.SECONDARY.lower()]

    def test_each_line_keeps_its_own_colour(self, widget: StatusWidget) -> None:
        widget.append_log_line("jql", "accent")
        widget.append_log_line("done", "ok")
        assert _line_colors(widget) == [Accent.BASE.lower(), Status.OK.lower()]

    def test_colours_follow_lines_when_trimmed(self, widget: StatusWidget) -> None:
        widget.append_log_line("first", "accent")
        for i in range(StatusWidget._MAX_LOG_LINES):
            widget.append_log_line(f"plain {i}")
        colors = _line_colors(widget)
        assert len(colors) == StatusWidget._MAX_LOG_LINES
        assert Accent.BASE.lower() not in colors
        assert "first" not in widget.log_panel.toPlainText()

    def test_markup_is_not_interpreted(self, widget: StatusWidget) -> None:
        widget.append_log_line("<b>bold</b> & more", "error")
        assert widget.log_panel.toPlainText() == "<b>bold</b> & more"

    def test_lines_use_fixed_prototype_line_height(self, widget: StatusWidget) -> None:
        # CSS line-height 1.7 is relative to the font size, so the log uses a
        # fixed height of 1.7 x pixel size (Qt's proportional height would be
        # relative to the larger font line spacing).
        widget.append_log_line("a")
        widget.append_log_line("b")
        expected = round(1.7 * QFontInfo(widget.log_panel.font()).pixelSize())
        block = widget.log_panel.document().begin()
        while block.isValid():
            fmt = block.blockFormat()
            assert fmt.lineHeight() == expected
            assert fmt.lineHeightType() == QTextBlockFormat.LineHeightTypes.FixedHeight.value
            block = block.next()

    def test_line_height_helper_matches_font(self, widget: StatusWidget) -> None:
        expected = round(1.7 * QFontInfo(widget.log_panel.font()).pixelSize())
        assert widget.log_panel.line_height_px() == expected

    def test_clear_drops_kept_lines(self, widget: StatusWidget) -> None:
        widget.append_log_line("old 1")
        widget.append_log_line("old 2")
        widget.log_panel.clear()
        widget.append_log_line("new")
        assert widget.log_panel.toPlainText() == "new"

    def test_start_progress_display_drops_old_lines(self, widget: StatusWidget) -> None:
        widget.append_log_line("old", "error")
        widget.start_progress_display()
        widget.append_log_line("new", "accent")
        assert widget.log_panel.toPlainText() == "new"
        assert _line_colors(widget) == [Accent.BASE.lower()]

    def test_log_panel_height_matches_prototype(self, widget: StatusWidget) -> None:
        assert widget.log_panel.maximumHeight() == 96
        assert widget.log_panel.minimumHeight() == 96

    def test_counts_follow_progress(self, widget: StatusWidget) -> None:
        widget.start_progress_display()
        widget.on_progress_updated(4, 9)
        assert widget.counts() == (4, 9)

    def test_counts_reset_on_start(self, widget: StatusWidget) -> None:
        widget.on_progress_updated(4, 9)
        widget.start_progress_display()
        assert widget.counts() == (0, 0)


# ---------------------------------------------------------------------------
# Button icons
# ---------------------------------------------------------------------------


class TestFooterIcons:
    def test_export_btn_has_icon(self, widget: StatusWidget) -> None:
        assert not widget.export_btn.icon().isNull()

    def test_open_csv_btn_has_icon(self, widget: StatusWidget) -> None:
        assert not widget.open_csv_btn.icon().isNull()

    def test_open_folder_btn_has_icon(self, widget: StatusWidget) -> None:
        assert not widget.open_folder_btn.icon().isNull()

    def test_cancel_btn_has_no_icon(self, widget: StatusWidget) -> None:
        assert widget.cancel_btn.icon().isNull()

    def test_play_icon_differs_when_disabled(self, widget: StatusWidget) -> None:
        icon = widget.export_btn.icon()
        normal = _icon_image(icon, 13)
        disabled = _icon_image(icon, 13, QIcon.Mode.Disabled)
        assert normal != disabled

    def test_hover_enter_swaps_csv_icon(self, widget: StatusWidget) -> None:
        before = _icon_image(widget.open_csv_btn.icon(), 14)
        widget.eventFilter(widget.open_csv_btn, QEvent(QEvent.Type.HoverEnter))
        assert _icon_image(widget.open_csv_btn.icon(), 14) != before

    def test_hover_leave_restores_csv_icon(self, widget: StatusWidget) -> None:
        before = _icon_image(widget.open_csv_btn.icon(), 14)
        widget.eventFilter(widget.open_csv_btn, QEvent(QEvent.Type.HoverEnter))
        widget.eventFilter(widget.open_csv_btn, QEvent(QEvent.Type.HoverLeave))
        assert _icon_image(widget.open_csv_btn.icon(), 14) == before

    def test_hover_on_csv_leaves_folder_icon(self, widget: StatusWidget) -> None:
        before = _icon_image(widget.open_folder_btn.icon(), 14)
        widget.eventFilter(widget.open_csv_btn, QEvent(QEvent.Type.HoverEnter))
        assert _icon_image(widget.open_folder_btn.icon(), 14) == before

    def test_hover_enter_swaps_folder_icon(self, widget: StatusWidget) -> None:
        before = _icon_image(widget.open_folder_btn.icon(), 14)
        widget.eventFilter(widget.open_folder_btn, QEvent(QEvent.Type.HoverEnter))
        assert _icon_image(widget.open_folder_btn.icon(), 14) != before

    def test_non_hover_event_keeps_csv_icon(self, widget: StatusWidget) -> None:
        before = _icon_image(widget.open_csv_btn.icon(), 14)
        widget.eventFilter(widget.open_csv_btn, QEvent(QEvent.Type.Leave))
        assert _icon_image(widget.open_csv_btn.icon(), 14) == before
