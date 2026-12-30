# dock

Código de la app, de lo más bajo a lo más alto.

| Archivo | Qué hace |
|---|---|
| `protocolo.py` | Construye los mensajes de luz y guarda la lista blanca de comandos. No toca el USB. |
| `usb_hid.py` | Encuentra la base y le escribe con funciones de Windows, con límite de tiempo. |
| `servicio.py` | Hilo que mantiene la conexión, repite el cuadro del anillo y se reconecta solo. |
| `ajustes.py` | Lee, valida y guarda `ajustes.json`. |
| `historial.py` | Combinaciones usadas y fijadas, en `historial.json`. |
| `bandeja.py` | Icono junto al reloj y su menú. |
| `sistema.py` | Una sola copia abierta e inicio con Windows (clave `Run` del usuario). |
| `app.py` | Une todo. La ventana solo existe mientras está abierta. |
| `ventana.py` | Interfaz: vista previa y controles. |

**Hilos:** la bandeja y el servicio nunca tocan la ventana; dejan la acción en `App.pendientes`
y la ejecuta el hilo principal.
