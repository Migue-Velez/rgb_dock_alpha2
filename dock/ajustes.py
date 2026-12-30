"""Ajustes guardados en ajustes.json, en la raíz del proyecto."""

import json
import logging
import os
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path

from . import protocolo

MODOS_ANILLO = ("color", "apagado", "arcoiris")
MODOS_BOTONES = ("color", "apagado", "originales")

registro = logging.getLogger(__name__)


@dataclass
class Ajustes:
    anillo_modo: str = "color"
    anillo_color: str = "#ffffff"
    anillo_brillo: int = 15
    botones_modo: str = "originales"
    botones_colores: list[str] = field(default_factory=lambda: ["#ffffff"] * protocolo.CANTIDAD_BOTONES)
    botones_brillo: int = 15


def _valido(nombre: str, valor) -> bool:
    if nombre == "anillo_modo":
        return valor in MODOS_ANILLO
    if nombre == "botones_modo":
        return valor in MODOS_BOTONES
    if nombre.endswith("_brillo"):
        return type(valor) is int and 0 <= valor <= 100
    if nombre == "botones_colores":
        return (isinstance(valor, list) and len(valor) == protocolo.CANTIDAD_BOTONES
                and all(_es_color(color) for color in valor))
    return _es_color(valor)


def _es_color(valor) -> bool:
    try:
        protocolo.leer_color(valor)
    except ValueError:
        return False
    return True


def cargar(ruta: Path) -> Ajustes:
    try:
        return desde_datos(json.loads(ruta.read_text(encoding="utf-8")))
    except FileNotFoundError:
        pass
    except (OSError, ValueError) as fallo:
        registro.warning("No se pudo leer %s: %s", ruta.name, fallo)
    return Ajustes()


def desde_datos(datos) -> Ajustes:
    """Lo que falte o no sea válido queda con su valor por defecto."""
    ajustes = Ajustes()
    if isinstance(datos, dict):
        datos = dict(datos)
        if "botones_colores" not in datos and "botones_color" in datos:
            # Formato anterior al 30-12-2026: un solo color para los seis botones.
            datos["botones_colores"] = [datos["botones_color"]] * protocolo.CANTIDAD_BOTONES
        for campo in fields(Ajustes):
            if campo.name in datos and _valido(campo.name, datos[campo.name]):
                valor = datos[campo.name]
                setattr(ajustes, campo.name, list(valor) if isinstance(valor, list) else valor)
    return ajustes


def guardar(ruta: Path, ajustes: Ajustes) -> None:
    escribir_json(ruta, asdict(ajustes))


def escribir_json(ruta: Path, datos) -> None:
    """Escribe en un temporal y lo renombra, para no dejar el archivo a medias."""
    temporal = ruta.with_name(ruta.name + ".tmp")
    temporal.write_text(json.dumps(datos, indent=2), encoding="utf-8")
    os.replace(temporal, ruta)
