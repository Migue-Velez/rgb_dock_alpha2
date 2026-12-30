"""Ventana de la app: vista previa de la base y controles de luz."""

import colorsys
import logging
import math
import tkinter as tk
from tkinter import colorchooser, font, ttk

from . import protocolo, sistema
from .bandeja import pixeles_anillo
from .historial import MAXIMO_FIJADAS, clave

FONDO, PANEL, BORDE = "#15171c", "#1e2128", "#343945"
TEXTO, TENUE, ACENTO = "#eceef2", "#9aa1af", "#5b8cff"
BIEN, MAL = "#4cc38a", "#e5715f"
LETRA = "Segoe UI"
ICONO_HISTORIAL = "\ue81c"  # flecha circular con reloj, de las fuentes de iconos de Windows
TODOS = "todos"
NOTA_HISTORIAL = "Clic para volver a esos colores.\n★ para que no se borren."
ESPERA_HISTORIAL = 3000  # ms sin cambios para dar por buena una combinación
ESPERA_CONFIRMAR = 4000  # ms para el segundo clic de «Limpiar»
MESES = "ene feb mar abr may jun jul ago sep oct nov dic".split()
MUESTRAS = (("Blanco", "#ffffff"), ("Cálido", "#ff9a3c"), ("Rojo", "#ff0000"), ("Verde", "#00ff40"),
            ("Celeste", "#00d0ff"), ("Azul", "#0030ff"), ("Morado", "#9000ff"), ("Rosa", "#ff0080"))

registro = logging.getLogger(__name__)


def _atenuar(color: str, brillo: int) -> str:
    """Color para la vista previa: con brillo bajo se oscurece, pero sigue distinguiéndose."""
    factor = 0 if brillo == 0 else 0.25 + 0.75 * brillo / 100
    base = protocolo.leer_color("#2a2e37")
    return "#" + "".join(f"{round(o + (c - o) * factor):02x}" for c, o in zip(protocolo.leer_color(color), base))


def _tono(valor: float) -> str:
    return "#" + "".join(f"{round(canal * 255):02x}" for canal in colorsys.hsv_to_rgb(valor, 1, 1))


