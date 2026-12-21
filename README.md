# Programas de Psicología (UBA), de escaneo a texto

Programa que lee los programas de las materias de la Licenciatura en Psicología de la UBA publicados en el [Sistema Académico de la Facultad](http://academica.psi.uba.ar/Psi/Ope521_.php), de 1959 a hoy, y los pasa a texto para poder analizarlos.

En este repositorio está **solo el programa**. Los textos no se publican acá: cada corrida deja su resultado cifrado en una rama `salida-N`, que se abre con una clave que no está en GitHub.

## Qué hace

1. Arma la lista de programas de cada período.
2. Baja cada uno y lo lee según su formato: página web (2008 a 2010), PDF con texto (desde 2011) o escaneo (hasta 2007, con OCR en castellano e inglés).
3. Guarda los renglones con su posición en la hoja, el tamaño de letra y, en los escaneos, la confianza de la lectura.
4. Si el sitio responde que el programa no está disponible, lo anota como «no figura».

## Cómo se corre

**Actions › Pasar programas a texto › Run workflow**, con los períodos y la cantidad de partes. GitHub corre cinco partes a la vez.

Con `faltan` en lugar de los períodos, lee solo los programas de `faltan.json` (los que quedaron sin leer).

Los pedidos al sitio van de a uno por parte, con pausas e identificados con el correo del EDI.
