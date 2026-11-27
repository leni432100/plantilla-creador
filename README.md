# Plantilla del creador: vigía, guiones y reels de prueba con Claude Code

Una automatización para creadores de contenido que funciona en tu propio ordenador con **Claude Code**:

1. **Vigía de cuentas similares** (cada mañana): revisa cuentas parecidas de tu nicho, detecta los reels y posts que les funcionan y saca ideas para ti.
2. **Guiones** (después del vigía): escribe guiones cortos para que los leas y los grabes, y te los deja en una carpeta (o en tu Google Drive).
3. **Reels de prueba** (cuando grabas): prepara versiones con ganchos distintos y las sube como *reels de prueba* de Instagram, **solo cuando tú las apruebas**.
4. **Vigilante** (cada 2 h): comprueba que todo se ha ejecutado y te avisa si algo falla o si el token va a caducar.

Todo con la **API oficial de Instagram** (Graph API de Meta). Nada de contraseñas en apps raras, nada de bots que imiten a una persona y nada de endpoints privados: así tu cuenta no corre riesgo de restricción por automatización.

> Tiempo de instalación: unos 45–60 minutos la primera vez. No hace falta saber programar: solo copiar, pegar y seguir los pasos.

---

## Qué necesitas

- Un ordenador (Windows o Mac) que esté encendido a las horas de las tareas. Las tareas programadas de Claude Code se ejecutan solo con el ordenador encendido y la app de Claude abierta.
- **Claude Code** (la app de escritorio de Claude, pestaña *Code*) con un plan que lo incluya.
- **Python 3.9 o más nuevo.** Windows: instálalo desde [python.org/downloads](https://www.python.org/downloads/) y, en el instalador, **marca «Add python.exe to PATH»**. Mac: suele venir; si no, desde la misma página.
- **ffmpeg** (opcional, para editar los reels): Windows, abre PowerShell y escribe `winget install ffmpeg`; Mac, `brew install ffmpeg`. Sin ffmpeg las tareas funcionan igual, pero los reels no se editan.
- Una cuenta de **Instagram profesional** (de creador o de empresa) unida a una **Página de Facebook**.
- **Git** (opcional, para guardar cambios de la plantilla).

---

## Paso 1. Instagram profesional + Página de Facebook

La API oficial solo funciona con cuentas profesionales unidas a una Página.

1. En Instagram: **Configuración → Tipo de cuenta y herramientas → Cambiar a cuenta profesional** (elige *Creador*).
2. Si no tienes Página de Facebook, créala en [facebook.com/pages/create](https://www.facebook.com/pages/create) (puede tener tu nombre de creador).
3. Une las dos: en la Página de Facebook, **Configuración → Cuentas vinculadas → Instagram → Conectar cuenta**. (También se puede desde Instagram: *Centro de cuentas*.)

## Paso 2. Crear tu app de Meta

1. Entra en [developers.facebook.com](https://developers.facebook.com/) con tu Facebook y pulsa **Empezar** para registrarte como desarrollador (es gratis).
2. Ve a **Mis apps → Crear app**.
3. Ponle un nombre cualquiera (por ejemplo, «Mi automatización») y tu correo.
4. Cuando te pregunte el caso de uso, elige **Otro** y después el tipo **Empresa** (*Business*). Si la pantalla ha cambiado, busca la opción que permite añadir el producto **«API de Instagram con inicio de sesión de Facebook»** (*Instagram Graph API*).
5. Dentro de la app, en **Añadir productos**, añade **Instagram** (configuración con inicio de sesión de Facebook).
6. Deja la app en modo **Desarrollo**: para usarla tú solo con tu cuenta no hace falta pasar la revisión de Meta. Tu usuario de Facebook ya es administrador de la app.

## Paso 3. Conseguir el token (acceso)

El token es como una llave para que la plantilla hable con tu Instagram. **Es secreto: no lo mandes a nadie ni lo pegues en un chat.**

1. Abre el **Explorador de la API Graph**: [developers.facebook.com/tools/explorer](https://developers.facebook.com/tools/explorer/).
2. Arriba a la derecha, en **App de Meta**, elige tu app.
3. En **Usuario o página**, elige **Token de usuario**.
4. En **Permisos**, añade estos (escríbelos en el buscador):
   - `instagram_basic`
   - `instagram_content_publish`
   - `instagram_manage_insights`
   - `pages_show_list`
   - `pages_read_engagement`
   - `business_management`
5. Pulsa **Generate Access Token**. Se abre una ventana de Facebook: acepta, y **marca tu Página y tu Instagram** cuando te lo pregunte.
6. Ese token dura solo 1–2 horas. Para alargarlo a unos **60 días**:
   - copia el token, abre el **Depurador de tokens**: [developers.facebook.com/tools/debug/accesstoken](https://developers.facebook.com/tools/debug/accesstoken/);
   - pégalo, pulsa **Depurar** y abajo del todo **Ampliar token de acceso** (*Extend Access Token*);
   - copia el token nuevo que aparece. **Ese es el que vas a usar.**
7. Apunta la fecha de hoy: lo necesitas en el paso 4. El vigilante te avisará cuando falte una semana para que caduque; entonces repites este paso 3.

## Paso 4. Descargar la plantilla y poner el token

1. Descarga la plantilla: en la página de GitHub del repositorio, pulsa el botón verde **Code → Download ZIP**, descomprímelo y deja la carpeta `plantilla-creador` en tu ordenador, por ejemplo en `Documentos`.
2. Dentro de la carpeta, haz una copia de **`.env.example`** y llámala **`.env`** (sin nada más). En Windows, si no ves los archivos que empiezan por punto, en el Explorador: **Vista → Mostrar → Elementos ocultos**.
3. Abre `.env` con el Bloc de notas y cambia:
   - `IG_ACCESS_TOKEN=` → pega el token largo del paso 3;
   - `IG_TOKEN_FECHA=` → la fecha de hoy, como `2026-12-01`.
4. Guarda. Ahora abre una terminal **dentro de la carpeta** (Windows: en el Explorador, clic derecho dentro de la carpeta → **Abrir en Terminal**; Mac: clic derecho en la carpeta → **Nuevo Terminal en la carpeta**) y escribe:

   ```
   python herramientas/ig.py cuentas
   ```

   (En Mac, si `python` no existe, usa `python3`.) Te saldrá algo como `Página «...» → Instagram tu_usuario → IG_USER_ID=1784...`.
5. Copia ese número en el `.env`, en `IG_USER_ID=`, y guarda.
6. Comprueba que todo va bien:

   ```
   python herramientas/ig.py comprobar
   ```

   Tiene que decir «Token válido» y «Instagram conectado» con tus seguidores. Si dice «NO FUNCIONA», el mensaje te dice qué falta (normalmente un permiso del paso 3 o no haber marcado la Página).

## Paso 5. Rellenar la configuración

1. Haz una copia de **`config.example.json`** y llámala **`config.json`**.
2. Ábrela con el Bloc de notas y cambia todo lo que está en MAYÚSCULAS: tu nombre, tu @ (sin la arroba), tu nicho, tu público, tu tono, tus temas, lo que no quieres tocar nunca y tu llamada a la acción.
3. En **`cuentas_similares`**, pon entre 5 y 30 cuentas de tu nicho que te gusten (sin @). Tienen que ser **profesionales**: las personales no se pueden consultar con la API oficial. Si una da error en el vigía, quítala.
4. En **`reels_prueba`**: tus horas de publicación, tu zona horaria y cuántos como máximo al día. Deja `"activado": false` hasta que hayas probado el resto.
5. Copia también `procedimientos/APRENDIZAJES.example.md` como `procedimientos/APRENDIZAJES.md` y, si quieres, escribe ahí lo que ya sabes que te funciona.

> Truco: si te cuesta, abre Claude Code en la carpeta y dile «Ayúdame a rellenar config.json: mi nicho es ..., hablo así ..., y estas son cuentas que me gustan: ...». **Pero no le pegues nunca el token**: el `.env` lo rellenas tú.

Prueba el vigía a mano:

```
python herramientas/ig.py vigia
```

Tiene que decir cuántas cuentas ha revisado y cuántas publicaciones que funcionan ha encontrado.

## Paso 6. Instalar las tareas programadas en Claude Code

1. Abre la app de Claude, pestaña **Code**, y abre (o elige como carpeta de trabajo) **la carpeta de la plantilla**.
2. Pega este mensaje tal cual:

   > Instala las tareas programadas de esta plantilla. Para cada carpeta de `tareas/`, crea una tarea programada con el mismo nombre y como instrucciones el contenido de su `SKILL.md` (sin la cabecera entre `---`), cambiando `RUTA_PLANTILLA` por la ruta completa de esta carpeta. Horarios: `vigia-cuentas` a las 7:00 todos los días (`0 7 * * *`), `guiones` a las 8:00 (`0 8 * * *`), `reels-prueba` cada hora de 9:05 a 22:05 (`5 9-22 * * *`) y `vigilante` cada 2 horas en punto (`0 */2 * * *`). No ejecutes ninguna todavía. Al terminar, enséñame la lista de tareas con su horario.

3. Claude te enseñará las 4 tareas. Puede que te pida permiso para crearlas: acéptalo.
4. Para probar, dile: «Ejecuta ahora la tarea vigia-cuentas». Cuando acabe, «Ejecuta ahora la tarea guiones». Mira la carpeta `guiones/`: ahí estarán los guiones de hoy.
5. En el panel de tareas programadas de la app (en la barra lateral) puedes ver cada tarea, su historial, pausarla o cambiarle la hora.

> **Permisos:** la primera vez, las tareas pueden quedarse esperando a que apruebes un permiso (por ejemplo, ejecutar `python`). Ejecuta cada tarea una vez a mano mientras miras y, cuando la app pregunte, elige permitir siempre esa orden en esta carpeta.

## Paso 7. Grabar, aprobar y publicar reels de prueba

1. Lee un guion de `guiones/` y grábalo con el móvil (vertical).
2. Pasa el vídeo a la carpeta **`reels/entrada/`** de la plantilla.
3. Cuando ya hayas probado todo lo anterior, en `config.json` pon `"activado": true` dentro de `reels_prueba`.
4. A las 9:05 del día siguiente, la tarea `reels-prueba` prepara 2–3 versiones con ganchos distintos, las revisa y **las deja pendientes**. No se publica nada todavía.
5. **Tú apruebas.** Abre una terminal en la carpeta y escribe:

   ```
   python herramientas/ig.py aprobar
   ```

   Te enseña cada reel pendiente (vídeo, descripción y hora). Puedes abrir el vídeo de `reels/` para verlo. Escribe **SI** para aprobar, **NO** para rechazar o Enter para dejarlo para luego.
6. A su hora, la tarea publica **solo lo que aprobaste**, con el vídeo y el texto exactos que viste. Si se cambia algo después de aprobarlo, vuelve a quedar pendiente.

Qué es un **reel de prueba**: Instagram se lo enseña primero a gente que no te sigue. Con el modo `MANUAL` tú decides después en la app si pasa a ser un reel normal; con `SS_PERFORMANCE`, Instagram lo pasa solo si funciona; con `NO`, se publica como reel normal.

**Seguridad de la aprobación:** la orden `aprobar` solo funciona si la escribes tú en una terminal; una tarea automática no puede aprobar. Además, nunca se reintenta solo un reel que se cortó a mitad de publicar (para que no salga dos veces): queda como «revisar» y lo miras tú.

---

## Día a día

| Hora | Qué pasa | Qué haces tú |
|---|---|---|
| 7:00 | El vigía deja la lista de ideas en `datos/vigia/` | Nada (léela si quieres) |
| 8:00 | Guiones listos en `guiones/AAAA-MM-DD/` | Leer y grabar |
| Cuando grabas | — | Pasar el vídeo a `reels/entrada/` |
| 9:05 | Versiones de prueba preparadas y pendientes | `python herramientas/ig.py aprobar` |
| A su hora | Se publican las aprobadas | Mirar cómo van |
| Cada 2 h | El vigilante revisa | Leer `AVISOS.md` si hay algo |

Una vez a la semana, guarda tus cifras y aprende de ellas:

```
python herramientas/ig.py metricas
```

y dile a Claude: «Lee datos/metricas.json y actualiza procedimientos/APRENDIZAJES.md». Las tareas lo usarán para hacer mejores guiones.

## Si algo falla

| Mensaje | Qué hacer |
|---|---|
| «El token ha caducado» | Repite el paso 3 y cambia el token y la fecha en `.env`. |
| «Al token le falta un permiso» | Repite el paso 3 marcando todos los permisos y tu Página. |
| «No se ve ningún Instagram profesional» | Revisa el paso 1 (cuenta profesional unida a la Página). |
| Una cuenta similar da error en el vigía | Es personal o la ha cambiado de nombre: quítala de `config.json`. |
| «Meta rechazó la subida del vídeo» | Prueba con un vídeo más corto o más ligero. Si sigue, sube el vídeo a una dirección pública `https://` (por ejemplo, tu almacenamiento web) y prepáralo con `--video-url` en lugar de `--video`. |
| «Meta pide ir más despacio» | Has hecho muchas llamadas: espera una hora. Baja `max_cuentas_por_ronda` en `config.json`. |
| Un reel queda «caducada» | El ordenador estaba apagado a su hora. Que la tarea lo vuelva a preparar o hazlo tú con `preparar`. |
| Las tareas no se ejecutan | El ordenador o la app de Claude estaban cerrados. El vigilante relanza las seguras; la de reels no se relanza sola. |

## Privacidad y seguridad

- `.env` (tu token) y `config.json` (tus datos) **no se suben nunca** a git: están en `.gitignore`. Si compartes la plantilla con alguien, comparte la carpeta **sin** esos dos archivos.
- Si crees que alguien ha visto tu token, revócalo: en Facebook, **Configuración → Seguridad e inicio de sesión → Apps y sitios web**, quita tu app, y genera uno nuevo (paso 3).
- La plantilla solo usa `graph.facebook.com` y la subida oficial `rupload.facebook.com`. Puedes comprobarlo en `herramientas/ig.py`.
- Las tareas tienen prohibido publicar sin tu aprobación, poner contraseñas, resolver CAPTCHAs, pagar nada o mostrar tu token (ver `CLAUDE.md`).

## Estructura

```
plantilla-creador/
├─ README.md                 este archivo
├─ CLAUDE.md                 reglas que Claude sigue siempre en esta carpeta
├─ config.example.json       → copia como config.json (tus datos)
├─ .env.example              → copia como .env (tu token, secreto)
├─ tareas/                   las 4 tareas programadas (SKILL.md)
├─ procedimientos/           estilo, revisor, aprendizajes, mejoras
├─ herramientas/ig.py        conexión con la API oficial de Instagram
├─ datos/                    lo que mide el vigía y tus cifras
├─ guiones/                  los guiones de cada día
├─ reels/entrada/            aquí dejas tus vídeos grabados
└─ cola/                     reels pendientes, aprobados y publicados
```
