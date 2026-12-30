# RGB Dock Alpha 2

App de Windows para controlar las luces de la base del **HyperX Cloud Alpha 2 Wireless** sin
NGENUITY: color, brillo y apagado del anillo y de los 6 botones.

Usa solo Python y funciones de Windows: sin librerías externas, sin driver, sin permisos de
administrador y sin conexión a internet.

## Uso

Abrir `iniciar.cmd` (requiere Python 3 para Windows). Al cerrar la ventana, la app sigue junto al reloj:

- **Clic:** abre la ventana. **Clic central:** apaga o enciende el anillo. **Clic derecho:** menú y salir.
- **Anillo:** los cambios son inmediatos. La app debe seguir abierta: sin ella, la base vuelve a su
  arcoíris en 1-2 segundos.
- **Botones:** cada uno puede tener su color. Se elige «Todos» o un número (también con clic en el
  dibujo), luego el color, y se envían con «Aplicar a los botones». La base los guarda.
- **Historial:** se abre y se cierra con el botón de la flecha circular, arriba. Guarda solo cada
  combinación de anillo y botones que dure 3 segundos. Un clic la recupera y la envía entera.
  Conserva las 14 últimas; con ★ se fijan hasta 10 para que no se borren. «Limpiar»
  borra el resto, menos las de ★ y la combinación en uso, y pide un segundo clic.
- **Iniciar con Windows:** opcional y desactivado al principio. Si se mueve la carpeta, hay que volver a marcarlo.

## Qué hay aquí

| Elemento | Qué es |
|---|---|
| `iniciar.cmd` | Abre la app. |
| `rgb_dock.pyw` | Punto de entrada: una sola copia abierta, registro de errores y arranque. Con `--bandeja` no muestra la ventana. |
| `dock/` | Código de la app (ver `dock/Dock.md`). |
| `pruebas/` | Pruebas automáticas (ver `pruebas/Pruebas.md`). |
| `Protocolo.md` | Mensajes USB que entiende la base y de dónde salió la información. |
| `LICENSE` | Licencia MIT. |
| `ajustes.json`, `historial.json`, `registro.log` | Se crean solos: preferencias, combinaciones usadas y errores. Fuera de Git. |
| `Pendientes.md`, `Listos.md` | Seguimiento del proyecto. Fuera de Git. |

## Consumo en segundo plano

Medido el 30-12-2026 con la base conectada; CPU como porcentaje de un solo núcleo.

| Variante | CPU | Memoria privada |
|---|---|---|
| Primer diseño, con la ventana oculta | 0,74 % | 21 MB |
| Servicio en Python, sin ventana ni icono | 0,08 % | 12 MB |
| Equivalente mínimo en C# (.NET Framework) | 0,08 % | 22 MB |
| **Diseño actual, en la bandeja** | por debajo de lo medible en 25 s | 14 MB |
| **Diseño actual, tras abrir y cerrar la ventana** | por debajo de lo medible en 15 s | 20 MB |

Por eso se quedó en Python: el gasto venía de mantener viva la ventana, no del lenguaje.

## Licencia

[MIT](LICENSE). Proyecto no oficial, sin relación con HyperX ni HP.
