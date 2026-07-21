from abc import ABC, abstractmethod
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from uuid import uuid4

import frappe
from frappe.model.document import Document


@dataclass(slots=True)
class LoadCounter:
	processed: int = 0
	updated: int = 0
	inserted: int = 0
	unchanged: int = 0
	skipped: int = 0
	failed: int = 0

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


class Loader(ABC):
	def __init__(self) -> None:
		self.counter = LoadCounter()

	@property
	@abstractmethod
	def doctype(self) -> str:
		"""Return the Frappe DocType name.

		Examples:
			"Item Price"
		"""

	@abstractmethod
	def load(self, *args, **kwargs) -> LoadCounter:
		"""Load source records and return the cumulative outcome counters.

		Implementations should pass each source record to method`upsert` so that
		failures are isolated and every attempted record is counted.
		"""

	@abstractmethod
	def get_existing_doc(self, *args, **kwargs) -> Document | None:
		"""Return the matching document, or ``None`` when it does not exist.

		Loaders with a stable document name can look up the document directly.
		DocTypes with generated names, such as Item Price, can instead use a set
		of fields that uniquely identifies the source record.
		"""

	@abstractmethod
	def _upsert(
		self,
		*args,
		**kwargs,
	) -> None:
		"""Insert or update one record and increment the corresponding counter.

		Implementations are responsible for updating counters.
		Failure and processed counts are managed by method`upsert`.
		"""

	def upsert(self, *args, **kwargs) -> None:
		"""Upsert one record in an isolated savepoint and update load counters.

		Errors are rolled back to the savepoint and logged rather than propagated,
		allowing the remaining records to be loaded. Every attempt increments
		``processed``; failed attempts also increment ``failed``.

		Args:
			*args: Positional arguments forwarded to method`_upsert`.
			**kwargs: Keyword arguments forwarded to method`_upsert`.
		"""
		# MariaDB savepoint identifiers cannot start with a digit.
		savepoint = f"sp_{uuid4().hex}"
		frappe.db.savepoint(savepoint)

		try:
			self._upsert(*args, **kwargs)
		except Exception as error:
			self.counter.failed += 1
			traceback = frappe.get_traceback(with_context=True)
			frappe.db.rollback(save_point=savepoint)
			frappe.log_error(message=traceback, title=f"Failed to load {self.doctype}: {error}")
		finally:
			frappe.db.release_savepoint(savepoint)
			self.counter.processed += 1

	def display_counter(self):
		print(self.counter)
