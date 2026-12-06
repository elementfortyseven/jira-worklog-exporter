"""Tests for FilterWidget -- Stage 4."""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtCore import QDate, QEvent, QRect, QSettings
from PySide6.QtWidgets import QLineEdit, QToolButton, QWidget

from jwe.gui.widgets.filter import FilterWidget, ProjectChip, _FlowLayout
from jwe.i18n import t

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def widget(qtbot) -> FilterWidget:
    w = FilterWidget()
    qtbot.addWidget(w)
    return w


@pytest.fixture
def isolated_settings(tmp_path: Path) -> QSettings:
    return QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)


# ---------------------------------------------------------------------------
# Field presence
# ---------------------------------------------------------------------------


class TestFieldPresence:
    def test_has_from_date_field(self, widget: FilterWidget) -> None:
        assert hasattr(widget, "from_date")

    def test_has_to_date_field(self, widget: FilterWidget) -> None:
        assert hasattr(widget, "to_date")

    def test_has_project_keys_field(self, widget: FilterWidget) -> None:
        assert hasattr(widget, "project_keys_field")


# ---------------------------------------------------------------------------
# Default values
# ---------------------------------------------------------------------------


class TestDefaultValues:
    def test_from_date_default_is_first_of_current_month(self, widget: FilterWidget) -> None:
        today = QDate.currentDate()
        expected = QDate(today.year(), today.month(), 1)
        assert widget.from_date.date() == expected

    def test_to_date_default_is_last_of_current_month(self, widget: FilterWidget) -> None:
        today = QDate.currentDate()
        first = QDate(today.year(), today.month(), 1)
        expected = first.addMonths(1).addDays(-1)
        assert widget.to_date.date() == expected

    def test_project_keys_default_is_empty(self, widget: FilterWidget) -> None:
        assert widget.project_keys_field.text() == ""


# ---------------------------------------------------------------------------
# is_valid -- date logic
# ---------------------------------------------------------------------------


class TestIsValidDates:
    def test_valid_when_from_equals_to(self, widget: FilterWidget) -> None:
        same_date = QDate(2025, 6, 15)
        widget.from_date.setDate(same_date)
        widget.to_date.setDate(same_date)
        assert widget.is_valid() is True

    def test_valid_when_from_lt_to(self, widget: FilterWidget) -> None:
        widget.from_date.setDate(QDate(2025, 1, 15))
        widget.to_date.setDate(QDate(2025, 1, 20))
        assert widget.is_valid() is True

    def test_invalid_when_from_gt_to(self, widget: FilterWidget) -> None:
        widget.from_date.setDate(QDate(2025, 2, 15))
        widget.to_date.setDate(QDate(2025, 1, 20))
        assert widget.is_valid() is False

    def test_valid_after_correcting_inverted_range(self, widget: FilterWidget) -> None:
        widget.from_date.setDate(QDate(2025, 2, 15))
        widget.to_date.setDate(QDate(2025, 1, 20))
        assert widget.is_valid() is False
        widget.from_date.setDate(QDate(2025, 1, 10))
        assert widget.is_valid() is True


# ---------------------------------------------------------------------------
# is_valid -- project keys
# ---------------------------------------------------------------------------


class TestIsValidProjectKeys:
    def test_valid_when_project_keys_empty(self, widget: FilterWidget) -> None:
        widget.project_keys_field.setText("")
        assert widget.is_valid() is True

    def test_valid_with_single_valid_key(self, widget: FilterWidget) -> None:
        widget.project_keys_field.setText("PROJ")
        assert widget.is_valid() is True

    def test_valid_with_multiple_valid_keys(self, widget: FilterWidget) -> None:
        widget.project_keys_field.setText("PROJ, SUPP")
        assert widget.is_valid() is True

    def test_valid_with_underscore_in_key(self, widget: FilterWidget) -> None:
        widget.project_keys_field.setText("MY_PROJECT")
        assert widget.is_valid() is True

    def test_invalid_when_key_is_lowercase(self, widget: FilterWidget) -> None:
        widget.project_keys_field.setText("proj")
        assert widget.is_valid() is False

    def test_invalid_when_key_starts_with_digit(self, widget: FilterWidget) -> None:
        widget.project_keys_field.setText("1PROJ")
        assert widget.is_valid() is False

    def test_invalid_when_key_contains_hyphen(self, widget: FilterWidget) -> None:
        widget.project_keys_field.setText("MY-PROJECT")
        assert widget.is_valid() is False

    def test_invalid_when_one_key_in_list_is_bad(self, widget: FilterWidget) -> None:
        widget.project_keys_field.setText("PROJ, bad")
        assert widget.is_valid() is False


