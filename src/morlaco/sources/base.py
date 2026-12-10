"""The contract every public data source follows."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Callable
from datetime import date
from typing import ClassVar

from morlaco import network
from morlaco.common import SourceResult


class Source(ABC):
    """Reads one public source and turns it into clean data files.

    The network and the clock are injected, so tests need neither.
    """

    #: Key of the source in estado.json and on the command line. Part of the public contract.
    key: ClassVar[str]

    def __init__(
        self,
        download: network.Downloader = network.download,
        today: Callable[[], date] = date.today,
    ) -> None:
        self._download = download
        self._today = today

    @abstractmethod
    def fetch(self) -> SourceResult:
        """Download the source and return the files to write and a summary."""
