import logging
import time
import unittest

from dock import servicio as s
from dock.servicio import Anillo, Botones, Servicio


class BaseFalsa:
    """Imita la base: guarda lo recibido y confirma cada mensaje."""

    def __init__(self, falla=False):
        self.recibido, self.respuestas = [], []
        self.falla, self.cerrada = falla, False

    def escribir(self, paquete):
        if self.falla:
            raise OSError("desconectada")
        self.recibido.append(paquete)
        self.respuestas.append(b"\xff\x01" + bytes(12) + paquete[:2] + bytes(48))

    def leer(self, espera_ms):
        return self.respuestas.pop(0) if self.respuestas else None

    def vaciar(self):
        self.respuestas.clear()

    def cerrar(self):
        self.cerrada = True

    def contar(self, *inicio):
        return sum(p.startswith(bytes(inicio)) for p in self.recibido)


def esperar(condicion, segundos=3):
    limite = time.monotonic() + segundos
    while time.monotonic() < limite:
        if condicion():
            return True
        time.sleep(0.01)
    return False


class HiloDelServicio(unittest.TestCase):
    def setUp(self):
        self.avisos = []
        logging.disable(logging.CRITICAL)
        self.addCleanup(logging.disable, logging.NOTSET)
        original = s.REINTENTO
        s.REINTENTO = 0.05
        self.addCleanup(setattr, s, "REINTENTO", original)

    def crear(self, anillo, abrir):
        servicio = Servicio(anillo, abrir, lambda *a: self.avisos.append(a))
        self.addCleanup(servicio.detener)
        servicio.iniciar()
        return servicio

    def test_repite_el_cuadro_y_manda_el_brillo_una_vez(self):
        base = BaseFalsa()
        self.crear(Anillo("color", "#ff0000", 20), lambda: base)
        self.assertTrue(esperar(lambda: base.contar(0x44, 1, 2) >= 3))
        self.assertEqual(base.contar(0x40, 1), 1)

    def test_cambio_de_color_inmediato(self):
        base = BaseFalsa()
        servicio = self.crear(Anillo("color", "#ff0000", 20), lambda: base)
        self.assertTrue(esperar(lambda: base.contar(0x44, 1, 2) >= 1))
        servicio.fijar_anillo(Anillo("color", "#00ff00", 20))
        self.assertTrue(esperar(lambda: base.contar(0x44, 2, 0, 0, 0, 255, 0) >= 1, 0.3))

    def test_arcoiris_no_envia_cuadros(self):
        base = BaseFalsa()
        self.crear(Anillo("arcoiris", "#ff0000", 20), lambda: base)
        self.assertTrue(esperar(lambda: base.contar(0x40, 1) == 1))
        time.sleep(0.6)
        self.assertEqual(base.contar(0x44), 0)

    def test_botones_una_sola_vez(self):
        base = BaseFalsa()
        servicio = self.crear(Anillo("apagado", "#ff0000", 20), lambda: base)
        servicio.aplicar_botones(Botones("apagado", ("#ffffff",) * 6, 0))
        self.assertTrue(esperar(lambda: (True, "Botones actualizados") in self.avisos))
        time.sleep(0.6)
        self.assertEqual(base.contar(0x42, 2), 1)

    def test_se_reconecta_y_conserva_los_botones_pendientes(self):
        rota, buena = BaseFalsa(falla=True), BaseFalsa()
        bases = [None, rota, buena]
        servicio = Servicio(Anillo("color", "#ff0000", 20), lambda: bases.pop(0) if len(bases) > 1 else bases[0],
                            lambda *a: self.avisos.append(a))
        self.addCleanup(servicio.detener)
        servicio.aplicar_botones(Botones("originales", ("#ffffff",) * 6, 100))
        servicio.iniciar()
        self.assertTrue(esperar(lambda: buena.contar(0x42, 2) == 1))
        self.assertTrue(rota.cerrada)
        self.assertIn((False, "Base no conectada"), self.avisos)

    def test_al_detener_cierra_la_base(self):
        base = BaseFalsa()
        servicio = self.crear(Anillo("color", "#ff0000", 20), lambda: base)
        self.assertTrue(esperar(lambda: base.recibido))
        servicio.detener()
        self.assertTrue(base.cerrada)
