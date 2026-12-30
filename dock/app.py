"""Une ajustes, servicio, bandeja y ventana.

La ventana solo existe mientras está abierta. Cerrada, este hilo duerme hasta que la bandeja
pida algo: así el segundo plano gasta diez veces menos CPU que con una ventana oculta.
"""

import gc
import logging
import queue
from dataclasses import fields
from pathlib import Path

from . import sistema
from .ajustes import Ajustes, cargar, guardar
from .bandeja import Bandeja
from .historial import Entrada, Historial
from .servicio import Anillo, Botones, Servicio
from .usb_hid import abrir_base

registro = logging.getLogger(__name__)


class App:
    def __init__(self, ruta_ajustes: Path, programa: Path, abrir=abrir_base):
        self.ruta_ajustes, self.programa = ruta_ajustes, programa
        self.ajustes = cargar(ruta_ajustes)
        self.historial = Historial(ruta_ajustes.with_name("historial.json"))
        self.historial.registrar(self.ajustes)
        self.conectada, self.aviso = False, "Buscando…"
        self.pendientes: queue.SimpleQueue = queue.SimpleQueue()
        self.ventana = None
        self.fin = False
        modo = self.ajustes.anillo_modo
        self._modo_previo = modo if modo != "apagado" else "color"
        self.bandeja = Bandeja(*(lambda f=f: self.pendientes.put(f)
                                 for f in (self.abrir_ventana, self.alternar_anillo, self.salir)))
        self.servicio = Servicio(self._anillo(), abrir, lambda *a: self.pendientes.put(lambda: self._estado(*a)))

    def ejecutar(self, con_ventana: bool) -> None:
        self.bandeja.start()
        self.servicio.iniciar()
        self._actualizar_bandeja()
        if con_ventana:
            self.abrir_ventana()
        try:
            while not self.fin:
                self.pendientes.get()()
        finally:
            self.servicio.detener()
            self.bandeja.cerrar()

    def abrir_ventana(self) -> None:
        if self.ventana:
            self.ventana.mostrar()
            return
        from .ventana import Ventana  # se carga al usarla: en la bandeja Tk no ocupa memoria
        # Los objetos de Tk solo pueden destruirse en este hilo. Con el recolector parado, el
        # hilo del servicio no puede liberarlos por accidente (haría caer el proceso).
        gc.disable()
        try:
            self.ventana = Ventana(self)
            self.ventana.raiz.mainloop()
        finally:
            self.ventana = None
            gc.collect()
            gc.enable()
            self.guardar()
            self.historial.registrar(self.ajustes)

    def salir(self) -> None:
        self.fin = True
        if self.ventana:
            self.ventana.cerrar()

    # ---- luces -------------------------------------------------------------------------

    def _anillo(self) -> Anillo:
        return Anillo(self.ajustes.anillo_modo, self.ajustes.anillo_color, self.ajustes.anillo_brillo)

    def cambio_anillo(self) -> None:
        if self.ajustes.anillo_modo != "apagado":
            self._modo_previo = self.ajustes.anillo_modo
        self.servicio.fijar_anillo(self._anillo())
        self._actualizar_bandeja()

    def alternar_anillo(self) -> None:
        self.ajustes.anillo_modo = self._modo_previo if self.ajustes.anillo_modo == "apagado" else "apagado"
        self.cambio_anillo()
        if self.ventana:
            self.ventana.refrescar()
        else:
            self.guardar()

    def aplicar_botones(self) -> None:
        a = self.ajustes
        self.servicio.aplicar_botones(Botones(a.botones_modo, tuple(a.botones_colores), a.botones_brillo))

    def restaurar(self, entrada: Entrada) -> None:
        """Vuelve a una combinación del historial y la envía entera, botones incluidos."""
        self.historial.registrar(self.ajustes)  # lo que había hasta ahora tampoco se pierde
        for campo in fields(Ajustes):
            valor = getattr(entrada.ajustes, campo.name)
            setattr(self.ajustes, campo.name, list(valor) if isinstance(valor, list) else valor)
        self.cambio_anillo()
        self.aplicar_botones()
        self.guardar()

    # ---- estado ------------------------------------------------------------------------

    def _estado(self, conectada: bool, aviso: str) -> None:
        self.conectada, self.aviso = conectada, aviso
        if self.ventana:
            self.ventana.mostrar_estado()

    def _actualizar_bandeja(self) -> None:
        a = self.ajustes
        apagado = a.anillo_modo == "apagado"
        texto = {"apagado": "anillo apagado", "arcoiris": "arcoíris"}.get(a.anillo_modo, f"brillo {a.anillo_brillo} %")
        color = {"apagado": "#7a808c", "arcoiris": "#5b8cff"}.get(a.anillo_modo, a.anillo_color)
        self.bandeja.actualizar(color, f"{sistema.NOMBRE}: {texto}", apagado)

    def guardar(self) -> None:
        try:
            guardar(self.ruta_ajustes, self.ajustes)
        except OSError as fallo:
            registro.warning("No se pudieron guardar los ajustes: %s", fallo)


