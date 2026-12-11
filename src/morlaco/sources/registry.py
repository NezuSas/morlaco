"""Every source `morlaco update` knows, in the order it updates them."""

from __future__ import annotations

from morlaco import network
from morlaco.sources.base import Source
from morlaco.sources.buses import BusesSource
from morlaco.sources.centrosur import PowerCutsSource
from morlaco.sources.duties import BusDutiesSource
from morlaco.sources.emac import GarbageSource
from morlaco.sources.holidays import HolidayNoticesSource
from morlaco.sources.mobility import MobilitySource
from morlaco.sources.nearby import NearbyPlacesSource
from morlaco.sources.parishes import ParishesSource
from morlaco.sources.pharmacies import DutyPharmaciesSource
from morlaco.sources.rain import RainSource
from morlaco.sources.rural_buses import RuralBusesSource
from morlaco.sources.streets import StreetsSource
from morlaco.sources.tram import TramSource
from morlaco.sources.water import WaterNoticesSource

# A new source is a new class and one more line here.
SOURCE_CLASSES: tuple[type[Source], ...] = (
    GarbageSource,
    PowerCutsSource,
    BusesSource,
    RuralBusesSource,
    BusDutiesSource,
    StreetsSource,
    MobilitySource,
    DutyPharmaciesSource,
    TramSource,
    WaterNoticesSource,
    NearbyPlacesSource,
    HolidayNoticesSource,
    ParishesSource,
    RainSource,
)

SOURCE_KEYS: tuple[str, ...] = tuple(source.key for source in SOURCE_CLASSES)


def create_sources(download: network.Downloader = network.download) -> dict[str, Source]:
    """One instance of each source, by its key."""
    return {source.key: source(download) for source in SOURCE_CLASSES}
