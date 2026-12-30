"""Mensajes de luz que entiende la base (USB 03F0:08BE). Ver ../Protocolo.md.

Aquí solo se construyen bytes: no se toca el USB, así que se puede probar sin la base.
"""

from collections.abc import Sequence

VID = 0x03F0
PID = 0x08BE
PAGINA_USO = 0xFF13
USO = 0xFF00  # La interfaz 0 comparte página con uso 0x0001: esa nunca se usa.

TAMANO = 64
LEDS_ANILLO = 21
LEDS_POR_PAGINA = 20
CANTIDAD_BOTONES = 6

COLORES_ORIGINALES = ("#3c0a5a", "#001ec8", "#18fff0", "#c81400", "#f7ad00", "#3cdc14")

# Únicos pares (comando, subcomando) que la app puede enviar. Todo lo demás se rechaza
# antes de llegar al USB; en especial 10-15 y F0-FF, que son de sistema y firmware
# (10 02 reinicia la base).
PERMITIDOS = frozenset({
    (0x40, 0x01),  # brillo del anillo
    (0x42, 0x02),  # aplicar los colores de los botones
    (0x44, 0x01),  # mostrar el cuadro del anillo
    (0x44, 0x02),  # datos del anillo
    (0x44, 0x03),  # preparar los botones
    (0x44, 0x04),  # colores de los botones
})


class ComandoNoPermitido(ValueError):
    """Se intentó enviar algo que no es un comando de luz conocido."""


def validar(paquete: bytes) -> bytes:
    if len(paquete) != TAMANO:
        raise ComandoNoPermitido(f"El mensaje mide {len(paquete)} bytes y debe medir {TAMANO}")
    if (paquete[0], paquete[1]) not in PERMITIDOS:
        raise ComandoNoPermitido(f"Comando bloqueado: {paquete[0]:02x} {paquete[1]:02x}")
    return paquete


def _paquete(*datos: int) -> bytes:
    return validar(bytes(datos).ljust(TAMANO, b"\0"))


def leer_color(texto: str) -> tuple[int, int, int]:
    """'#rrggbb' -> (r, g, b). Lanza ValueError si no tiene ese formato."""
    if not isinstance(texto, str) or len(texto) != 7 or texto[0] != "#":
        raise ValueError(f"Color no válido: {texto!r}")
    if any(c not in "0123456789abcdefABCDEF" for c in texto[1:]):
        raise ValueError(f"Color no válido: {texto!r}")
    return int(texto[1:3], 16), int(texto[3:5], 16), int(texto[5:7], 16)


def _porcentaje(valor: int) -> int:
    return max(0, min(100, int(valor)))


def brillo_anillo(porcentaje: int) -> bytes:
    return _paquete(0x40, 0x01, 0x00, 0x00, round(_porcentaje(porcentaje) * 255 / 100))


def cuadro_anillo(color: str) -> list[bytes]:
    """Un cuadro completo: LED 0-19, LED 20 y la orden de mostrarlo."""
    rgb = leer_color(color)
    return [
        _paquete(0x44, 0x02, 0x00, 0x00, *(rgb * LEDS_POR_PAGINA)),
        _paquete(0x44, 0x02, 0x01, 0x00, *(rgb * (LEDS_ANILLO - LEDS_POR_PAGINA))),
        _paquete(0x44, 0x01, 0x02),
    ]


def colores_botones(modo: str, colores: Sequence[str]) -> tuple[str, ...]:
    """Color de cada botón según el modo: fila de arriba y luego la de abajo."""
    if modo == "apagado":
        return ("#000000",) * CANTIDAD_BOTONES
    if modo == "originales":
        return COLORES_ORIGINALES
    if len(colores) != CANTIDAD_BOTONES:
        raise ValueError(f"Se esperaban {CANTIDAD_BOTONES} colores y llegaron {len(colores)}")
    return tuple(colores)


def botones(modo: str, colores: Sequence[str], brillo: int) -> list[bytes]:
    """Los tres mensajes que cambian los botones. La base los guarda en su memoria.

    No tienen un comando de brillo propio: se atenúa el color. La base ignora el negro
    puro, por eso el apagado se envía como 010101.
    """
    escala = _porcentaje(brillo) / 100
    datos: list[int] = []
    for texto in colores_botones(modo, colores):
        rgb = [round(canal * escala) for canal in leer_color(texto)]
        datos += rgb if any(rgb) else [1, 1, 1]
    return [
        _paquete(0x44, 0x03, 0x01, 0x01, 0x00, 0x02),
        _paquete(0x44, 0x04, 0x00, 0x00, *datos),
        _paquete(0x42, 0x02, 0x02, 0x00, 0x06),
    ]


def acuse(respuesta: bytes, enviado: bytes) -> bool | None:
    """True si la base aceptó `enviado`, False si lo rechazó, None si habla de otra cosa."""
    if len(respuesta) < 16 or respuesta[0] != 0xFF or respuesta[14:16] != enviado[:2]:
        return None
    return respuesta[1] == 0x01
