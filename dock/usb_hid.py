"""Acceso a la base por USB HID con las funciones de Windows (sin driver ni librerías)."""

import ctypes
from ctypes import wintypes as w

from . import protocolo

_k32 = ctypes.WinDLL("kernel32", use_last_error=True)
_hid = ctypes.WinDLL("hid", use_last_error=True)
_setup = ctypes.WinDLL("setupapi", use_last_error=True)

_LEER_ESCRIBIR = 0x80000000 | 0x40000000
_COMPARTIR = 0x1 | 0x2
_ABRIR_EXISTENTE = 3
_SOLAPADO = 0x40000000
_INVALIDO = ctypes.c_void_p(-1).value
_PENDIENTE = 997
_PRESENTES_E_INTERFAZ = 0x2 | 0x10


class _Guid(ctypes.Structure):
    _fields_ = [("a", w.DWORD), ("b", w.WORD), ("c", w.WORD), ("d", ctypes.c_ubyte * 8)]


class _Interfaz(ctypes.Structure):
    _fields_ = [("tam", w.DWORD), ("guid", _Guid), ("flags", w.DWORD), ("res", ctypes.c_void_p)]


class _Atributos(ctypes.Structure):
    _fields_ = [("tam", w.ULONG), ("vid", w.USHORT), ("pid", w.USHORT), ("version", w.USHORT)]


class _Capacidades(ctypes.Structure):
    _fields_ = [("uso", w.USHORT), ("pagina", w.USHORT), ("entrada", w.USHORT),
                ("salida", w.USHORT), ("resto", w.USHORT * 28)]


class _Solapado(ctypes.Structure):
    _fields_ = [("interno", ctypes.c_void_p), ("interno_alto", ctypes.c_void_p),
                ("desplazamiento", w.DWORD), ("desplazamiento_alto", w.DWORD),
                ("evento", w.HANDLE)]


def _firma(funcion, resultado, *argumentos):
    funcion.restype = resultado
    funcion.argtypes = argumentos


_firma(_k32.CreateFileW, w.HANDLE, w.LPCWSTR, w.DWORD, w.DWORD, ctypes.c_void_p, w.DWORD, w.DWORD, w.HANDLE)
_firma(_k32.CloseHandle, w.BOOL, w.HANDLE)
_firma(_k32.CreateEventW, w.HANDLE, ctypes.c_void_p, w.BOOL, w.BOOL, w.LPCWSTR)
_firma(_k32.ResetEvent, w.BOOL, w.HANDLE)
_firma(_k32.WaitForSingleObject, w.DWORD, w.HANDLE, w.DWORD)
_firma(_k32.CancelIoEx, w.BOOL, w.HANDLE, ctypes.POINTER(_Solapado))
_firma(_k32.GetOverlappedResult, w.BOOL, w.HANDLE, ctypes.POINTER(_Solapado), ctypes.POINTER(w.DWORD), w.BOOL)
for _f in (_k32.ReadFile, _k32.WriteFile):
    _firma(_f, w.BOOL, w.HANDLE, ctypes.c_void_p, w.DWORD, ctypes.c_void_p, ctypes.POINTER(_Solapado))
_firma(_hid.HidD_GetHidGuid, None, ctypes.POINTER(_Guid))
_firma(_hid.HidD_GetAttributes, w.BOOLEAN, w.HANDLE, ctypes.POINTER(_Atributos))
_firma(_hid.HidD_GetPreparsedData, w.BOOLEAN, w.HANDLE, ctypes.POINTER(ctypes.c_void_p))
_firma(_hid.HidD_FreePreparsedData, w.BOOLEAN, ctypes.c_void_p)
_firma(_hid.HidD_FlushQueue, w.BOOLEAN, w.HANDLE)
_firma(_hid.HidP_GetCaps, w.LONG, ctypes.c_void_p, ctypes.POINTER(_Capacidades))
_firma(_setup.SetupDiGetClassDevsW, w.HANDLE, ctypes.POINTER(_Guid), w.LPCWSTR, w.HWND, w.DWORD)
_firma(_setup.SetupDiEnumDeviceInterfaces, w.BOOL, w.HANDLE, ctypes.c_void_p, ctypes.POINTER(_Guid),
       w.DWORD, ctypes.POINTER(_Interfaz))
_firma(_setup.SetupDiGetDeviceInterfaceDetailW, w.BOOL, w.HANDLE, ctypes.POINTER(_Interfaz),
       ctypes.c_void_p, w.DWORD, ctypes.POINTER(w.DWORD), ctypes.c_void_p)
_firma(_setup.SetupDiDestroyDeviceInfoList, w.BOOL, w.HANDLE)


def _error(accion: str) -> OSError:
    codigo = ctypes.get_last_error()
    return OSError(f"{accion}: {ctypes.FormatError(codigo).strip()} ({codigo})")


