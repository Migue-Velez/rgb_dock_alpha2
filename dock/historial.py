"""Combinaciones de luces usadas, para poder volver a ellas. Se guardan en historial.json."""

import json
import logging
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path

from .ajustes import Ajustes, desde_datos, escribir_json

MAXIMO = 14
MAXIMO_FIJADAS = 10  # siempre queda sitio para las recientes

registro = logging.getLogger(__name__)


@dataclass
class Entrada:
    ajustes: Ajustes
    fecha: datetime
    fijada: bool = False


def clave(a: Ajustes) -> tuple:
    """Lo que se ve de una combinación: dos con la misma clave son iguales a la vista."""
    anillo = (a.anillo_modo,
              a.anillo_color.lower() if a.anillo_modo == "color" else None,
              a.anillo_brillo if a.anillo_modo != "apagado" else None)
    botones = (a.botones_modo,
               tuple(c.lower() for c in a.botones_colores) if a.botones_modo == "color" else None,
               a.botones_brillo if a.botones_modo != "apagado" else None)
    return anillo + botones


class Historial:
    """`entradas` va de la más nueva a la más vieja."""

    def __init__(self, ruta: Path):
        self.ruta = ruta
        self.entradas = self._leer()

    def _leer(self) -> list[Entrada]:
        try:
            datos = json.loads(self.ruta.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return []
        except (OSError, ValueError) as fallo:
            registro.warning("No se pudo leer %s: %s", self.ruta.name, fallo)
            return []
        entradas = []
        for dato in datos if isinstance(datos, list) else []:
            try:
                entradas.append(Entrada(desde_datos(dato["ajustes"]), datetime.fromisoformat(dato["fecha"]),
                                        dato.get("fijada") is True))
            except (KeyError, TypeError, ValueError, AttributeError):
                registro.warning("Se omitió una entrada dañada del historial")
        return entradas[:MAXIMO]

    def _guardar(self) -> None:
        try:
            escribir_json(self.ruta, [{"fecha": e.fecha.isoformat(timespec="seconds"), "fijada": e.fijada,
                                       "ajustes": asdict(e.ajustes)} for e in self.entradas])
        except OSError as fallo:
            registro.warning("No se pudo guardar el historial: %s", fallo)

    def registrar(self, ajustes: Ajustes) -> bool:
        """Añade la combinación si es nueva. Si ya estaba, la lista no cambia de orden."""
        if any(clave(e.ajustes) == clave(ajustes) for e in self.entradas):
            return False
        self.entradas.insert(0, Entrada(desde_datos(asdict(ajustes)), datetime.now()))
        while len(self.entradas) > MAXIMO:
            vieja = next(e for e in reversed(self.entradas) if not e.fijada)
            self.entradas.remove(vieja)
        self._guardar()
        return True

    def sobrantes(self, actual: Ajustes) -> list[Entrada]:
        """Lo que borraría `limpiar`: todo menos las fijadas y la combinación en uso."""
        return [e for e in self.entradas if not e.fijada and clave(e.ajustes) != clave(actual)]

    def limpiar(self, actual: Ajustes) -> None:
        borrar = {id(e) for e in self.sobrantes(actual)}
        self.entradas = [e for e in self.entradas if id(e) not in borrar]
        self._guardar()

    def alternar_fijada(self, entrada: Entrada) -> bool:
        """Devuelve False si ya no caben más fijadas."""
        if not entrada.fijada and sum(e.fijada for e in self.entradas) >= MAXIMO_FIJADAS:
            return False
        entrada.fijada = not entrada.fijada
        self._guardar()
        return True
