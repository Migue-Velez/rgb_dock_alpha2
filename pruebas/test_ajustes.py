import json
import tempfile
import unittest
from pathlib import Path

from dock.ajustes import Ajustes, cargar, guardar


class AjustesGuardados(unittest.TestCase):
    def setUp(self):
        carpeta = tempfile.TemporaryDirectory()
        self.addCleanup(carpeta.cleanup)
        self.ruta = Path(carpeta.name) / "ajustes.json"

    def test_ida_y_vuelta(self):
        ajustes = Ajustes(anillo_modo="apagado", anillo_color="#102030", botones_brillo=0)
        guardar(self.ruta, ajustes)
        self.assertEqual(cargar(self.ruta), ajustes)

    def test_sin_archivo_o_danado(self):
        self.assertEqual(cargar(self.ruta), Ajustes())
        self.ruta.write_text("{roto", encoding="utf-8")
        with self.assertLogs("dock.ajustes", "WARNING"):
            self.assertEqual(cargar(self.ruta), Ajustes())

    def test_ignora_solo_lo_no_valido(self):
        self.ruta.write_text(json.dumps({
            "anillo_modo": "firmware", "anillo_color": "rojo", "anillo_brillo": True,
            "botones_brillo": 900, "botones_colores": ["#010203"] * 5, "botones_modo": "apagado", "otro": 1}), encoding="utf-8")
        self.assertEqual(cargar(self.ruta), Ajustes(botones_modo="apagado"))

    def test_convierte_el_color_unico_del_formato_anterior(self):
        self.ruta.write_text(json.dumps({"botones_color": "#9000ff", "botones_brillo": 15}), encoding="utf-8")
        self.assertEqual(cargar(self.ruta).botones_colores, ["#9000ff"] * 6)
