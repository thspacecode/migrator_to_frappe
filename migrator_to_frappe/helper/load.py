from abc import ABC, abstractmethod
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass

import frappe
from frappe.model.document import Document


@dataclass()
class LoadCounter:
	processed: int = 0
	updated: int = 0
	inserted: int = 0
	unchanged: int = 0
	failed: int = 0


class Loader(ABC):
	def __init__(
		self,
	):
		self.counter = LoadCounter()

	@property
	@abstractmethod
	def doctype(self):
		pass

	@abstractmethod
	def _upsert(
		self,
		key: str,
		*args,
		**kwargs,
	) -> None:
		"""Update counter accordingly"""

	@abstractmethod
	def load(self, *args, **kwargs):
		pass

	def upsert(self, key: str, *args, **kwargs):

		frappe.db.savepoint(key)
		try:
			self._upsert(key, *args, **kwargs)
		except Exception as error:
			self.counter.failed += 1
			traceback = frappe.get_traceback(with_context=True)
			frappe.db.rollback(save_point=key)
			frappe.log_error(message=traceback, title=f"Failed to load {self.doctype}: {error}")
		finally:
			self.counter.processed += 1