# ---------------------------------------------------------------------------
# validation_changed signal
# ---------------------------------------------------------------------------


class TestValidationChangedSignal:
    def test_emitted_on_to_date_change(self, qtbot, widget: FilterWidget) -> None:
        with qtbot.waitSignal(widget.validation_changed, timeout=500):
            widget.to_date.setDate(QDate(2025, 3, 20))

    def test_emitted_on_from_date_change(self, qtbot, widget: FilterWidget) -> None:
        with qtbot.waitSignal(widget.validation_changed, timeout=500):
            widget.from_date.setDate(QDate(2025, 1, 15))

    def test_emitted_on_project_keys_change(self, qtbot, widget: FilterWidget) -> None:
        with qtbot.waitSignal(widget.validation_changed, timeout=500):
            widget.project_keys_field.setText("PROJ")


# ---------------------------------------------------------------------------
# QSettings
# ---------------------------------------------------------------------------


class TestQSettings:
    def test_project_keys_roundtrip(
        self, widget: FilterWidget, isolated_settings: QSettings
    ) -> None:
        widget.project_keys_field.setText("PROJ, SUPP")
        widget.save_settings(isolated_settings)
        widget.project_keys_field.setText("")
        widget.load_settings(isolated_settings)
        assert widget.project_keys_field.text() == "PROJ, SUPP"

    def test_from_date_not_saved(self, widget: FilterWidget, isolated_settings: QSettings) -> None:
        widget.from_date.setDate(QDate(2025, 3, 15))
        widget.save_settings(isolated_settings)
        assert isolated_settings.value("filter/from_date") is None

    def test_to_date_not_saved(self, widget: FilterWidget, isolated_settings: QSettings) -> None:
        widget.to_date.setDate(QDate(2025, 3, 15))
        widget.save_settings(isolated_settings)
        assert isolated_settings.value("filter/to_date") is None


# ---------------------------------------------------------------------------
# JWE-36: [invalid] property toggling
# ---------------------------------------------------------------------------


class TestInvalidProperty:
    def test_inverted_date_range_marks_both_dates_invalid(self, widget: FilterWidget) -> None:
        widget.from_date.setDate(QDate(2025, 2, 15))
        widget.to_date.setDate(QDate(2025, 1, 20))
        assert widget.from_date.property("invalid") is True
        assert widget.to_date.property("invalid") is True

    def test_valid_date_range_clears_invalid_on_both_dates(self, widget: FilterWidget) -> None:
        widget.from_date.setDate(QDate(2025, 2, 15))
        widget.to_date.setDate(QDate(2025, 1, 20))  # inverted
        widget.from_date.setDate(QDate(2025, 1, 10))  # now valid
        assert not widget.from_date.property("invalid")
        assert not widget.to_date.property("invalid")

    def test_bad_project_key_format_marks_field_invalid(self, widget: FilterWidget) -> None:
        widget.project_keys_field.setText("bad-key")
        assert widget.project_keys_field.property("invalid") is True

    def test_empty_project_keys_not_marked_invalid(self, widget: FilterWidget) -> None:
        # Empty is valid (no filter); field must not show as invalid.
        widget.project_keys_field.setText("PROJ")
        widget.project_keys_field.setText("")
        assert not widget.project_keys_field.property("invalid")

    def test_no_signal_loop_on_re_polish(self, qtbot, widget: FilterWidget) -> None:
        count: list[None] = []
        widget.validation_changed.connect(lambda: count.append(None))
        widget.from_date.setDate(QDate(2025, 1, 15))
        assert len(count) == 1  # exactly one, not cascading


# ---------------------------------------------------------------------------
# JWE-38 Commit B: project chips
#
# User input is simulated through the entry's own signals (setText +
# textEdited / editingFinished) rather than key events: key and mouse events
# are unreliable on the headless GitLab winrm runner (CLAUDE.md section 9).
# ---------------------------------------------------------------------------


def _type(entry: QLineEdit, text: str) -> None:
    """Simulate the user editing *entry* to *text*."""
    entry.setText(text)
    entry.textEdited.emit(text)


def _finish(entry: QLineEdit) -> None:
    """Simulate Enter or focus loss on *entry*."""
    entry.editingFinished.emit()


