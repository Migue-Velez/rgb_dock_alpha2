import json
import tempfile
import unittest
from pathlib import Path

from dock.ajustes import Ajustes
from dock.historial import MAXIMO, MAXIMO_FIJADAS, Historial


class HistorialDeColores(unittest.TestCase):
    def setUp(self):
        carpeta = tempfile.TemporaryDirectory()
        self.addCleanup(carpeta.cleanup)
        self.ruta = Path(carpeta.name) / "historial.json"
        self.h = Historial(self.ruta)

    def brillos(self, historial=None):
        return [e.ajustes.anillo_brillo for e in (historial or self.h).entradas]

    def test_nuevas_arriba_sin_repetir_y_se_conservan(self):
        for brillo in (10, 20, 10):
            self.h.registrar(Ajustes(anillo_brillo=brillo))
        self.assertEqual(self.brillos(), [20, 10])
        self.assertEqual(Historial(self.ruta).entradas[0].ajustes, Ajustes(anillo_brillo=20))

    def test_iguales_a_la_vista_cuentan_como_una(self):
        self.assertTrue(self.h.registrar(Ajustes(botones_modo="originales", botones_colores=["#111111"] * 6)))
        self.assertFalse(self.h.registrar(Ajustes(botones_modo="originales", botones_colores=["#222222"] * 6)))

    def test_no_comparte_la_lista_de_colores(self):
        ajustes = Ajustes(botones_modo="color")
        self.h.registrar(ajustes)
        ajustes.botones_colores[0] = "#000000"
        self.assertEqual(self.h.entradas[0].ajustes.botones_colores[0], "#ffffff")

    def test_el_limite_respeta_las_fijadas(self):
        self.h.registrar(Ajustes(anillo_brillo=0))
        self.assertTrue(self.h.alternar_fijada(self.h.entradas[0]))
        for brillo in range(1, MAXIMO + 6):
            self.h.registrar(Ajustes(anillo_brillo=brillo))
        self.assertEqual(len(self.h.entradas), MAXIMO)
        self.assertEqual(self.brillos()[-1], 0)
        self.assertEqual(self.brillos(Historial(self.ruta)), self.brillos())

    def test_tope_de_fijadas(self):
        for brillo in range(MAXIMO_FIJADAS + 1):
            self.h.registrar(Ajustes(anillo_brillo=brillo))
        resultados = [self.h.alternar_fijada(e) for e in self.h.entradas]
        self.assertEqual(resultados, [True] * MAXIMO_FIJADAS + [False])
        self.assertTrue(self.h.alternar_fijada(self.h.entradas[0]))  # quitar siempre se puede

    def test_limpiar_deja_las_fijadas_y_la_que_esta_en_uso(self):
        for brillo in range(5):
            self.h.registrar(Ajustes(anillo_brillo=brillo))
        self.h.alternar_fijada(self.h.entradas[3])  # brillo 1
        en_uso = Ajustes(anillo_brillo=4)
        self.assertEqual(len(self.h.sobrantes(en_uso)), 3)
        self.h.limpiar(en_uso)
        self.assertEqual(self.brillos(), [4, 1])
        self.assertEqual(self.brillos(Historial(self.ruta)), [4, 1])
        self.assertEqual(self.h.sobrantes(en_uso), [])

    def test_archivo_danado(self):
        buena = {"fecha": "2026-12-30T10:00:00", "fijada": True, "ajustes": {"anillo_brillo": 33}}
        self.ruta.write_text(json.dumps([{"fecha": "ayer"}, 5, buena, {"ajustes": {}}]), encoding="utf-8")
        with self.assertLogs("dock.historial", "WARNING"):
            self.assertEqual(self.brillos(Historial(self.ruta)), [33])
        self.ruta.write_text("[roto", encoding="utf-8")
        with self.assertLogs("dock.historial", "WARNING"):
            self.assertEqual(Historial(self.ruta).entradas, [])
