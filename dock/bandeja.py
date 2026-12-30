"""Icono junto al reloj, con su menú, hecho con las funciones de Windows."""

import ctypes
import logging
import struct
import threading
from collections.abc import Callable
from ctypes import wintypes as w

from .protocolo import leer_color

CLASE = "RgbDockAlpha2Bandeja"
_WM_DESTROY, _WM_CLOSE = 0x0002, 0x0010
_WM_ICONO, _WM_MOSTRAR, _WM_REFRESCAR = 0x8001, 0x8002, 0x8003
_CLIC, _CLIC_DERECHO, _CLIC_CENTRAL = 0x0202, 0x0205, 0x0208
_AGREGAR, _MODIFICAR, _QUITAR = 0, 1, 2
_ABRIR, _ALTERNAR, _SALIR = 1, 2, 3
_TAMANO = 32

registro = logging.getLogger(__name__)
_u32 = ctypes.WinDLL("user32", use_last_error=True)
_shell = ctypes.WinDLL("shell32", use_last_error=True)
_k32 = ctypes.WinDLL("kernel32", use_last_error=True)

_Procedimiento = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, w.HWND, w.UINT, w.WPARAM, w.LPARAM)


class _ClaseVentana(ctypes.Structure):
    _fields_ = [("estilo", w.UINT), ("proc", _Procedimiento), ("extra1", ctypes.c_int),
                ("extra2", ctypes.c_int), ("modulo", w.HINSTANCE), ("icono", w.HICON),
                ("cursor", w.HANDLE), ("fondo", w.HBRUSH), ("menu", w.LPCWSTR), ("nombre", w.LPCWSTR)]


class _Icono(ctypes.Structure):
    _fields_ = [("tam", w.DWORD), ("hwnd", w.HWND), ("id", w.UINT), ("flags", w.UINT),
                ("mensaje", w.UINT), ("icono", w.HICON), ("texto", w.WCHAR * 128),
                ("estado", w.DWORD), ("mascara", w.DWORD), ("info", w.WCHAR * 256),
                ("version", w.UINT), ("titulo", w.WCHAR * 64), ("info_flags", w.DWORD),
                ("guid", ctypes.c_ubyte * 16), ("globo", w.HICON)]


def _firma(funcion, resultado, *argumentos):
    funcion.restype = resultado
    funcion.argtypes = argumentos


_firma(_k32.GetModuleHandleW, w.HMODULE, w.LPCWSTR)
_firma(_u32.RegisterClassW, w.ATOM, ctypes.POINTER(_ClaseVentana))
_firma(_u32.UnregisterClassW, w.BOOL, w.LPCWSTR, w.HINSTANCE)
_firma(_u32.CreateWindowExW, w.HWND, w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD, ctypes.c_int, ctypes.c_int,
       ctypes.c_int, ctypes.c_int, w.HWND, w.HMENU, w.HINSTANCE, w.LPVOID)
_firma(_u32.DefWindowProcW, ctypes.c_ssize_t, w.HWND, w.UINT, w.WPARAM, w.LPARAM)
_firma(_u32.DestroyWindow, w.BOOL, w.HWND)
_firma(_u32.PostQuitMessage, None, ctypes.c_int)
_firma(_u32.PostMessageW, w.BOOL, w.HWND, w.UINT, w.WPARAM, w.LPARAM)
_firma(_u32.GetMessageW, ctypes.c_int, ctypes.POINTER(w.MSG), w.HWND, w.UINT, w.UINT)
_firma(_u32.DispatchMessageW, ctypes.c_ssize_t, ctypes.POINTER(w.MSG))
_firma(_u32.RegisterWindowMessageW, w.UINT, w.LPCWSTR)
_firma(_u32.FindWindowW, w.HWND, w.LPCWSTR, w.LPCWSTR)
_firma(_u32.CreatePopupMenu, w.HMENU)
_firma(_u32.AppendMenuW, w.BOOL, w.HMENU, w.UINT, ctypes.c_size_t, w.LPCWSTR)
_firma(_u32.SetMenuDefaultItem, w.BOOL, w.HMENU, w.UINT, w.UINT)
_firma(_u32.DestroyMenu, w.BOOL, w.HMENU)
_firma(_u32.GetCursorPos, w.BOOL, ctypes.POINTER(w.POINT))
_firma(_u32.SetForegroundWindow, w.BOOL, w.HWND)
_firma(_u32.TrackPopupMenu, ctypes.c_int, w.HMENU, w.UINT, ctypes.c_int, ctypes.c_int, ctypes.c_int,
       w.HWND, ctypes.c_void_p)
_firma(_u32.CreateIconFromResourceEx, w.HICON, ctypes.c_char_p, w.DWORD, w.BOOL, w.DWORD,
       ctypes.c_int, ctypes.c_int, w.UINT)
_firma(_u32.DestroyIcon, w.BOOL, w.HICON)
_firma(_shell.Shell_NotifyIconW, w.BOOL, w.DWORD, ctypes.POINTER(_Icono))


def pixeles_anillo(color: str, lado: int) -> list[tuple[int, int, int, int]]:
    """Un anillo del color dado sobre fondo transparente, por filas (r, g, b, a)."""
    r, g, b = leer_color(color)
    centro, radio, grosor = (lado - 1) / 2, lado * 0.36, lado * 0.11
    pixeles = []
    for y in range(lado):
        for x in range(lado):
            distancia = abs(((x - centro) ** 2 + (y - centro) ** 2) ** 0.5 - radio)
            pixeles.append((r, g, b, round(255 * max(0.0, min(1.0, grosor - distancia + 0.5)))))
    return pixeles