@pytest.fixture
def flow(qtbot) -> tuple[QWidget, _FlowLayout, list[QWidget]]:
    """Host widget with a 7px-gap flow layout holding three 40x20 boxes."""
    host = QWidget()
    qtbot.addWidget(host)
    layout = _FlowLayout(host, spacing=7)
    boxes = []
    for _ in range(3):
        box = QWidget()
        box.setFixedSize(40, 20)
        layout.addWidget(box)
        boxes.append(box)
    return host, layout, boxes


class TestFlowLayout:
    # Geometry is driven through setGeometry() directly, so no show() is needed.

    def test_items_stay_on_one_line_when_wide_enough(self, flow) -> None:
        _host, layout, boxes = flow
        layout.setGeometry(QRect(0, 0, 200, 100))
        assert [b.geometry().topLeft().toTuple() for b in boxes] == [(0, 0), (47, 0), (94, 0)]

    def test_items_wrap_when_too_narrow(self, flow) -> None:
        _host, layout, boxes = flow
        layout.setGeometry(QRect(0, 0, 100, 100))
        assert boxes[1].geometry().topLeft().toTuple() == (47, 0)
        assert boxes[2].geometry().topLeft().toTuple() == (0, 27)

    def test_height_for_width_one_line(self, flow) -> None:
        _host, layout, _boxes = flow
        assert layout.heightForWidth(200) == 20

    def test_height_for_width_grows_when_wrapping(self, flow) -> None:
        _host, layout, _boxes = flow
        assert layout.heightForWidth(100) == 47

    def test_has_height_for_width(self, flow) -> None:
        _host, layout, _boxes = flow
        assert layout.hasHeightForWidth()

    def test_minimum_size_is_largest_item(self, flow) -> None:
        _host, layout, _boxes = flow
        assert layout.minimumSize().toTuple() == (40, 20)

    def test_item_at_out_of_range_is_none(self, flow) -> None:
        _host, layout, _boxes = flow
        assert layout.itemAt(3) is None

    def test_take_at_removes_item(self, flow) -> None:
        _host, layout, _boxes = flow
        assert layout.takeAt(0) is not None
        assert layout.count() == 2

    def test_take_at_out_of_range_is_none(self, flow) -> None:
        _host, layout, _boxes = flow
        assert layout.takeAt(5) is None
        assert layout.count() == 3


@pytest.fixture
def chip(qtbot) -> ProjectChip:
    c = ProjectChip("PROJ", 2, "en")
    qtbot.addWidget(c)
    return c


class TestProjectChip:
    def test_object_name(self, chip: ProjectChip) -> None:
        assert chip.objectName() == "projectChip"

    def test_label_shows_key(self, chip: ProjectChip) -> None:
        assert chip.label.text() == "PROJ"

    def test_label_object_name(self, chip: ProjectChip) -> None:
        assert chip.label.objectName() == "projectChipLabel"

    def test_has_remove_button(self, chip: ProjectChip) -> None:
        assert isinstance(chip.remove_btn, QToolButton)
        assert chip.remove_btn.objectName() == "projectChipRemove"

    def test_remove_tooltip_en(self, chip: ProjectChip) -> None:
        assert chip.remove_btn.toolTip() == t("filter.chip.remove", "en", project="PROJ")

    def test_remove_tooltip_de(self, chip: ProjectChip) -> None:
        chip.retranslate_ui("de")
        assert chip.remove_btn.toolTip() == t("filter.chip.remove", "de", project="PROJ")

    def test_remove_accessible_name_matches_tooltip(self, chip: ProjectChip) -> None:
        assert chip.remove_btn.accessibleName() == chip.remove_btn.toolTip()

    def test_click_remove_emits_own_index(self, qtbot, chip: ProjectChip) -> None:
        with qtbot.waitSignal(chip.remove_requested, timeout=500) as blocker:
            chip.remove_btn.click()
        assert blocker.args == [2]

    def test_fixed_height_matches_pill_radius(self, chip: ProjectChip) -> None:
        # app.qss rounds #projectChip with border-radius 12px = half of 24px.
        assert chip.minimumHeight() == chip.maximumHeight() == 24

    def test_valid_key_not_marked_invalid(self, chip: ProjectChip) -> None:
        assert chip.property("invalid") is False

    def test_invalid_key_marked_invalid(self, qtbot) -> None:
        c = ProjectChip("proj", 0)
        qtbot.addWidget(c)
        assert c.property("invalid") is True

    # The filter is called directly: sending a bare QEvent(HoverEnter) to the
    # button would reach QToolButton::event, which casts it to QHoverEvent and
    # crashes (access violation) on the missing hover fields.
    def test_hover_enter_swaps_remove_icon(self, chip: ProjectChip) -> None:
        before = chip.remove_btn.icon().cacheKey()
        chip.eventFilter(chip.remove_btn, QEvent(QEvent.Type.HoverEnter))
        assert chip.remove_btn.icon().cacheKey() != before

    def test_hover_leave_swaps_remove_icon(self, chip: ProjectChip) -> None:
        chip.eventFilter(chip.remove_btn, QEvent(QEvent.Type.HoverEnter))
        hovered = chip.remove_btn.icon().cacheKey()
        chip.eventFilter(chip.remove_btn, QEvent(QEvent.Type.HoverLeave))
        assert chip.remove_btn.icon().cacheKey() != hovered

    def test_other_events_keep_remove_icon(self, chip: ProjectChip) -> None:
        before = chip.remove_btn.icon().cacheKey()
        chip.eventFilter(chip.remove_btn, QEvent(QEvent.Type.Show))
        assert chip.remove_btn.icon().cacheKey() == before


