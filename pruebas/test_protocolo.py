import unittest

from dock import protocolo as p


class Protocolo(unittest.TestCase):
    def test_todos_los_mensajes_miden_64_y_estan_permitidos(self):
        mensajes = [p.brillo_anillo(50), *p.cuadro_anillo("#123456"), *p.botones("color", ["#123456"] * 6, 50)]
        for m in mensajes:
            self.assertEqual(len(p.validar(m)), 64)

    def test_bloquea_todo_lo_que_no_es_de_luz(self):
        permitidos = 0
        for cmd in range(256):
            for sub in range(256):
                paquete = bytes([cmd, sub]).ljust(64, b"\0")
                if (cmd, sub) in p.PERMITIDOS:
                    permitidos += 1
                    continue
                with self.assertRaises(p.ComandoNoPermitido):
                    p.validar(paquete)
        self.assertEqual(permitidos, 6)
        self.assertFalse(any(0x10 <= c <= 0x15 or c >= 0xF0 for c, _ in p.PERMITIDOS))

    def test_cuadro_del_anillo(self):
        a, b, mostrar = p.cuadro_anillo("#0a141e")
        self.assertEqual(a, bytes([0x44, 2, 0, 0]) + bytes([10, 20, 30]) * 20)
        self.assertEqual(b[:7], bytes([0x44, 2, 1, 0, 10, 20, 30]))
        self.assertFalse(any(b[7:]))
        self.assertEqual(mostrar[:3], bytes([0x44, 1, 2]))

    def test_brillo_se_limita(self):
        self.assertEqual([p.brillo_anillo(v)[4] for v in (-5, 0, 100, 500)], [0, 0, 255, 255])

    def test_botones_apagados_no_usan_negro_puro(self):
        for modo, brillo in (("apagado", 100), ("color", 0)):
            self.assertEqual(p.botones(modo, ["#ff0000"] * 6, brillo)[1][4:22], b"\x01" * 18)

    def test_botones_atenuan_el_color(self):
        self.assertEqual(p.botones("color", ["#c86400"] * 6, 50)[1][4:7], bytes([100, 50, 0]))

    def test_un_color_por_boton_en_orden(self):
        colores = ["#010000", "#020000", "#030000", "#040000", "#050000", "#000000"]
        datos = p.botones("color", colores, 100)[1]
        self.assertEqual(datos[4:22], bytes([1, 0, 0, 2, 0, 0, 3, 0, 0, 4, 0, 0, 5, 0, 0, 1, 1, 1]))
        self.assertFalse(any(datos[22:]))
        with self.assertRaises(ValueError):
            p.botones("color", colores[:5], 100)

    def test_color_no_valido(self):
        for malo in ("", "ffffff", "#fff", "#gggggg", "#+1+1+1", None, 5):
            with self.assertRaises(ValueError):
                p.leer_color(malo)

    def test_acuse(self):
        enviado = p.brillo_anillo(10)
        def respuesta(estado, cmd, sub):
            return bytes([0xFF, estado]) + bytes(12) + bytes([cmd, sub]) + bytes(48)
        self.assertIs(p.acuse(respuesta(1, 0x40, 1), enviado), True)
        self.assertIs(p.acuse(respuesta(2, 0x40, 1), enviado), False)
        self.assertIsNone(p.acuse(respuesta(1, 0x44, 2), enviado))
        self.assertIsNone(p.acuse(b"\xfb\x19", enviado))
