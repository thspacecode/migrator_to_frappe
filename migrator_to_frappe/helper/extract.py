from abc import ABC, abstractmethod
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from typing import final

import polars as pl

type PrimaryKey = str | int


@dataclass(frozen=True, slots=True)
class ExtractionChunk:
	"""Select one bounded page from an ordered source dataset."""

	offset: int
	limit: int

	def __post_init__(self) -> None:
		if not isinstance(self.offset, int) or isinstance(self.offset, bool):
			raise TypeError("'offset' must be an integer")
		if not isinstance(self.limit, int) or isinstance(self.limit, bool):
			raise TypeError("'limit' must be an integer")
		if self.offset < 0:
			raise ValueError("'offset' must not be negative")
		if self.limit <= 0:
			raise ValueError("'limit' must be greater than zero")


@dataclass(frozen=True, slots=True, init=False)
class PrimaryKeySelection:
	"""Select an immutable, ordered set of homogeneous primary keys."""

	values: tuple[PrimaryKey, ...]

	def __init__(self, values: Sequence[PrimaryKey]) -> None:
		if isinstance(values, (str, bytes)) or not isinstance(values, Sequence):
			raise TypeError("'values' must be a sequence of primary keys")

		normalized = tuple(values)
		if not normalized:
			raise ValueError("'values' must not be empty")
		if any(isinstance(value, bool) or not isinstance(value, (str, int)) for value in normalized):
			raise TypeError("Primary keys must be strings or integers")
		if any(type(value) is not type(normalized[0]) for value in normalized[1:]):
			raise TypeError("Primary keys must all have the same type")
		if any(isinstance(value, str) and not value for value in normalized):
			raise ValueError("String primary keys must not be empty")
		if len(set(normalized)) != len(normalized):
			raise ValueError("Primary keys must be unique")

		object.__setattr__(self, "values", normalized)


type ExtractBy = ExtractionChunk | PrimaryKeySelection


class Extractor[ResultDF: pl.DataFrame](ABC):
	"""Extract records in a stable primary-key order.

	Concrete extractors must order every returned frame by ``pk_field`` in
	ascending order. Offset pagination is safe only while the source result set
	remains stable; use a source snapshot when records can change during a run.
	"""

	@final
	def iter_chunks(self, chunk_size: int) -> Iterator[ExtractionChunk]:
		"""Yield chunks covering the record count observed at the start."""
		if not isinstance(chunk_size, int) or isinstance(chunk_size, bool):
			raise TypeError("'chunk_size' must be an integer")
		if chunk_size <= 0:
			raise ValueError("'chunk_size' must be greater than zero")

		total_records = self.get_total_records()
		if not isinstance(total_records, int) or isinstance(total_records, bool):
			raise TypeError("'total_records' must be an integer")
		if total_records < 0:
			raise ValueError("'total_records' must not be negative")

		for offset in range(0, total_records, chunk_size):
			yield ExtractionChunk(offset=offset, limit=min(chunk_size, total_records - offset))

	@final
	def extract(self, selection: ExtractBy | None = None) -> ResultDF:
		"""Extract all records or one explicitly selected batch."""
		if selection is None:
			return self.extract_all()
		if isinstance(selection, ExtractionChunk):
			return self.extract_chunk(selection)
		if isinstance(selection, PrimaryKeySelection):
			return self.extract_by_primary_keys(selection)
		raise TypeError("'selection' must be an ExtractionChunk or PrimaryKeySelection")

	@property
	@abstractmethod
	def pk_field(self) -> str:
		"""Return the unique field used for deterministic ordering."""

	@abstractmethod
	def get_total_records(self) -> int:
		"""Return the number of records available for extraction."""

	@abstractmethod
	def extract_all(self) -> ResultDF:
		"""Extract all available records ordered by ``pk_field`` ascending."""

	@abstractmethod
	def extract_chunk(self, chunk: ExtractionChunk) -> ResultDF:
		"""Extract an offset chunk ordered by ``pk_field`` ascending."""

	@abstractmethod
	def extract_by_primary_keys(self, selection: PrimaryKeySelection) -> ResultDF:
		"""Extract selected records ordered by ``pk_field`` ascending."""


class SimpleExtractor[ResultDF: pl.DataFrame](ABC):
	"""Extract a small dataset that does not require batch selection."""

	@final
	def extract(self) -> ResultDF:
		"""Run the extractor through the same public entry point as large sources."""
		return self.extract_all()

	@abstractmethod
	def extract_all(self) -> ResultDF:
		"""Extract all available records."""
