"""Una sola copia abierta e inicio con Windows."""

import ctypes
import sys
import winreg
from ctypes import wintypes as w
from pathlib import Path

NOMBRE = "RGB Dock Alpha 2"
_CLAVE_INICIO = r"Software\Microsoft\Windows\CurrentVersion\Run"
_YA_EXISTE = 183
_k32 = ctypes.WinDLL("kernel32", use_last_error=True)
_k32.CreateMutexW.restype = w.HANDLE
_k32.CreateMutexW.argtypes = (ctypes.c_void_p, w.BOOL, w.LPCWSTR)
_seguro = None


def es_la_primera_copia() -> bool:
    global _seguro  # se conserva hasta que termina el proceso; Windows lo libera solo
    _seguro = _k32.CreateMutexW(None, False, "Local\\RgbDockAlpha2")
    return ctypes.get_last_error() != _YA_EXISTE


def orden_de_inicio(programa: Path) -> str:
    """Rutas absolutas y entre comillas: no depende del PATH ni de la carpeta actual."""
    return f'"{Path(sys.executable).with_name("pythonw.exe")}" "{programa}" --bandeja'


def inicia_con_windows(programa: Path) -> bool:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _CLAVE_INICIO) as clave:
            return winreg.QueryValueEx(clave, NOMBRE)[0] == orden_de_inicio(programa)
    except FileNotFoundError:
        return False


def fijar_inicio_con_windows(programa: Path, activo: bool) -> None:
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, _CLAVE_INICIO) as clave:
        if activo:
            winreg.SetValueEx(clave, NOMBRE, 0, winreg.REG_SZ, orden_de_inicio(programa))
            return
        try:
            winreg.DeleteValue(clave, NOMBRE)
        except FileNotFoundError:
            pass
