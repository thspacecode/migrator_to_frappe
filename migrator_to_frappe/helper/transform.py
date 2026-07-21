from abc import ABC, abstractmethod
from typing import final

import polars as pl


class Transform[SourceDF: pl.DataFrame, TargetDF: pl.DataFrame](ABC):
	"""Template for the deterministic clean, map, and validate lifecycle."""

	@final
	def transform(self, data: SourceDF) -> TargetDF:
		"""Run transformation stages in their required order."""
		cleaned_data = self.clean_data(data)
		mapped_data = self.map_data(cleaned_data)
		return self.validate_data(mapped_data)

	@abstractmethod
	def clean_data(self, data: SourceDF) -> SourceDF:
		"""Normalize source values without changing their business meaning."""

	@abstractmethod
	def map_data(self, data: SourceDF) -> TargetDF:
		"""Map cleaned source fields and values to the target shape."""

	@abstractmethod
	def validate_data(self, data: TargetDF) -> TargetDF:
		"""Return valid target data or raise for an invalid batch contract."""