def _crear_icono(color: str):
    pixeles = pixeles_anillo(color, _TAMANO)
    filas = [pixeles[i:i + _TAMANO] for i in range(0, len(pixeles), _TAMANO)]
    imagen = b"".join(bytes((b, g, r, a)) for fila in reversed(filas) for r, g, b, a in fila)
    cabecera = struct.pack("<IiiHHIIiiII", 40, _TAMANO, _TAMANO * 2, 1, 32, 0, len(imagen), 0, 0, 0, 0)
    datos = cabecera + imagen + bytes(_TAMANO * _TAMANO // 8)
    return _u32.CreateIconFromResourceEx(datos, len(datos), True, 0x00030000, _TAMANO, _TAMANO, 0)


def mostrar_la_que_ya_esta_abierta() -> bool:
    ventana = _u32.FindWindowW(CLASE, None)
    return bool(ventana and _u32.PostMessageW(ventana, _WM_MOSTRAR, 0, 0))


class Bandeja(threading.Thread):
    """Las tres acciones se llaman desde este hilo: quien las reciba debe pasarlas al suyo."""

    def __init__(self, abrir: Callable, alternar: Callable, salir: Callable):
        super().__init__(name="bandeja", daemon=True)
        self._abrir, self._alternar, self._salir = abrir, alternar, salir
        self._color, self._texto, self._apagado = "#ffffff", "RGB Dock Alpha 2", False
        self._ventana = None
        self._icono = None
        self._proc = _Procedimiento(self._procesar)  # referencia viva mientras exista la ventana
        self._lista = threading.Event()

    def actualizar(self, color: str, texto: str, apagado: bool) -> None:
        self._color, self._texto, self._apagado = color, texto[:127], apagado
        if self._ventana:
            _u32.PostMessageW(self._ventana, _WM_REFRESCAR, 0, 0)

    def cerrar(self) -> None:
        self._lista.wait(2)
        if self._ventana:
            _u32.PostMessageW(self._ventana, _WM_CLOSE, 0, 0)
            self.join(2)

    def run(self) -> None:
        try:
            modulo = _k32.GetModuleHandleW(None)
            self._barra_creada = _u32.RegisterWindowMessageW("TaskbarCreated")
            clase = _ClaseVentana(proc=self._proc, modulo=modulo, nombre=CLASE)
            if not _u32.RegisterClassW(ctypes.byref(clase)):
                raise ctypes.WinError(ctypes.get_last_error())
            self._ventana = _u32.CreateWindowExW(0, CLASE, CLASE, 0, 0, 0, 0, 0, None, None, modulo, None)
            if not self._ventana:
                raise ctypes.WinError(ctypes.get_last_error())
            self._publicar(_AGREGAR)
        except OSError:
            registro.exception("No se pudo crear el icono junto al reloj")
            return
        finally:
            self._lista.set()
        mensaje = w.MSG()
        while _u32.GetMessageW(ctypes.byref(mensaje), None, 0, 0) > 0:
            _u32.DispatchMessageW(ctypes.byref(mensaje))
        _u32.UnregisterClassW(CLASE, modulo)

    def _publicar(self, accion: int) -> None:
        anterior = self._icono
        self._icono = _crear_icono(self._color)
        datos = _Icono(tam=ctypes.sizeof(_Icono), hwnd=self._ventana, id=1, flags=0x1 | 0x2 | 0x4,
                       mensaje=_WM_ICONO, icono=self._icono, texto=self._texto)
        if not _shell.Shell_NotifyIconW(accion, ctypes.byref(datos)):
            registro.warning("Windows no aceptó el icono de la bandeja (acción %s)", accion)
        if anterior:
            _u32.DestroyIcon(anterior)

    def _menu(self) -> None:
        menu = _u32.CreatePopupMenu()
        _u32.AppendMenuW(menu, 0, _ABRIR, "Abrir")
        _u32.AppendMenuW(menu, 0x8 if self._apagado else 0, _ALTERNAR, "Anillo apagado")
        _u32.AppendMenuW(menu, 0x800, 0, None)
        _u32.AppendMenuW(menu, 0, _SALIR, "Salir")
        _u32.SetMenuDefaultItem(menu, _ABRIR, 0)
        punto = w.POINT()
        _u32.GetCursorPos(ctypes.byref(punto))
        _u32.SetForegroundWindow(self._ventana)  # sin esto el menú no se cierra al hacer clic fuera
        elegido = _u32.TrackPopupMenu(menu, 0x100 | 0x2, punto.x, punto.y, 0, self._ventana, None)
        _u32.DestroyMenu(menu)
        accion = {_ABRIR: self._abrir, _ALTERNAR: self._alternar, _SALIR: self._salir}.get(elegido)
        if accion:
            accion()

    def _procesar(self, ventana, mensaje, wparam, lparam):
        try:
            if mensaje == _WM_ICONO:
                if lparam == _CLIC:
                    self._abrir()
                elif lparam == _CLIC_CENTRAL:
                    self._alternar()
                elif lparam == _CLIC_DERECHO:
                    self._menu()
                return 0
            if mensaje == _WM_MOSTRAR:
                self._abrir()
                return 0
            if mensaje == _WM_REFRESCAR:
                self._publicar(_MODIFICAR)
                return 0
            if mensaje == self._barra_creada:  # el Explorador se reinició y perdió los iconos
                self._publicar(_AGREGAR)
                return 0
            if mensaje == _WM_DESTROY:
                _shell.Shell_NotifyIconW(_QUITAR, ctypes.byref(_Icono(tam=ctypes.sizeof(_Icono), hwnd=ventana, id=1)))
                if self._icono:
                    _u32.DestroyIcon(self._icono)
                _u32.PostQuitMessage(0)
                return 0
        except Exception:
            registro.exception("Error en la bandeja")
            return 0
        return _u32.DefWindowProcW(ventana, mensaje, wparam, lparam)
