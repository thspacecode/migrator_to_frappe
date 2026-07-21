from abc import ABC, abstractmethod
from collections.abc import Iterator, Sequence
from dataclasses import dataclass

import polars as pl

type PrimaryKey = str | int


@dataclass(frozen=True, slots=True)
class ExtractionChunk:
	"""Describe one bounded, offset-based extraction operation."""

	offset: int
	limit: int

	def __post_init__(self) -> None:
		if self.offset < 0:
			raise ValueError("'offset' must not be negative")
		if self.limit <= 0:
			raise ValueError("'limit' must be greater than zero")


type PrimaryKeySelection = Sequence[PrimaryKey]


type ExtractBy = ExtractionChunk | PrimaryKeySelection


class Extractor[ResultDF: pl.DataFrame](ABC):
	"""Extract records in a stable primary-key order.

	Concrete extractors must order every returned frame by ``pk_field`` in
	ascending order. The source must remain unchanged while offset chunks are
	being consumed; otherwise offset pagination can skip or repeat records.
	Use a source transaction or snapshot when consistency is required.
	"""

	def iter_chunks(self, chunk_size: int) -> Iterator[ExtractionChunk]:
		"""Yield chunks covering the record count observed at the start.

		Args:
			chunk_size: Maximum number of records in each chunk.
		"""
		if chunk_size <= 0:
			raise ValueError("'chunk_size' must be greater than zero")

		total_records = self.get_total_records()
		if total_records < 0:
			raise ValueError("'total_records' must not be negative")

		for offset in range(0, total_records, chunk_size):
			yield ExtractionChunk(offset=offset, limit=min(chunk_size, total_records - offset))

	@property
	@abstractmethod
	def pk_field(self) -> str:
		"""Return the unique field used for ascending deterministic ordering."""

	@abstractmethod
	def get_total_records(self) -> int:
		"""Return the number of records available for extraction."""

	def extract_by(self, by: ExtractBy) -> ResultDF:
		if isinstance(by, ExtractionChunk):
			return self.extract_chunk(by)
		elif isinstance(by, PrimaryKeySelection):
			return self.extract_by_primary_keys(by)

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
	@abstractmethod
	def extract_all(self) -> ResultDF:
		"""Extract all available records."""
