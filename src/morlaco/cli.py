"""Command line: `morlaco update` downloads the sources and writes datos/."""

from __future__ import annotations

import argparse
import json
from abc import ABC, abstractmethod
from collections.abc import Sequence
from datetime import datetime, timezone
from pathlib import Path
from typing import ClassVar

from morlaco import fingerprints
from morlaco.changes import GitRepository, PublishDecision
from morlaco.common import today_in_cuenca
from morlaco.hospital_phones import HospitalPhones
from morlaco.output import DataReader, DataStore
from morlaco.pharmacy_places import PharmacyPlaces
from morlaco.pharmacy_watch import PharmacyWatch
from morlaco.quality import QualityGate
from morlaco.review_report import DataReviewer, report
from morlaco.sources import rain, registry, water
from morlaco.stop_names import StopNames
from morlaco.updater import DerivedFiles, SourceUpdater

DATA_FOLDER = Path("datos")


class UsageError(Exception):
    """The user asked for something that does not exist."""


class Command(ABC):
    """One subcommand of `morlaco`: its arguments and what it does."""

    name: ClassVar[str]
    help: ClassVar[str]

    @abstractmethod
    def add_arguments(self, parser: argparse.ArgumentParser) -> None:
        """Declare the arguments of the command."""

    @abstractmethod
    def run(self, args: argparse.Namespace) -> int:
        """Run the command and return its exit code."""


def _add_data_folder(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--data", type=Path, default=DATA_FOLDER, help="Carpeta de datos.")


class UpdateCommand(Command):
    name = "update"
    help = "Descarga las fuentes y escribe los datos limpios."

    def add_arguments(self, parser: argparse.ArgumentParser) -> None:
        keys = ", ".join(registry.SOURCE_KEYS)
        parser.add_argument(
            "sources",
            metavar="fuente",
            nargs="*",
            help=f"Fuentes a actualizar (por defecto, todas: {keys}).",
        )
        parser.add_argument(
            "--output",
            type=Path,
            default=DATA_FOLDER,
            help="Carpeta de salida (por defecto, datos).",
        )
        parser.add_argument(
            "--skip",
            metavar="fuente",
            nargs="+",
            default=[],
            help="Fuentes a dejar fuera (por ejemplo, las que se bajan desde Cuenca).",
        )
        parser.add_argument(
            "--accept-fewer",
            action="store_true",
            help="Aceptar que una fuente traiga mucho menos que antes (tras comprobarlo).",
        )

    def run(self, args: argparse.Namespace) -> int:
        keys = registry.SOURCE_KEYS
        unknown = [name for name in [*args.sources, *args.skip] if name not in keys]
        if unknown:
            raise UsageError(
                f"fuente desconocida: {', '.join(unknown)} (opciones: {', '.join(keys)})"
            )
        chosen = [name for name in (args.sources or keys) if name not in args.skip]
        store = DataStore(args.output)
        today = today_in_cuenca()
        updater = SourceUpdater(
            registry.create_sources(),
            store,
            guards={
                PharmacyWatch.FILE: PharmacyWatch(store, today).guard,
                PharmacyPlaces.FILE: PharmacyPlaces(store).guard,
                StopNames.FILE: StopNames(store).guard,
                HospitalPhones.FILE: HospitalPhones(store).guard,
            },
            gate=QualityGate(store, chosen if args.accept_fewer else ()).check,
        )
        all_good = updater.update(chosen)
        rebuilt = DerivedFiles(store, today).rebuild()
        return 0 if all_good and rebuilt else 1


class ChangesCommand(Command):
    name = "changes"
    help = "Dice si hay algo que publicar tras actualizar (imprime yes o no)."

    def add_arguments(self, parser: argparse.ArgumentParser) -> None:
        _add_data_folder(parser)
        parser.add_argument(
            "--always", action="store_true", help="Publicar aunque los datos no hayan cambiado."
        )
        parser.add_argument(
            "--message", type=Path, help="Archivo donde escribir el mensaje del commit."
        )

    def run(self, args: argparse.Namespace) -> int:
        decision = PublishDecision(DataReader(args.data), GitRepository(args.data))
        publish = decision.is_needed(args.always)
        if publish and args.message:
            args.message.write_text(decision.message(today_in_cuenca()), encoding="utf-8")
        print("yes" if publish else "no")
        return 0


class FingerprintsCommand(Command):
    name = "fingerprints"
    help = "Escribe datos/huellas.json: qué contiene cada archivo, para no bajarlo dos veces."

    def add_arguments(self, parser: argparse.ArgumentParser) -> None:
        _add_data_folder(parser)

    def run(self, args: argparse.Namespace) -> int:
        fingerprints.write(DataStore(args.data))
        return 0


class WaterNoticesCommand(Command):
    name = "water-notices"
    help = "Lista las notas de cortes de agua que falta revisar (una por línea, JSON)."

    def add_arguments(self, parser: argparse.ArgumentParser) -> None:
        _add_data_folder(parser)

    def run(self, args: argparse.Namespace) -> int:
        reader = DataReader(args.data)
        notices = reader.find_json("agua/avisos.json")
        confirmed = reader.find_json("manual/agua.json")
        for notice in water.pending(notices, confirmed):
            print(json.dumps(notice, ensure_ascii=False))
        return 0


class RainIsOldCommand(Command):
    name = "rain-is-old"
    help = "Dice si hay que volver a leer el pronóstico de lluvia (imprime yes o no)."

    def add_arguments(self, parser: argparse.ArgumentParser) -> None:
        _add_data_folder(parser)

    def run(self, args: argparse.Namespace) -> int:
        forecast = DataReader(args.data).find_json(rain.FILE)
        print("no" if rain.is_fresh(forecast, datetime.now(timezone.utc)) else "yes")
        return 0


class ReviewCommand(Command):
    name = "review"
    help = "Lista lo que se queda viejo: farmacias, avisos que vencen, fuentes que fallan."

    def add_arguments(self, parser: argparse.ArgumentParser) -> None:
        _add_data_folder(parser)
        parser.add_argument(
            "--validation",
            type=Path,
            help="Carpeta con el informe del validador oficial de GTFS (report.json).",
        )

    def run(self, args: argparse.Namespace) -> int:
        today = today_in_cuenca()
        findings = DataReviewer(DataReader(args.data), today, args.validation).review()
        print(report(findings, today), end="")
        return 0


# A new command is a new class and one more line here.
COMMANDS: tuple[Command, ...] = (
    UpdateCommand(),
    ChangesCommand(),
    FingerprintsCommand(),
    WaterNoticesCommand(),
    RainIsOldCommand(),
    ReviewCommand(),
)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="morlaco", description="Datos abiertos de servicios públicos de Cuenca, Ecuador."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)
    for command in COMMANDS:
        subparser = subparsers.add_parser(command.name, help=command.help)
        command.add_arguments(subparser)
        subparser.set_defaults(run=command.run)
    args = parser.parse_args(argv)
    try:
        return args.run(args)
    except UsageError as error:
        parser.error(str(error))
