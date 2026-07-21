from abc import ABC, abstractmethod
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from enum import StrEnum
from typing import final
from uuid import uuid4

import frappe
import polars as pl
from frappe.model.document import Document


class LoadAction(StrEnum):
	"""Possible outcomes from loading one source record."""

	INSERTED = "inserted"
	UPDATED = "updated"
	UNCHANGED = "unchanged"
	SKIPPED = "skipped"
	FAILED = "failed"


@dataclass(slots=True)
class LoadCounter:
	processed: int = 0
	updated: int = 0
	inserted: int = 0
	unchanged: int = 0
	skipped: int = 0
	failed: int = 0

	def record(self, action: LoadAction) -> None:
		"""Record exactly one terminal outcome."""
		if not isinstance(action, LoadAction):
			raise TypeError("'action' must be a LoadAction")

		self.processed += 1
		match action:
			case LoadAction.INSERTED:
				self.inserted += 1
			case LoadAction.UPDATED:
				self.updated += 1
			case LoadAction.UNCHANGED:
				self.unchanged += 1
			case LoadAction.SKIPPED:
				self.skipped += 1
			case LoadAction.FAILED:
				self.failed += 1

	def merge(self, other: "LoadCounter") -> None:
		"""Add another batch's counters to this counter."""
		if not isinstance(other, LoadCounter):
			raise TypeError("'other' must be a LoadCounter")

		self.processed += other.processed
		self.updated += other.updated
		self.inserted += other.inserted
		self.unchanged += other.unchanged
		self.skipped += other.skipped
		self.failed += other.failed

	def print(self) -> None:
		"""Print the counters as a Markdown table."""
		print(
			"| Metric | Count |\n"
			"| --- | ---: |\n"
			f"| Processed | {self.processed} |\n"
			f"| Updated   | {self.updated} |\n"
			f"| Inserted  | {self.inserted} |\n"
			f"| Unchanged | {self.unchanged} |\n"
			f"| Skipped   | {self.skipped} |\n"
			f"| Failed    | {self.failed} |"
		)


@contextmanager
def frappe_import_mode() -> Iterator[None]:
	"""Set ``frappe.flags.in_import`` for a bounded block and always restore it."""
	previous_in_import = getattr(frappe.flags, "in_import", False)
	try:
		frappe.flags.in_import = True
		yield
	finally:
		frappe.flags.in_import = previous_in_import


@contextmanager
def frappe_transaction() -> Iterator[None]:
	"""Commit the enclosed work on success and roll it back on failure."""
	try:
		yield
		frappe.db.commit()
	except BaseException:
		frappe.db.rollback()
		raise


class Loader[SourceDF: pl.DataFrame](ABC):
	"""Template for loading a DataFrame into one Frappe DocType.

	The base class owns iteration, import mode, per-record savepoints, error
	isolation, and counters. A concrete loader only defines document identity and
	the idempotent upsert operation for one row.
	"""

	@property
	@abstractmethod
	def doctype(self) -> str:
		"""Return the target Frappe DocType name."""

	@abstractmethod
	def get_existing_doc(self, row: dict) -> Document | None:
		"""Return the document matching the source row, if one exists."""

	@abstractmethod
	def _upsert(self, row: dict) -> LoadAction:
		"""Load one row and return its terminal outcome."""

	@final
	def load(self, data: SourceDF) -> LoadCounter:
		"""Load every row and return counters scoped to this call."""
		counter = LoadCounter()
		with frappe_import_mode():
			for row in data.iter_rows(named=True):
				counter.record(self.upsert(row))
		return counter

	@final
	def upsert(self, row: dict) -> LoadAction:
		"""Load one row in an isolated savepoint.

		A row failure is rolled back and logged, then represented as
		``LoadAction.FAILED`` so the remaining batch can continue.
		"""
		savepoint = f"sp_{uuid4().hex}"
		frappe.db.savepoint(savepoint)

		try:
			action = self._upsert(row)
			if not isinstance(action, LoadAction):
				raise TypeError(f"{type(self).__name__}._upsert() must return a LoadAction")
		except Exception:
			traceback = frappe.get_traceback(with_context=True)
			frappe.db.rollback(save_point=savepoint)
			frappe.log_error(message=traceback, title=f"Failed to load {self.doctype}")
			return LoadAction.FAILED
		finally:
			frappe.db.release_savepoint(savepoint)

		return action
