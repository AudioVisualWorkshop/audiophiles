from datetime import datetime
from pathlib import Path
import pytest

from audiophiles.core.rename_plan import RenameOperation, RenamePlan
from audiophiles.history.models import RenameHistoryEntry
from audiophiles.history.operations import HistoryManager
from audiophiles.filesystem.operations import RenameExecutor


def test_history_entry_records_rename_plan(tmp_path):
    source_1 = tmp_path / "Door.wav"
    destination_1 = tmp_path / "SFX_Door.wav"

    source_2 = tmp_path / "Metal.wav"
    destination_2 = tmp_path / "SFX_Metal.wav"

    plan = RenamePlan(
        operations = [
            RenameOperation(source_1, destination_1),
            RenameOperation(source_2, destination_2),
        ]
    )

    timestamp = datetime(2026, 10, 27, 12, 0)
    entry = RenameHistoryEntry(plan=plan, timestamp=timestamp)

    assert entry.plan is plan
    assert entry.timestamp == timestamp
    assert entry.count == 2
    assert entry.renamed_files == [
        (source_1, destination_1),
        (source_2, destination_2),
    ]

def test_history_entry_with_empty_plan(tmp_path):
    plan = RenamePlan(operations = [])
    entry = RenameHistoryEntry(
        plan = plan,
        timestamp = datetime(2026, 10, 27, 12, 0),
    )

    assert entry.count == 0
    assert entry.renamed_files == []


def test_history_manager_records_entries(tmp_path):
    plan = RenamePlan(operations=[])
    entry = RenameHistoryEntry(
        plan = plan,
        timestamp = datetime(2026, 10, 27, 12, 0),
    )

    manager = HistoryManager()
    manager.record(entry)

    assert manager.get_all() == [entry]
    assert manager.get_latest() == entry


def test_history_manager_returns_none_when_empty():
    manager = HistoryManager()

    assert manager.get_all() == []
    assert manager.get_latest() is None


def test_history_manager_returns_copy_of_entries():
    manager = HistoryManager()
    manager.record(
        RenameHistoryEntry(
            plan = RenamePlan(operations = []),
            timestamp = datetime(2026, 10, 27, 12, 0),
        )
    )

    entries = manager.get_all()
    entries.clear()

    assert len(manager.get_all()) == 1


def test_history_manager_clear():
    manager = HistoryManager()
    entry = RenameHistoryEntry(
        plan = RenamePlan(operations = []),
        timestamp = datetime(2026, 10, 27, 12, 0),
    )

    manager.record(entry)

    manager.clear()

    assert manager.get_all() == []
    assert manager.get_latest() is None


def test_history_entry_creates_inverse_plan(tmp_path):
    source_1 = tmp_path / "Door.wav"
    destination_1 = tmp_path / "SFX_Door.wav"

    source_2 = tmp_path / "Metal.wav"
    destination_2 = tmp_path / "SFX_Metal.wav"

    plan = RenamePlan(
        operations = [
        RenameOperation(
            source = source_1,
            destination = destination_1,
        ),
        RenameOperation(
            source = source_2,
            destination = destination_2,
        ),
        ]
    )

    entry = RenameHistoryEntry(
        plan = plan,
        timestamp = datetime(2026, 10, 27, 12, 0),
    )

    inverse_plan = entry.create_inverse_plan()

    assert inverse_plan.operations == [
        RenameOperation(destination_2, source_2),
        RenameOperation(destination_1, source_1),
    ]


def test_history_entry_creates_inverse_plan_for_swap(tmp_path):
    door = tmp_path / "Door.wav"
    metal = tmp_path / "Metal.wav"

    plan = RenamePlan(
        operations = [
        RenameOperation(door, metal),
        RenameOperation(metal, door),
        ]
    )

    entry = RenameHistoryEntry(
        plan = plan,
        timestamp = datetime(2027, 10, 27, 12, 0),
    )

    inverse_plan = entry.create_inverse_plan()

    assert inverse_plan.operations == [
        RenameOperation(door, metal),
        RenameOperation(metal, door),
    ]


def test_history_manager_undo_latest(tmp_path):
    source = tmp_path / "Door.wav"
    destination = tmp_path / "SFX_Door.wav"

    source.write_text("door audio")

    plan = RenamePlan(
        operations = [
            RenameOperation(source, destination),
        ]
    )

    executor = RenameExecutor()
    executor.execute(plan)

    manager = executor.history_manager

    entry = manager.get_latest()

    assert entry is not None
    assert destination.exists()

    undone_entry = manager.undo_latest(executor)

    assert undone_entry is entry
    assert source.exists()
    assert source.read_text() == "door audio"
    assert not destination.exists()
    assert manager.get_all() == []
    assert manager.get_latest_redo() is entry

def test_history_manager_undo_with_empty_history():
    manager = HistoryManager()
    executor = RenameExecutor()

    with pytest.raises(ValueError, match = "No history available."):
        manager.undo_latest(executor)


def test_history_manager_preserves_history_when_undo_fails(tmp_path):
    source = tmp_path / "Door.wav"
    destination = tmp_path / "SFX_Door.wav"

    source.write_text("door audio")

    plan = RenamePlan(
        operations = [
            RenameOperation(source, destination),
        ]
    )

    executor = RenameExecutor()
    executor.execute(plan)

    manager = executor.history_manager
    original_entry = manager.get_latest()

    #Prevent the inverse rename from succeeding

    (tmp_path / "Door.wav").write_text("another file")

    with pytest.raises(ValueError, match = "Invalid rename plan"):
        manager.undo_latest(executor)

    assert manager.get_latest() is original_entry
    assert destination.exists()


