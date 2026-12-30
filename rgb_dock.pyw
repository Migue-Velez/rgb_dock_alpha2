"""Arranque de la app. Con --bandeja empieza sin mostrar la ventana."""

import ctypes
import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

from dock import bandeja, sistema
from dock.app import App

CARPETA = Path(__file__).resolve().parent


def main() -> None:
    if not sistema.es_la_primera_copia():
        bandeja.mostrar_la_que_ya_esta_abierta()
        return
    logging.basicConfig(level=logging.WARNING, format="%(asctime)s %(levelname)s %(name)s: %(message)s", handlers=[
        RotatingFileHandler(CARPETA / "registro.log", maxBytes=200_000, backupCount=1, encoding="utf-8", delay=True)])
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)  # texto nítido en pantallas con escala
        App(CARPETA / "ajustes.json", Path(__file__).resolve()).ejecutar("--bandeja" not in sys.argv[1:])
    except Exception:
        logging.exception("La app se cerró por un error")
        raise


if __name__ == "__main__":
    main()
