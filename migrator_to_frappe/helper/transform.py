from abc import ABC, abstractmethod

import polars as pl


class Transform(ABC):
	"""Clean and map extracted data into its target shape."""

	@abstractmethod
	def clean_data(self, data: pl.DataFrame) -> pl.DataFrame:
		"""Clean extracted data without changing its source-field mapping."""

	@abstractmethod
	def map_data(self, data: pl.DataFrame) -> pl.DataFrame:
		"""Map cleaned data to the target fields and values."""