class Ventana:
    def __init__(self, app):
        self.app, self.ajustes = app, app.ajustes
        self._guardado = self._turno = self._anotado = None
        self._confirmacion = None
        self._deslizadores = {}
        self._filas = []
        self.raiz = raiz = tk.Tk()
        raiz.withdraw()  # se muestra ya armada, sin parpadeo
        raiz.report_callback_exception = lambda *e: registro.error("Error en la ventana", exc_info=e)
        raiz.title(sistema.NOMBRE)
        raiz.configure(bg=FONDO)
        raiz.resizable(False, False)
        raiz.protocol("WM_DELETE_WINDOW", self.cerrar)
        self._icono = _icono(raiz)  # Tk no guarda la referencia a la imagen
        self._estilos()
        self._construir()
        self.refrescar()
        self.mostrar_estado()
        # Aún no: App todavía no conoce esta ventana, y otro clic en el icono abriría una segunda.
        self._turno = raiz.after(1, self._atender)
        raiz.deiconify()

    # ---- construcción ------------------------------------------------------------------

    def _estilos(self) -> None:
        estilo = ttk.Style(self.raiz)
        estilo.theme_use("clam")
        estilo.configure("Horizontal.TScale", background=PANEL, troughcolor=BORDE, bordercolor=PANEL,
                         lightcolor=ACENTO, darkcolor=ACENTO)
        estilo.map("Horizontal.TScale", background=[("active", ACENTO), ("!disabled", TEXTO)])

    def _construir(self) -> None:
        cuerpo = tk.Frame(self.raiz, bg=FONDO, padx=18, pady=16)
        cuerpo.pack(side="left", fill="y")
        self.lateral = lateral = tk.Frame(self.raiz, bg=FONDO, pady=16)  # plegado hasta que se pida
        self._movida = None

        cabecera = tk.Frame(cuerpo, bg=FONDO)
        cabecera.pack(fill="x")
        tk.Label(cabecera, text="Luces de la base", bg=FONDO, fg=TEXTO, font=(LETRA, 14, "bold")).pack(side="left")
        self.boton_historial = self._boton(cabecera, ICONO_HISTORIAL, self._alternar_historial)
        fuentes = font.families(self.raiz)
        self.boton_historial.configure(padx=7, pady=4, font=(next(
            (f for f in ("Segoe Fluent Icons", "Segoe MDL2 Assets") if f in fuentes), "Segoe UI Symbol"), 12))
        self.boton_historial.pack(side="right", padx=(10, 0))
        self.estado = tk.Label(cabecera, text="● Buscando…", bg=FONDO, fg=TENUE, font=(LETRA, 9))
        self.estado.pack(side="right")

        self.lienzo = tk.Canvas(cuerpo, width=360, height=170, bg=FONDO, highlightthickness=0)
        self.lienzo.pack(pady=(10, 6))
        self._dibujar_base()

        a = self.ajustes
        self.anillo_modo = tk.StringVar(value=a.anillo_modo)
        self.botones_modo = tk.StringVar(value=a.botones_modo)
        self.boton_elegido = tk.StringVar(value=TODOS)

        panel = self._panel(cuerpo, "Anillo")
        self._opciones(panel, self.anillo_modo, self._cambiar_modo_anillo,
                       (("Color", "color"), ("Apagado", "apagado"), ("Arcoíris", "arcoiris")))
        self._colores(panel, "anillo")
        self._deslizador(panel, "anillo")

        panel = self._panel(cuerpo, "Botones")
        self._opciones(panel, self.botones_modo, self._cambiar_modo_botones,
                       (("Color", "color"), ("Apagados", "apagado"), ("Originales", "originales")))
        tk.Label(panel, text="Elige un botón, aquí o en el dibujo, y luego su color.", bg=PANEL, fg=TENUE,
                 font=(LETRA, 9)).pack(anchor="w", pady=(10, 0))
        self._opciones(panel, self.boton_elegido, self.refrescar,
                       (("Todos", TODOS), *((str(i + 1), str(i)) for i in range(protocolo.CANTIDAD_BOTONES))))
        self._colores(panel, "botones")
        self._deslizador(panel, "botones")
        self._boton(panel, "Aplicar a los botones", self._aplicar_botones).pack(fill="x", pady=(10, 0))
        self.aviso = tk.Label(panel, text="Quedan guardados en la base al aplicar.", bg=PANEL, fg=TENUE,
                              font=(LETRA, 9), anchor="w")
        self.aviso.pack(fill="x", pady=(6, 0))

        self.inicio = tk.BooleanVar(value=sistema.inicia_con_windows(self.app.programa))
        tk.Checkbutton(cuerpo, text="Iniciar con Windows", variable=self.inicio, command=self._cambiar_inicio,
                       bg=FONDO, fg=TEXTO, activebackground=FONDO, activeforeground=TEXTO, selectcolor=PANEL,
                       font=(LETRA, 10), bd=0, highlightthickness=1, highlightbackground=FONDO,
                       highlightcolor=ACENTO).pack(anchor="w", pady=(12, 2))
        tk.Label(cuerpo, text="Al cerrar esta ventana, la app sigue junto al reloj para mantener el anillo.",
                 bg=FONDO, fg=TENUE, font=(LETRA, 9)).pack(anchor="w")

        titulo = tk.Frame(lateral, bg=FONDO)
        titulo.pack(fill="x")
        tk.Label(titulo, text="Historial", bg=FONDO, fg=TEXTO, font=(LETRA, 14, "bold")).pack(side="left")
        self.boton_limpiar = self._boton(titulo, "Limpiar", self._limpiar_historial)
        self.boton_limpiar.configure(font=(LETRA, 9), pady=3, width=11, disabledforeground=TENUE)
        self.boton_limpiar.pack(side="right")
        self.nota = tk.Label(lateral, text=NOTA_HISTORIAL, bg=FONDO, fg=TENUE, font=(LETRA, 9), justify="left")
        self.nota.pack(anchor="w", pady=(4, 8))
        self.lista = tk.Frame(lateral, bg=FONDO)
        self.lista.pack(fill="x")
        self._listar_historial()

    def _panel(self, padre, titulo: str) -> tk.Frame:
        panel = tk.Frame(padre, bg=PANEL, padx=14, pady=12, highlightthickness=1, highlightbackground=BORDE)
        panel.pack(fill="x", pady=(8, 0))
        tk.Label(panel, text=titulo, bg=PANEL, fg=TEXTO, font=(LETRA, 11, "bold")).pack(anchor="w")
        return panel

    def _boton(self, padre, texto: str, accion) -> tk.Button:
        return tk.Button(padre, text=texto, command=accion, bg=BORDE, fg=TEXTO, activebackground=ACENTO,
                         activeforeground="#ffffff", relief="flat", bd=0, padx=10, pady=5, font=(LETRA, 10),
                         cursor="hand2", highlightthickness=1, highlightbackground=PANEL, highlightcolor=ACENTO)

    def _opciones(self, padre, variable: tk.StringVar, accion, opciones) -> None:
        fila = tk.Frame(padre, bg=PANEL)
        fila.pack(fill="x", pady=(8, 0))
        for columna, (texto, valor) in enumerate(opciones):
            fila.columnconfigure(columna, weight=1, uniform="modo")
            tk.Radiobutton(fila, text=texto, value=valor, variable=variable, command=accion, indicatoron=False,
                           bg=BORDE, fg=TEXTO, selectcolor=ACENTO, activebackground=BORDE, activeforeground=TEXTO,
                           relief="flat", offrelief="flat", overrelief="flat", bd=0, pady=5, font=(LETRA, 10),
                           cursor="hand2", highlightthickness=1, highlightbackground=PANEL,
                           highlightcolor=TEXTO).grid(row=0, column=columna, sticky="ew", padx=1)

    def _colores(self, padre, zona: str) -> None:
        fila = tk.Frame(padre, bg=PANEL)
        fila.pack(fill="x", pady=(10, 0))
        for _, color in MUESTRAS:
            tk.Button(fila, bg=color, activebackground=color, relief="flat", bd=0, width=3, cursor="hand2",
                      highlightthickness=1, highlightbackground=BORDE, highlightcolor=TEXTO,
                      command=lambda c=color: self._elegir(zona, c)).pack(side="left", padx=(0, 4))
        self._boton(fila, "Otro…", lambda: self._otro_color(zona)).pack(side="right")

    def _deslizador(self, padre, zona: str) -> None:
        fila = tk.Frame(padre, bg=PANEL)
        fila.pack(fill="x", pady=(10, 0))
        tk.Label(fila, text="Brillo", bg=PANEL, fg=TENUE, font=(LETRA, 10)).pack(side="left")
        inicial = getattr(self.ajustes, f"{zona}_brillo")
        valor = tk.Label(fila, text=f"{inicial} %", width=5, anchor="e", bg=PANEL, fg=TEXTO, font=(LETRA, 10))
        valor.pack(side="right")

        def mover(texto: str) -> None:
            brillo = round(float(texto))
            valor.configure(text=f"{brillo} %")
            if brillo != getattr(self.ajustes, f"{zona}_brillo"):
                setattr(self.ajustes, f"{zona}_brillo", brillo)
                self._cambio(zona)

        escala = ttk.Scale(fila, from_=0, to=100, value=inicial, command=mover)
        escala.pack(side="left", fill="x", expand=True, padx=10)
        self._deslizadores[zona] = escala

    def _dibujar_base(self) -> None:
        lienzo, x, y, radio = self.lienzo, 100, 85, 66
        lienzo.create_oval(x - 50, y - 50, x + 50, y + 50, fill=PANEL, outline=BORDE)
        self._leds = []
        for i in range(protocolo.LEDS_ANILLO):  # LED 0 a las 6 en punto, en sentido horario
            angulo = 2 * math.pi * i / protocolo.LEDS_ANILLO
            cx, cy = x - radio * math.sin(angulo), y + radio * math.cos(angulo)
            self._leds.append(lienzo.create_oval(cx - 7, cy - 7, cx + 7, cy + 7, outline=""))
        self._teclas, self._marcos = [], []
        for i in range(protocolo.CANTIDAD_BOTONES):
            cx, cy = 215 + (i % 3) * 52, 58 + (i // 3) * 54
            self._marcos.append(lienzo.create_rectangle(cx - 24, cy - 24, cx + 24, cy + 24, outline=""))
            etiqueta = f"boton{i}"
            self._teclas.append(lienzo.create_rectangle(cx - 20, cy - 20, cx + 20, cy + 20, width=3, fill=PANEL,
                                                        tags=etiqueta))
            lienzo.create_text(cx, cy, text=str(i + 1), fill=TENUE, font=(LETRA, 11), tags=etiqueta)
            lienzo.tag_bind(etiqueta, "<Button-1>", lambda _, i=i: self._elegir_boton(i))
            lienzo.tag_bind(etiqueta, "<Enter>", lambda _: lienzo.configure(cursor="hand2"))
            lienzo.tag_bind(etiqueta, "<Leave>", lambda _: lienzo.configure(cursor=""))

    # ---- acciones ----------------------------------------------------------------------

    def _cambio(self, zona: str) -> None:
        if zona == "anillo":
            self.app.cambio_anillo()
        else:
            self.aviso.configure(text="Pulsa «Aplicar a los botones» para enviarlo.", fg=TENUE)
        self.refrescar()
        if self._guardado:
            self.raiz.after_cancel(self._guardado)
        self._guardado = self.raiz.after(500, self.app.guardar)
        if self._anotado:
            self.raiz.after_cancel(self._anotado)
        self._anotado = self.raiz.after(ESPERA_HISTORIAL, self._anotar)

    # ---- historial ---------------------------------------------------------------------

    def _alternar_historial(self) -> None:
        """Despliega o pliega el panel. El botón queda siempre en el mismo sitio de la ventana."""
        raiz = self.raiz
        abrir = not self.lateral.winfo_manager()
        x, y, ancho = raiz.winfo_x(), raiz.winfo_y(), raiz.winfo_width()
        if abrir:
            self.lateral.pack(side="left", fill="y", padx=(0, 18))
            raiz.update_idletasks()
            # Junto al borde derecho de la pantalla el panel no cabría: se corre la ventana.
            borde, nuevo = raiz.winfo_screenwidth(), raiz.winfo_reqwidth()
            if x + ancho <= borde < x + nuevo:
                self._movida = (max(0, borde - nuevo - 8), x)
                raiz.geometry(f"+{self._movida[0]}+{y}")
        else:
            self.lateral.pack_forget()
            if self._movida and self._movida[0] == x:  # vuelve a su sitio si nadie la movió después
                raiz.geometry(f"+{self._movida[1]}+{y}")
            self._movida = None
        self.boton_historial.configure(bg=ACENTO if abrir else BORDE)

    def _anotar(self) -> None:
        self._anotado = None
        if self.app.historial.registrar(self.ajustes):
            self._listar_historial()

    def _listar_historial(self) -> None:
        for hijo in self.lista.winfo_children():
            hijo.destroy()
        self._filas = [(entrada, self._fila_historial(entrada)) for entrada in self.app.historial.entradas]
        self._marcar_actual()

    def _fila_historial(self, entrada) -> tk.Frame:
        a, f = entrada.ajustes, entrada.fecha
        fila = tk.Frame(self.lista, bg=PANEL, highlightthickness=1, highlightbackground=BORDE)
        fila.pack(fill="x", pady=(0, 5))
        muestra = tk.Canvas(fila, width=104, height=40, bg=PANEL, highlightthickness=0, cursor="hand2")
        muestra.pack(side="left", padx=(6, 0))
        self._dibujar_muestra(muestra, a)
        anillo = "apagado" if a.anillo_modo == "apagado" else f"{a.anillo_brillo} %"
        botones = "apagados" if a.botones_modo == "apagado" else f"{a.botones_brillo} %"
        texto = f"Anillo {anillo}\nBotones {botones}"
        volver = self._boton(fila, texto, lambda: self._restaurar(entrada))
        volver.configure(bg=PANEL, activebackground=BORDE, font=(LETRA, 9), justify="left", anchor="w", width=16,
                         padx=6, pady=2)
        volver.pack(side="left")
        tk.Label(fila, text=f"{f.day} {MESES[f.month - 1]}\n{f:%H:%M}", bg=PANEL, fg=TENUE, font=(LETRA, 8),
                 justify="right").pack(side="left", padx=4)
        estrella = self._boton(fila, "★" if entrada.fijada else "☆", lambda: self._fijar(entrada))
        estrella.configure(bg=PANEL, activebackground=BORDE, fg="#f5c451" if entrada.fijada else TENUE,
                           font=(LETRA, 13), padx=6, pady=0)
        estrella.pack(side="right", padx=(0, 4))
        muestra.bind("<Button-1>", lambda _: self._restaurar(entrada))
        return fila

    def _dibujar_muestra(self, lienzo: tk.Canvas, a) -> None:
        if a.anillo_modo == "arcoiris":
            for i in range(12):
                lienzo.create_arc(6, 6, 34, 34, start=i * 30, extent=31, style="arc", width=5, outline=_tono(i / 12))
        else:
            apagado = a.anillo_modo == "apagado"
            lienzo.create_oval(6, 6, 34, 34, width=2 if apagado else 5, outline=BORDE if apagado else a.anillo_color)
        for i, color in enumerate(protocolo.colores_botones(a.botones_modo, a.botones_colores)):
            x, y = 47 + (i % 3) * 18, 6 + (i // 3) * 15
            lienzo.create_rectangle(x, y, x + 13, y + 11, outline=BORDE,
                                    fill=PANEL if a.botones_modo == "apagado" else color)

    def _marcar_actual(self) -> None:
        actual = clave(self.ajustes)
        for entrada, fila in self._filas:
            fila.configure(highlightbackground=ACENTO if clave(entrada.ajustes) == actual else BORDE)
        self._cancelar_limpieza()  # si algo cambió, la cantidad preguntada ya no vale
        self.boton_limpiar.configure(state="normal" if self.app.historial.sobrantes(self.ajustes) else "disabled")

    def _restaurar(self, entrada) -> None:
        self.app.restaurar(entrada)
        for zona, escala in self._deslizadores.items():
            escala.set(getattr(self.ajustes, f"{zona}_brillo"))
        self.aviso.configure(text="Enviando…" if self.app.conectada else "Se enviará cuando la base se conecte.",
                             fg=TENUE)
        self._listar_historial()
        self.refrescar()

    def _limpiar_historial(self) -> None:
        """Borrar no se puede deshacer: el primer clic pregunta y el segundo borra."""
        if self._confirmacion:
            self.app.historial.limpiar(self.ajustes)
            self._listar_historial()
        else:
            self.boton_limpiar.configure(text=f"¿Borrar {len(self.app.historial.sobrantes(self.ajustes))}?", bg=MAL,
                                         activebackground=MAL)
            self._confirmacion = self.raiz.after(ESPERA_CONFIRMAR, self._cancelar_limpieza)

    def _cancelar_limpieza(self) -> None:
        if self._confirmacion:
            self.raiz.after_cancel(self._confirmacion)
            self._confirmacion = None
        self.boton_limpiar.configure(text="Limpiar", bg=BORDE, activebackground=ACENTO)

    def _fijar(self, entrada) -> None:
        cabe = self.app.historial.alternar_fijada(entrada)
        lleno = f"Máximo {MAXIMO_FIJADAS} con estrella.\nQuita una para fijar otra."
        self.nota.configure(text=NOTA_HISTORIAL if cabe else lleno, fg=TENUE if cabe else MAL)
        self._listar_historial()

    def _elegir_boton(self, indice: int) -> None:
        """Clic en el dibujo: elige ese botón, o vuelve a «Todos» si ya estaba elegido."""
        self.boton_elegido.set(TODOS if self.boton_elegido.get() == str(indice) else str(indice))
        self.refrescar()

    def _elegir(self, zona: str, color: str) -> None:
        a = self.ajustes
        if zona == "anillo":
            a.anillo_color, a.anillo_modo = color, "color"
        else:
            elegido = self.boton_elegido.get()
            if elegido == TODOS:
                a.botones_colores = [color] * protocolo.CANTIDAD_BOTONES
            else:
                if a.botones_modo == "originales":  # los demás conservan el color que se está viendo
                    a.botones_colores = list(protocolo.COLORES_ORIGINALES)
                a.botones_colores[int(elegido)] = color
            a.botones_modo = "color"
        self._cambio(zona)

    def _otro_color(self, zona: str) -> None:
        a, boton = self.ajustes, self.boton_elegido.get()
        actual = a.anillo_color if zona == "anillo" else a.botones_colores[0 if boton == TODOS else int(boton)]
        elegido = colorchooser.askcolor(actual, parent=self.raiz, title="Elegir color")
        if elegido[1]:
            self._elegir(zona, elegido[1])

    def _cambiar_modo_anillo(self) -> None:
        self.ajustes.anillo_modo = self.anillo_modo.get()
        self._cambio("anillo")

    def _cambiar_modo_botones(self) -> None:
        self.ajustes.botones_modo = self.botones_modo.get()
        self._cambio("botones")

    def _aplicar_botones(self) -> None:
        self.aviso.configure(text="Enviando…" if self.app.conectada else "Se enviará cuando la base se conecte.",
                             fg=TENUE)
        self.app.aplicar_botones()

    def _cambiar_inicio(self) -> None:
        try:
            sistema.fijar_inicio_con_windows(self.app.programa, self.inicio.get())
        except OSError as fallo:
            registro.warning("No se pudo cambiar el inicio con Windows: %s", fallo)
            self.inicio.set(sistema.inicia_con_windows(self.app.programa))

    # ---- estado ------------------------------------------------------------------------

    def mostrar_estado(self) -> None:
        if self.app.conectada:
            self.estado.configure(text="● Conectada", fg=BIEN)
            if self.app.aviso:
                self.aviso.configure(text=self.app.aviso, fg=BIEN if self.app.aviso == "Botones actualizados" else MAL)
        else:
            self.estado.configure(text=f"● {self.app.aviso}", fg=MAL)

    def refrescar(self) -> None:
        self.anillo_modo.set(self.ajustes.anillo_modo)
        self.botones_modo.set(self.ajustes.botones_modo)
        a = self.ajustes
        for i, led in enumerate(self._leds):
            color = a.anillo_color
            if a.anillo_modo == "arcoiris":
                color = _tono(i / len(self._leds))
            brillo = 0 if a.anillo_modo == "apagado" else a.anillo_brillo
            self.lienzo.itemconfigure(led, fill=_atenuar(color, brillo))
        for tecla, color in zip(self._teclas, protocolo.colores_botones(a.botones_modo, a.botones_colores)):
            brillo = 0 if a.botones_modo == "apagado" else a.botones_brillo
            self.lienzo.itemconfigure(tecla, outline=_atenuar(color, brillo))
        for i, marco in enumerate(self._marcos):
            self.lienzo.itemconfigure(marco, outline=TEXTO if self.boton_elegido.get() == str(i) else "")
        self._marcar_actual()

    def _atender(self) -> None:
        """Mientras la ventana está abierta, atiende aquí lo que piden la bandeja y el servicio."""
        while not self.app.pendientes.empty():
            self.app.pendientes.get()()
            if self.app.fin:
                return
        if self._turno != "cerrada":
            self._turno = self.raiz.after(100, self._atender)

    def cerrar(self) -> None:
        for tarea in (self._guardado, self._turno, self._anotado, self._confirmacion):
            if tarea:
                self.raiz.after_cancel(tarea)
        self._turno = "cerrada"
        self.raiz.destroy()  # App guarda los ajustes al volver del bucle de la ventana

    def mostrar(self) -> None:
        self.raiz.deiconify()
        self.raiz.lift()
        self.raiz.focus_force()


def _icono(raiz: tk.Tk) -> tk.PhotoImage:
    lado = 32
    imagen = tk.PhotoImage(master=raiz, width=lado, height=lado)
    for i, (r, g, b, alfa) in enumerate(pixeles_anillo(ACENTO, lado)):
        if alfa > 127:
            imagen.put(f"#{r:02x}{g:02x}{b:02x}", (i % lado, i // lado))
    raiz.iconphoto(True, imagen)
    return imagen
