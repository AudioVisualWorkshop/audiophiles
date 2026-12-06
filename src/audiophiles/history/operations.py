from __future__ import annotations
from audiophiles.history.models import RenameHistoryEntry
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from audiophiles.filesystem.operations import RenameExecutor

class HistoryManager:
    #Store and retrieve rename history entries

    def __init__(self) -> None:
        self._entries: list[RenameHistoryEntry] = []
        self._redo_entries: list[RenameHistoryEntry] = []

    def record(self, entry: RenameHistoryEntry) -> None:
        #Add a completed rename operation to history
        self._entries.append(entry)

    def get_all(self) -> list[RenameHistoryEntry]:
        #Return all history entries, oldest first
        return list(self._entries)

    def get_latest(self) -> RenameHistoryEntry | None:
        #Return the most recently recorded entry, if available
        if not self._entries:
            return None

        return self._entries[-1]

    def get_latest_redo(self) -> RenameHistoryEntry | None:
        if not self._redo_entries:
            return None

        return self._redo_entries[-1]

    def clear(self) -> None:
        #Clear all stored history entries
        self._entries.clear()
        self._redo_entries.clear()

    def clear_redo(self) -> None:
        self._redo_entries.clear()

    def undo_latest(self, executor: RenameExecutor) -> RenameHistoryEntry:
        #Undo most recently recorded rename operation

        entry = self.get_latest()

        if entry is None:
            raise ValueError("No history available to undo.")

        inverse_plan = entry.create_inverse_plan()

        executor.execute(inverse_plan, record_history = False)

        self._entries.pop()
        self._redo_entries.append(entry)

        return entry

    def redo_latest(self, executor: RenameExecutor) -> RenameHistoryEntry:
        #Redo the most recently undone operation

        entry = self.get_latest_redo()

        if entry is None:
            raise ValueError("No history available to redo.")

        executor.execute(entry.plan, record_history=False)

        self._redo_entries.pop()
        self._entries.append(entry)

        return entry
