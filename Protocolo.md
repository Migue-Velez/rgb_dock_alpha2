# Protocolo de luces de la base

La base se presenta por USB como dos dispositivos: `03F0:0ABE` (audio y radio, no se toca) y
`03F0:08BE` (luces y botones). Los mensajes van a la interfaz 2 de `08BE` (página `FF13`,
uso `FF00`): 64 bytes, `[comando] [subcomando] [datos…]`, rellenos con ceros.

La base confirma cada mensaje con `FF 01 … cmd sub` (bytes 14 y 15); con `FF 02` lo rechaza.

| Mensaje | Efecto |
|---|---|
| `40 01 00 00 <0-255>` | Brillo del anillo. No afecta a los botones. |
| `44 02 00 00` + 20 × RGB | LED 0-19 del anillo (el 0 está a las 6 en punto, en sentido horario). |
| `44 02 01 00` + 1 × RGB | LED 20. |
| `44 01 02` | Muestra el cuadro. |
| `44 03 01 01 00 02` | Prepara los botones. |
| `44 04 00 00` + 6 × RGB | Color de cada botón: 1-3 la fila de arriba y 4-6 la de abajo, de izquierda a derecha. |
| `42 02 02 00 06` | Aplica y guarda los colores de los botones. |

- El anillo no guarda nada: sin cuadros nuevos vuelve al arcoíris en 1-2 s. Se repite cada 0,4 s.
- Los botones sí se guardan. No tienen brillo propio: se atenúa el color. El negro puro se
  ignora, así que «apagado» es `010101`.

## Lo que nunca se envía

`10 02` reinicia la base, y `10`-`15` y `F0`-`FF` son de sistema y firmware. `dock/protocolo.py`
tiene una **lista blanca** con los seis comandos de la tabla, y `dock/usb_hid.py` la comprueba
antes de cada escritura: cualquier otro comando lanza un error y no llega al USB.

## Origen

Protocolo descubierto por ingeniería inversa y publicado por **takatakatakatak** (licencia MIT):
[omarchy-hyperx-alpha2-dock](https://github.com/takatakatakatak/omarchy-hyperx-alpha2-dock) y
[hyperx-alpha2-dock-windows](https://github.com/takatakatakatak/hyperx-alpha2-dock-windows).
Se leyó como referencia; el código de este proyecto es propio y no se descargó ningún programa.
No es un producto oficial de HyperX ni de HP.

Probado en este equipo el 30-12-2026 (base con firmware 61.29): el brillo y los cuadros del
anillo fueron aceptados. Los mensajes de los botones aún no se han enviado a la base real.