def _rutas_hid() -> list[str]:
    guid = _Guid()
    _hid.HidD_GetHidGuid(ctypes.byref(guid))
    lista = _setup.SetupDiGetClassDevsW(ctypes.byref(guid), None, None, _PRESENTES_E_INTERFAZ)
    if lista == _INVALIDO:
        raise _error("No se pudieron listar los dispositivos")
    rutas = []
    try:
        interfaz = _Interfaz(tam=ctypes.sizeof(_Interfaz))
        indice = 0
        while _setup.SetupDiEnumDeviceInterfaces(lista, None, ctypes.byref(guid), indice, ctypes.byref(interfaz)):
            indice += 1
            tamano = w.DWORD()
            _setup.SetupDiGetDeviceInterfaceDetailW(lista, ctypes.byref(interfaz), None, 0, ctypes.byref(tamano), None)
            if tamano.value <= 4:
                continue
            bufer = ctypes.create_string_buffer(tamano.value)
            # cbSize de la parte fija: 8 en 64 bits, 6 en 32 bits.
            ctypes.cast(bufer, ctypes.POINTER(w.DWORD))[0] = 8 if ctypes.sizeof(ctypes.c_void_p) == 8 else 6
            if _setup.SetupDiGetDeviceInterfaceDetailW(lista, ctypes.byref(interfaz), bufer, tamano, None, None):
                rutas.append(ctypes.wstring_at(ctypes.addressof(bufer) + 4))
    finally:
        _setup.SetupDiDestroyDeviceInfoList(lista)
    return rutas


def _es_la_base(ruta: str) -> bool:
    if f"vid_{protocolo.VID:04x}&pid_{protocolo.PID:04x}" not in ruta.lower():
        return False
    manija = _k32.CreateFileW(ruta, 0, _COMPARTIR, None, _ABRIR_EXISTENTE, 0, None)
    if manija == _INVALIDO:
        return False
    try:
        atributos = _Atributos(tam=ctypes.sizeof(_Atributos))
        if not _hid.HidD_GetAttributes(manija, ctypes.byref(atributos)):
            return False
        datos = ctypes.c_void_p()
        if not _hid.HidD_GetPreparsedData(manija, ctypes.byref(datos)):
            return False
        capacidades = _Capacidades()
        _hid.HidP_GetCaps(datos, ctypes.byref(capacidades))
        _hid.HidD_FreePreparsedData(datos)
        return ((atributos.vid, atributos.pid) == (protocolo.VID, protocolo.PID)
                and (capacidades.pagina, capacidades.uso) == (protocolo.PAGINA_USO, protocolo.USO)
                and capacidades.entrada == capacidades.salida == protocolo.TAMANO)
    finally:
        _k32.CloseHandle(manija)


class Base:
    """Conexión abierta con la base. La usa un solo hilo."""

    def __init__(self, ruta: str):
        self._evento = None
        self._manija = _k32.CreateFileW(ruta, _LEER_ESCRIBIR, _COMPARTIR, None, _ABRIR_EXISTENTE, _SOLAPADO, None)
        if self._manija == _INVALIDO:
            self._manija = None
            raise _error("No se pudo abrir la base")
        self._evento = _k32.CreateEventW(None, True, False, None)
        if not self._evento:
            fallo = _error("No se pudo preparar la conexión")
            self.cerrar()
            raise fallo

    def _transferir(self, funcion, bufer, espera_ms: int) -> int | None:
        """Lee o escribe con límite de tiempo. Devuelve los bytes movidos, o None si se agotó."""
        if self._manija is None:
            raise OSError("La conexión con la base está cerrada")
        _k32.ResetEvent(self._evento)
        solapado = _Solapado(evento=self._evento)
        if not funcion(self._manija, bufer, len(bufer), None, ctypes.byref(solapado)):
            if ctypes.get_last_error() != _PENDIENTE:
                raise _error("La base no responde")
            if _k32.WaitForSingleObject(self._evento, espera_ms) != 0:
                _k32.CancelIoEx(self._manija, ctypes.byref(solapado))
        movidos = w.DWORD()
        # Se espera siempre al final: Windows usa el búfer hasta que la operación termina.
        if not _k32.GetOverlappedResult(self._manija, ctypes.byref(solapado), ctypes.byref(movidos), True):
            if ctypes.get_last_error() == 995:  # cancelada por tiempo agotado
                return None
            raise _error("La base no responde")
        return movidos.value

    def escribir(self, paquete: bytes, espera_ms: int = 1000) -> None:
        protocolo.validar(paquete)  # última barrera: nada fuera de la lista blanca llega al USB
        bufer = (ctypes.c_ubyte * len(paquete)).from_buffer_copy(paquete)
        if self._transferir(_k32.WriteFile, bufer, espera_ms) is None:
            raise OSError("La base no aceptó el mensaje a tiempo")

    def leer(self, espera_ms: int) -> bytes | None:
        bufer = (ctypes.c_ubyte * protocolo.TAMANO)()
        movidos = self._transferir(_k32.ReadFile, bufer, espera_ms)
        return None if movidos is None else bytes(bufer[:movidos])

    def vaciar(self) -> None:
        """Descarta las respuestas viejas que nadie leyó."""
        _hid.HidD_FlushQueue(self._manija)

    def cerrar(self) -> None:
        if self._manija is not None:
            _k32.CloseHandle(self._manija)
            self._manija = None
        if self._evento:
            _k32.CloseHandle(self._evento)
            self._evento = None


def abrir_base() -> Base | None:
    """Abre la interfaz de luces de la base, o devuelve None si no está conectada."""
    for ruta in _rutas_hid():
        if _es_la_base(ruta):
            return Base(ruta)
    return None
