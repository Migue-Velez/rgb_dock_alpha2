import tempfile
import threading
import unittest
from pathlib import Path

from dock.ajustes import Ajustes, cargar
from dock.app import App
from pruebas.test_servicio import BaseFalsa, esperar


class CicloDeLaApp(unittest.TestCase):
    """Abre la app de verdad (icono y ventana) contra una base simulada."""

    def setUp(self):
        carpeta = tempfile.TemporaryDirectory()
        self.addCleanup(carpeta.cleanup)
        self.ruta = Path(carpeta.name) / "ajustes.json"
        self.base = BaseFalsa()
        self.app = App(self.ruta, Path("prueba.pyw"), abrir=lambda: self.base)
        self.errores = []

    def correr(self, pasos):
        def guion():
            try:
                pasos()
            except Exception as fallo:
                self.errores.append(fallo)
            finally:
                self.app.pendientes.put(self.app.salir)
        hilo = threading.Thread(target=guion)
        hilo.start()
        self.app.ejecutar(con_ventana=False)
        hilo.join()
        self.assertEqual(self.errores, [])
        self.assertTrue(self.base.cerrada)

    def pedir(self, accion):
        hecho = threading.Event()
        self.app.pendientes.put(lambda: (accion(), hecho.set()))
        if not hecho.wait(5):
            raise TimeoutError("La app no atendió la acción")

    def test_apagar_desde_la_bandeja_y_guardar(self):
        def pasos():
            assert esperar(lambda: self.base.contar(0x44, 2, 0, 0, 255) >= 1), "sin color"
            self.pedir(self.app.alternar_anillo)
            assert esperar(lambda: self.base.contar(0x44, 2, 0, 0, 0) >= 1), "no se apagó"
        self.correr(pasos)
        self.assertEqual(cargar(self.ruta).anillo_modo, "apagado")

    def test_abrir_y_cerrar_la_ventana_varias_veces(self):
        def pasos():
            for _ in range(4):
                self.app.pendientes.put(self.app.abrir_ventana)
                assert esperar(lambda: self.app.ventana is not None), "no abrió"
                self.pedir(lambda: self.app.ventana._elegir("anillo", "#0030ff"))
                self.app.pendientes.put(lambda: self.app.ventana.cerrar())
                assert esperar(lambda: self.app.ventana is None), "no cerró"
            assert esperar(lambda: self.base.contar(0x44, 2, 0, 0, 0, 0x30, 0xFF) >= 1), "sin color nuevo"
        self.correr(pasos)
        self.assertEqual(cargar(self.ruta).anillo_color, "#0030ff")

    def test_dos_clics_seguidos_abren_una_sola_ventana(self):
        from dock import ventana
        creadas, original = [], ventana.Ventana.__init__

        def contar(objeto, app):
            creadas.append(1)
            if len(creadas) > 1:
                raise AssertionError("se creó otra ventana")
            original(objeto, app)
        ventana.Ventana.__init__ = contar
        self.addCleanup(setattr, ventana.Ventana, "__init__", original)

        def pasos():
            self.app.pendientes.put(lambda: [self.app.pendientes.put(self.app.abrir_ventana) for _ in range(3)])
            assert esperar(lambda: self.app.ventana is not None), "no abrió"
            self.pedir(lambda: None)
        self.correr(pasos)
        self.assertEqual(len(creadas), 1)

    def test_color_distinto_por_boton(self):
        def pasos():
            self.app.pendientes.put(self.app.abrir_ventana)
            assert esperar(lambda: self.app.ventana is not None), "no abrió"
            v = self.app.ventana
            self.pedir(lambda: (v._elegir("botones", "#0000ff"), v._elegir_boton(2), v._elegir("botones", "#ff0000")))
            self.pedir(lambda: setattr(self.app.ajustes, "botones_brillo", 100))
            self.pedir(v._aplicar_botones)
            azul, rojo = (0, 0, 255), (255, 0, 0)
            assert esperar(lambda: self.base.contar(0x44, 4, 0, 0, *azul, *azul, *rojo, *azul, *azul, *azul) == 1), "colores"
            self.pedir(lambda: (setattr(self.app.ajustes, "botones_modo", "originales"), v._elegir("botones", "#ffffff")))
        self.correr(pasos)
        self.assertEqual(cargar(self.ruta).botones_colores,
                         ["#3c0a5a", "#001ec8", "#ffffff", "#c81400", "#f7ad00", "#3cdc14"])

    def test_volver_a_una_combinacion_del_historial(self):
        def pasos():
            self.app.pendientes.put(self.app.abrir_ventana)
            assert esperar(lambda: self.app.ventana is not None), "no abrió"
            v, h = self.app.ventana, self.app.historial
            inicial = h.entradas[0]
            # Cambio reciente, aún sin anotar: al volver atrás tampoco se debe perder.
            self.pedir(lambda: (v._elegir("anillo", "#ff0000"), v._elegir("botones", "#00ff40"),
                                v._deslizadores["anillo"].set(70)))
            self.pedir(lambda: v._restaurar(inicial))
            assert esperar(lambda: self.base.contar(0x42, 2) == 1), "botones no enviados"
            self.assertEqual((self.app.ajustes.anillo_color, self.app.ajustes.anillo_brillo), ("#ffffff", 15))
            self.assertEqual(round(v._deslizadores["anillo"].get()), 15)
            self.assertEqual([e.ajustes.anillo_color for e in h.entradas], ["#ff0000", "#ffffff"])
            self.assertEqual(h.entradas[0].ajustes.anillo_brillo, 70)
            self.pedir(lambda: v._restaurar(h.entradas[0]))
            self.assertEqual(self.app.ajustes.botones_colores, ["#00ff40"] * 6)
        self.correr(pasos)

    def test_el_historial_se_despliega_y_se_pliega(self):
        medidas = []

        def medir():
            v = self.app.ventana
            v.raiz.update()
            medidas.append((v.raiz.winfo_width(), v.raiz.winfo_x(), v.boton_historial.winfo_x(),
                            bool(v.lateral.winfo_ismapped()), v.raiz.winfo_x() + v.raiz.winfo_width()))

        def pasos():
            self.app.pendientes.put(self.app.abrir_ventana)
            assert esperar(lambda: self.app.ventana is not None), "no abrió"
            v = self.app.ventana
            pantalla = v.raiz.winfo_screenwidth
            for lugar in (lambda: 100, lambda: pantalla() - v.raiz.winfo_width() - 20):
                self.pedir(lambda: (v.raiz.geometry(f"+{lugar()}+20"), medir()))
                for _ in range(2):
                    self.pedir(lambda: (v.boton_historial.invoke(), medir()))
            self.pedir(lambda: medidas.append(pantalla()))
        self.correr(pasos)
        borde = medidas.pop()
        for plegada, abierta, otra_vez in (medidas[:3], medidas[3:]):
            self.assertEqual([m[3] for m in (plegada, abierta, otra_vez)], [False, True, False])
            self.assertGreater(abierta[0], plegada[0] + 200)
            self.assertEqual(plegada, otra_vez)
            self.assertEqual(plegada[2], abierta[2])  # el botón no cambia de sitio
            self.assertLessEqual(abierta[4], borde)

    def test_limpiar_pide_un_segundo_clic(self):
        def pasos():
            for brillo in (30, 40, 50):
                self.app.historial.registrar(Ajustes(anillo_brillo=brillo))
            self.app.pendientes.put(self.app.abrir_ventana)
            assert esperar(lambda: self.app.ventana is not None), "no abrió"
            v, entradas = self.app.ventana, lambda: len(self.app.historial.entradas)
            limpiar = v.boton_limpiar
            self.pedir(limpiar.invoke)
            self.assertEqual((entradas(), len(v._filas)), (4, 4))
            self.pedir(lambda: self.assertEqual(limpiar["text"], "¿Borrar 3?"))
            self.pedir(lambda: v._fijar(self.app.historial.entradas[0]))  # cualquier cambio anula la pregunta
            self.pedir(lambda: self.assertEqual(limpiar["text"], "Limpiar"))
            self.pedir(limpiar.invoke)
            self.assertEqual(entradas(), 4)
            self.pedir(limpiar.invoke)
            self.assertEqual([e.ajustes.anillo_brillo for e in self.app.historial.entradas], [50, 15])
            self.pedir(lambda: self.assertEqual((limpiar["text"], str(limpiar["state"])), ("Limpiar", "disabled")))
        self.correr(pasos)

    def test_salir_con_la_ventana_abierta(self):
        def pasos():
            self.app.pendientes.put(self.app.abrir_ventana)
            assert esperar(lambda: self.app.ventana is not None), "no abrió"
            self.pedir(lambda: self.app.ventana._aplicar_botones())
            assert esperar(lambda: self.base.contar(0x42, 2) == 1), "botones no enviados"
        self.correr(pasos)