class TestProjectChipsInput:
    def test_has_entry(self, widget: FilterWidget) -> None:
        assert widget.project_chips.entry.objectName() == "projectEntry"

    def test_entry_placeholder(self, widget: FilterWidget) -> None:
        assert widget.project_chips.entry.placeholderText() == t(
            "filter.project_keys.placeholder", "en"
        )

    def test_chips_box_object_name(self, widget: FilterWidget) -> None:
        assert widget.project_chips.chips_box.objectName() == "projectChips"

    def test_field_text_renders_chips_in_order(self, widget: FilterWidget) -> None:
        widget.project_keys_field.setText("PROJ, SUPP")
        assert [c.key for c in widget.project_chips.chips()] == ["PROJ", "SUPP"]
        assert [c.index for c in widget.project_chips.chips()] == [0, 1]

    def test_empty_field_renders_no_chips(self, widget: FilterWidget) -> None:
        widget.project_keys_field.setText("PROJ")
        widget.project_keys_field.setText("")
        assert widget.project_chips.chips() == []
        assert widget.project_chips.chips_box.isHidden()

    def test_non_empty_field_shows_chips_box(self, widget: FilterWidget) -> None:
        widget.project_keys_field.setText("PROJ")
        assert not widget.project_chips.chips_box.isHidden()

    def test_finish_commits_entry(self, widget: FilterWidget) -> None:
        entry = widget.project_chips.entry
        _type(entry, "PROJ")
        _finish(entry)
        assert widget.project_keys_field.text() == "PROJ"
        assert entry.text() == ""
        assert len(widget.project_chips.chips()) == 1

    def test_finish_on_empty_entry_leaves_field_unchanged(
        self, qtbot, widget: FilterWidget
    ) -> None:
        widget.project_keys_field.setText("PROJ")
        with qtbot.assertNotEmitted(widget.project_keys_field.textChanged):
            _finish(widget.project_chips.entry)
        assert widget.project_keys_field.text() == "PROJ"

    def test_comma_commits_entry(self, widget: FilterWidget) -> None:
        entry = widget.project_chips.entry
        _type(entry, "PROJ,")
        assert widget.project_keys_field.text() == "PROJ"
        assert entry.text() == ""

    def test_comma_keeps_remainder_in_entry(self, widget: FilterWidget) -> None:
        entry = widget.project_chips.entry
        _type(entry, "PROJ,SU")
        assert widget.project_keys_field.text() == "PROJ"
        assert entry.text() == "SU"

    def test_pasted_list_commits_all_but_last(self, widget: FilterWidget) -> None:
        entry = widget.project_chips.entry
        _type(entry, "PROJ, SUPP, OPS")
        assert widget.project_keys_field.text() == "PROJ, SUPP"
        assert entry.text() == "OPS"

    def test_typing_without_comma_does_not_commit(self, widget: FilterWidget) -> None:
        _type(widget.project_chips.entry, "PROJ")
        assert widget.project_keys_field.text() == ""
        assert widget.project_chips.chips() == []

    def test_new_key_is_appended(self, widget: FilterWidget) -> None:
        widget.project_keys_field.setText("PROJ")
        entry = widget.project_chips.entry
        _type(entry, "SUPP")
        _finish(entry)
        assert widget.project_keys_field.text() == "PROJ, SUPP"

    def test_duplicate_key_is_not_added(self, qtbot, widget: FilterWidget) -> None:
        widget.project_keys_field.setText("PROJ")
        entry = widget.project_chips.entry
        _type(entry, "PROJ")
        with qtbot.assertNotEmitted(widget.project_keys_field.textChanged):
            _finish(entry)
        assert widget.project_keys_field.text() == "PROJ"
        assert entry.text() == ""

    def test_remove_chip_updates_field(self, widget: FilterWidget) -> None:
        widget.project_keys_field.setText("PROJ, SUPP")
        widget.project_chips.chips()[0].remove_btn.click()
        assert widget.project_keys_field.text() == "SUPP"
        assert [c.key for c in widget.project_chips.chips()] == ["SUPP"]

    def test_remove_last_chip_clears_field(self, widget: FilterWidget) -> None:
        widget.project_keys_field.setText("PROJ")
        widget.project_chips.chips()[0].remove_btn.click()
        assert widget.project_keys_field.text() == ""
        assert widget.project_chips.chips_box.isHidden()

    def test_lowercase_key_is_not_uppercased(self, widget: FilterWidget) -> None:
        entry = widget.project_chips.entry
        _type(entry, "proj")
        _finish(entry)
        assert widget.project_keys_field.text() == "proj"
        assert widget.project_chips.chips()[0].property("invalid") is True