def test_history_manager_redo_latest(tmp_path):
    source = tmp_path / "Door.wav"
    destination = tmp_path / "SFX_Door.wav"

    source.write_text("door audio")

    plan = RenamePlan(
        operations = [
            RenameOperation(source, destination),
        ]
    )

    executor = RenameExecutor()
    executor.execute(plan)

    manager = executor.history_manager
    entry = manager.get_latest()

    manager.undo_latest(executor)

    redone_entry = manager.redo_latest(executor)

    assert redone_entry is entry
    assert destination.exists()
    assert destination.read_text() == "door audio"
    assert not source.exists()
    assert manager.get_latest() is entry
    assert manager.get_latest_redo() is None


def test_new_operation_clears_redo_history(tmp_path):
    source = tmp_path / "Door.wav"
    destination = tmp_path / "SFX_Door.wav"

    source.write_text("door audio")

    plan = RenamePlan(
        operations = [
            RenameOperation(source, destination),
        ]
    )

    executor = RenameExecutor()
    executor.execute(plan)

    manager = executor.history_manager

    manager.undo_latest(executor)

    assert manager.get_latest_redo() is not None

    new_destination = tmp_path / "FX_Door.wav"

    new_plan = RenamePlan(
        operations = [
            RenameOperation(source, new_destination),
        ]
    )

    executor.execute(new_plan)

    assert manager.get_latest_redo() is None


def test_history_manager_preserves_redo_history_when_redo_fails(tmp_path):
    source = tmp_path / "Door.wav"
    destination = tmp_path / "SFX_Door.wav"

    source.write_text("door audio")

    plan = RenamePlan(
        operations = [
            RenameOperation(source, destination),
        ]
    )

    executor = RenameExecutor()
    executor.execute(plan)

    manager = executor.history_manager
    entry = manager.get_latest()

    manager.undo_latest(executor)

    #Create another file at the original destination
    destination.write_text("another audio file")

    with pytest.raises(ValueError):
        manager.redo_latest(executor)

    assert manager.get_latest_redo() is entry
    assert source.exists()
    assert destination.exists()
    assert destination.read_text() == "another audio file"


def test_history_manager_redo_with_empty_history():
    executor = RenameExecutor()
    manager = executor.history_manager

    with pytest.raises(ValueError, match = "No history available to redo."):
        manager.redo_latest(executor)


def test_history_manager_clear_removes_undo_and_redo_history(tmp_path):
    source = tmp_path / "Door.wav"
    destination = tmp_path / "SFX_Door.wav"

    source.write_text("door audio")

    plan = RenamePlan(
        operations = [
            RenameOperation(source, destination),
        ]
    )

    executor = RenameExecutor()
    executor.execute(plan)

    manager = executor.history_manager

    manager.undo_latest(executor)

    assert manager.get_latest_redo() is not None

    manager.clear()

    assert manager.get_all() == []
    assert manager.get_latest() is None
    assert manager.get_latest_redo() is None


def test_history_manager_batch_undo_and_redo(tmp_path):
    door = tmp_path / "Door.wav"
    window = tmp_path / "Window.wav"
    footstep = tmp_path / "Footstep.wav"

    renamed_door = tmp_path / "SFX_Door.wav"
    renamed_window = tmp_path / "SFX_Window.wav"
    renamed_footstep = tmp_path / "SFX_Footstep.wav"

    door.write_text("door audio")
    window.write_text("window audio")
    footstep.write_text("footstep audio")

    plan = RenamePlan(
        operations = [
            RenameOperation(door, renamed_door),
            RenameOperation(window, renamed_window),
            RenameOperation(footstep, renamed_footstep),
        ]
    )

    executor = RenameExecutor()
    executor.execute(plan)

    manager = executor.history_manager

    #Verify all files were renamed
    assert renamed_door.exists()
    assert renamed_window.exists()
    assert renamed_footstep.exists()

    #Undo the batch
    manager.undo_latest(executor)

    assert door.exists()
    assert window.exists()
    assert footstep.exists()

    assert not renamed_door.exists()
    assert not renamed_window.exists()
    assert not renamed_footstep.exists()

    #Redo the batch
    manager.redo_latest(executor)

    assert renamed_door.exists()
    assert renamed_window.exists()
    assert renamed_footstep.exists()

    assert not door.exists()
    assert not window.exists()
    assert not footstep.exists()


def test_history_manager_undo_and_redo_swap(tmp_path):
    door = tmp_path / "Door.wav"
    window = tmp_path / "Window.wav"

    door.write_text("door audio")
    window.write_text("window audio")

    plan = RenamePlan(
        operations = [
            RenameOperation(door, window),
            RenameOperation(window, door),
        ]
    )

    executor = RenameExecutor()
    executor.execute(plan)

    manager = executor.history_manager

    #Verify the swap
    assert door.read_text() == "window audio"
    assert window.read_text() == "door audio"

    #Undo the swap
    manager.undo_latest(executor)

    assert door.read_text() == "door audio"
    assert window.read_text() == "window audio"

    #Redo the swap
    manager.redo_latest(executor)

    assert door.read_text() == "window audio"
    assert window.read_text() == "door audio"