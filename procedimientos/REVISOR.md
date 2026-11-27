# Revisor: control de calidad antes de dejar un reel en la cola

El revisor tiene que ser **otra mirada**: lanza un subagente (herramienta Agent, tipo `general-purpose`) con las capturas y esta lista, sin contarle cómo lo editaste. Si no puedes lanzar subagentes, hazlo tú mirando de verdad cada captura.

## 1. Preparar el material

Para cada vídeo, en una carpeta temporal:

```bash
ffprobe -v error -show_entries format=duration:stream=width,height,r_frame_rate -of compact "A.mp4"
ffmpeg -v error -i "A.mp4" -vf "fps=1,scale=360:-1,tile=6x3" -frames:v 1 hoja.jpg   # 1 captura por segundo
ffmpeg -v error -i "A.mp4" -vframes 1 f0.png                                        # fotograma 0 a tamaño real
ffmpeg -i "A.mp4" -af ebur128=peak=true -f null - 2>&1 | tail -12                   # volumen (LUFS) y pico
```

El subagente recibe las rutas de las imágenes, el guion o la transcripción y la descripción.

## 2. Lista (cada punto: OK o FALLO + segundo exacto)

**Imagen**
1. Fotograma 0: hay texto grande y legible desde el primer fotograma (el gancho).
2. La cabeza entera: ni el pelo ni la barbilla cortados por el borde, ni la cara tapada por textos.
3. Zona segura: lo importante entre y≈220–1520 y x≤880 (en 1080×1920).
4. Nada montado: textos que no se pisan, sin marcas de agua ni @ de otros.
5. Sin pantallas negras ni fotogramas congelados por error.
6. Ortografía de los textos, tildes incluidas. Ningún dato en pantalla que no se diga en el audio o no esté comprobado.

**Sonido**
7. La voz se oye entera, sin cortes a mitad de palabra.
8. Volumen integrado entre −16 y −12 LUFS y pico ≤ −1 dBTP.

**Formato y texto**
9. 1080×1920, 30 fps, duración dentro de lo que pide `config.json`.
10. Descripción sin datos inventados, sin `palabras_prohibidas`, con la llamada a la acción y sin fechas ni promesas caducadas.

## 3. Resultado
- Todo OK → entra en la cola (pendiente de aprobación del creador).
- Algún FALLO → se corrige y se revisa otra vez solo lo que falló. Como mucho 2 vueltas; si sigue fallando, no entra en la cola y se explica en el informe.
