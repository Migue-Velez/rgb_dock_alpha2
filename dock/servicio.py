"""Hilo que mantiene la conexión con la base y le envía las luces."""

import logging
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass

from . import protocolo

# La base vuelve a su arcoíris 1-2 s después del último cuadro, así que hay que repetirlo.
PERIODO_CUADRO = 0.4
REINTENTO = 2.0
# Si el bucle estuvo parado más que esto, el PC estuvo suspendido: se reconecta.
SALTO_SUSPENSION = 10.0

registro = logging.getLogger(__name__)


@dataclass(frozen=True)
class Anillo:
    modo: str  # color | apagado | arcoiris
    color: str
    brillo: int


@dataclass(frozen=True)
class Botones:
    modo: str  # color | apagado | originales
    colores: tuple[str, ...]  # uno por botón
    brillo: int


class Servicio:
    """`al_cambiar(conectada, aviso)` se llama desde el hilo del servicio."""

    def __init__(self, anillo: Anillo, abrir: Callable, al_cambiar: Callable[[bool, str], None]):
        self._anillo = anillo
        self._botones: Botones | None = None
        self._abrir = abrir
        self._al_cambiar = al_cambiar
        self._candado = threading.Lock()
        self._despertar = threading.Event()
        self._fin = False
        self._ultimo_aviso: tuple[bool, str] | None = None
        self._hilo = threading.Thread(target=self._bucle, name="base", daemon=True)

    def iniciar(self) -> None:
        self._hilo.start()

    def detener(self) -> None:
        self._fin = True
        self._despertar.set()
        if self._hilo.is_alive():
            self._hilo.join(4)

    def fijar_anillo(self, anillo: Anillo) -> None:
        self._anillo = anillo
        self._despertar.set()

    def aplicar_botones(self, botones: Botones) -> None:
        """Se envía una sola vez, porque la base lo guarda en su memoria."""
        with self._candado:
            self._botones = botones
        self._despertar.set()

    def _avisar(self, conectada: bool, texto: str = "", repetir: bool = False) -> None:
        aviso = (conectada, texto)
        if repetir or aviso != self._ultimo_aviso:
            self._ultimo_aviso = aviso
            self._al_cambiar(conectada, texto)

    def _esperar(self, segundos: float) -> None:
        self._despertar.wait(max(0.001, segundos))
        self._despertar.clear()

    def _enviar_con_acuse(self, base, paquete: bytes) -> bool:
        base.vaciar()
        base.escribir(paquete)
        limite = time.monotonic() + 0.4
        while (queda := limite - time.monotonic()) > 0:
            respuesta = base.leer(max(1, int(queda * 1000)))
            if respuesta is None:
                break
            resultado = protocolo.acuse(respuesta, paquete)
            if resultado is not None:
                return resultado
        return False

    def _enviar_botones(self, base) -> None:
        with self._candado:
            botones = self._botones
        if botones is None:
            return
        aceptados = [self._enviar_con_acuse(base, p)
                     for p in protocolo.botones(botones.modo, botones.colores, botones.brillo)]
        with self._candado:
            if self._botones is botones:  # no pisar un cambio que llegó mientras tanto
                self._botones = None
        texto = "Botones actualizados" if all(aceptados) else "La base no confirmó el cambio de los botones"
        self._avisar(True, texto, repetir=True)

    def _bucle(self) -> None:
        base = None
        brillo_enviado = None
        cuadro_de = None
        proximo_cuadro = 0.0
        ultima_vuelta = time.monotonic()
        while not self._fin:
            try:
                ahora = time.monotonic()
                if base is not None and ahora - ultima_vuelta > SALTO_SUSPENSION:
                    base.cerrar()
                    base = None
                ultima_vuelta = ahora

                if base is None:
                    base = self._abrir()
                    if base is None:
                        self._avisar(False, "Base no conectada")
                        self._esperar(REINTENTO)
                        continue
                    brillo_enviado = None
                    proximo_cuadro = 0.0
                    self._avisar(True)

                anillo = self._anillo
                if brillo_enviado != anillo.brillo:
                    if not self._enviar_con_acuse(base, protocolo.brillo_anillo(anillo.brillo)):
                        registro.warning("La base no confirmó el brillo %s", anillo.brillo)
                    brillo_enviado = anillo.brillo
                self._enviar_botones(base)

                if anillo.modo == "arcoiris":  # es el efecto propio de la base: basta con callar
                    self._esperar(1.0)
                    continue
                ahora = time.monotonic()
                if ahora >= proximo_cuadro or anillo != cuadro_de:
                    for paquete in protocolo.cuadro_anillo("#000000" if anillo.modo == "apagado" else anillo.color):
                        base.escribir(paquete)
                    cuadro_de = anillo
                    proximo_cuadro = ahora + PERIODO_CUADRO
                self._esperar(proximo_cuadro - time.monotonic())
            except Exception as fallo:  # el hilo no puede morir: se registra y se reconecta
                if isinstance(fallo, OSError):
                    registro.warning("Conexión perdida: %s", fallo)
                else:
                    registro.exception("Error inesperado en el servicio")
                if base is not None:
                    base.cerrar()
                    base = None
                self._avisar(False, "Sin conexión con la base; reintentando")
                self._esperar(REINTENTO)
        if base is not None:
            base.cerrar()
