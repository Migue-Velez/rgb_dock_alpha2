# pruebas

Usan una base simulada: no envían nada al USB. Desde la raíz del proyecto:

    python -m unittest discover -s pruebas -t .

| Archivo | Qué comprueba |
|---|---|
| `test_protocolo.py` | Bytes de cada mensaje y bloqueo de todo comando fuera de la lista blanca. |
| `test_ajustes.py` | Guardado, archivo dañado y valores no válidos. |
| `test_historial.py` | Registro sin repetidos, límite, fijadas, limpieza y archivo dañado. |
| `test_servicio.py` | Repetición del cuadro, envío único de los botones y reconexión. |
| `test_app.py` | App completa: apagar desde la bandeja, abrir y cerrar la ventana, y salir. |