class TestFilterWidgetChips:
    def test_project_keys_field_is_hidden(self, widget: FilterWidget) -> None:
        assert widget.project_keys_field.isHidden()

    def test_has_project_chips(self, widget: FilterWidget) -> None:
        assert widget.project_chips.objectName() == "projectChipsInput"

    def test_chip_commit_emits_validation_changed(self, qtbot, widget: FilterWidget) -> None:
        entry = widget.project_chips.entry
        _type(entry, "PROJ")
        with qtbot.waitSignal(widget.validation_changed, timeout=500):
            _finish(entry)

    def test_typing_without_commit_does_not_emit_validation_changed(
        self, qtbot, widget: FilterWidget
    ) -> None:
        with qtbot.assertNotEmitted(widget.validation_changed):
            _type(widget.project_chips.entry, "PROJ")

    def test_chip_remove_emits_validation_changed(self, qtbot, widget: FilterWidget) -> None:
        widget.project_keys_field.setText("PROJ")
        with qtbot.waitSignal(widget.validation_changed, timeout=500):
            widget.project_chips.chips()[0].remove_btn.click()

    def test_removing_invalid_chip_restores_validity(self, widget: FilterWidget) -> None:
        widget.project_keys_field.setText("PROJ, bad-key")
        assert not widget.is_valid()
        widget.project_chips.chips()[1].remove_btn.click()
        assert widget.is_valid()

    def test_get_project_keys_after_chip_commit(self, widget: FilterWidget) -> None:
        entry = widget.project_chips.entry
        _type(entry, "PROJ, SUPP")
        _finish(entry)
        assert widget.get_project_keys() == ["PROJ", "SUPP"]

    def test_load_settings_renders_chips(
        self, widget: FilterWidget, isolated_settings: QSettings
    ) -> None:
        isolated_settings.setValue("filter/project_keys", "PROJ, SUPP")
        widget.load_settings(isolated_settings)
        assert [c.key for c in widget.project_chips.chips()] == ["PROJ", "SUPP"]

    def test_save_settings_after_chip_commit(
        self, widget: FilterWidget, isolated_settings: QSettings
    ) -> None:
        entry = widget.project_chips.entry
        _type(entry, "PROJ, SUPP")
        _finish(entry)
        widget.save_settings(isolated_settings)
        assert isolated_settings.value("filter/project_keys") == "PROJ, SUPP"

    def test_retranslate_updates_chip_tooltip(self, widget: FilterWidget) -> None:
        widget.project_keys_field.setText("PROJ")
        widget.retranslate_ui("de")
        de_tip = widget.project_chips.chips()[0].remove_btn.toolTip()
        widget.retranslate_ui("en")
        en_tip = widget.project_chips.chips()[0].remove_btn.toolTip()
        assert de_tip == t("filter.chip.remove", "de", project="PROJ")
        assert en_tip == t("filter.chip.remove", "en", project="PROJ")
        assert de_tip != en_tip

    def test_chips_rebuilt_after_retranslate_keep_language(self, widget: FilterWidget) -> None:
        widget.retranslate_ui("de")
        widget.project_keys_field.setText("PROJ")
        tip = widget.project_chips.chips()[0].remove_btn.toolTip()
        assert tip == t("filter.chip.remove", "de", project="PROJ")

    def test_retranslate_updates_entry_placeholder(self, widget: FilterWidget) -> None:
        widget.retranslate_ui("de")
        assert widget.project_chips.entry.placeholderText() == t(
            "filter.project_keys.placeholder", "de"
        )
