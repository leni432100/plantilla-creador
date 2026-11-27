#!/usr/bin/env python3
"""Herramienta de la plantilla para hablar con la API OFICIAL de Instagram (Graph API de Meta).

Solo usa endpoints documentados de graph.facebook.com y la subida oficial de rupload.facebook.com.
Nada de endpoints privados, nada de scraping, nada de iniciar sesión con contraseña.
Solo necesita Python 3.9 o más nuevo, sin instalar nada más.

Órdenes (desde la carpeta de la plantilla):
  python herramientas/ig.py comprobar             ¿funciona el token? ¿cuánto le queda?
  python herramientas/ig.py cuentas               muestra el número (IG_USER_ID) de tu Instagram
  python herramientas/ig.py vigia                 revisa las cuentas similares de config.json
  python herramientas/ig.py metricas              guarda las cifras de tus últimas publicaciones
  python herramientas/ig.py preparar ...          deja un reel en la cola, PENDIENTE de aprobación
  python herramientas/ig.py aprobar               TÚ apruebas (o rechazas) lo pendiente; solo en una terminal
  python herramientas/ig.py publicar-pendientes   publica lo aprobado cuya hora ya llegó
  python herramientas/ig.py estado                resumen de la cola (para el vigilante)
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import statistics
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
COLA = RAIZ / "cola"
DATOS = RAIZ / "datos"


# ───────────────────────── configuración ─────────────────────────

def cargar_env() -> dict:
    env = {}
    f = RAIZ / ".env"
    if not f.exists():
        salir("Falta el archivo .env. Copia .env.example como .env y rellénalo (paso 4 del README).")
    for linea in f.read_text(encoding="utf-8").splitlines():
        linea = linea.strip()
        if not linea or linea.startswith("#") or "=" not in linea:
            continue
        k, v = linea.split("=", 1)
        env[k.strip()] = v.strip().strip('"').strip("'")
    return env


def cargar_config() -> dict:
    f = RAIZ / "config.json"
    if not f.exists():
        salir("Falta config.json. Copia config.example.json como config.json y rellénalo (paso 5 del README).")
    return json.loads(f.read_text(encoding="utf-8"))


def salir(msg: str, codigo: int = 1):
    print(msg)
    sys.exit(codigo)


def token_y_cuenta(necesita_cuenta: bool = True) -> tuple[str, str, str]:
    env = cargar_env()
    token = env.get("IG_ACCESS_TOKEN", "")
    cuenta = env.get("IG_USER_ID", "")
    version = env.get("GRAPH_API_VERSION", "v21.0") or "v21.0"
    if not token or token.startswith("PEGA_AQUI"):
        salir("El .env no tiene IG_ACCESS_TOKEN. Mira el paso 3 del README.")
    if necesita_cuenta and (not cuenta or not cuenta.isdigit()):
        salir("El .env no tiene IG_USER_ID (un número). Sácalo con: python herramientas/ig.py cuentas")
    return token, cuenta, version


# ───────────────────────── llamadas a la API ─────────────────────────

class ErrorMeta(Exception):
    pass


def graph(token: str, version: str, metodo: str, ruta: str, params: dict | None = None, cuerpo: dict | None = None) -> dict:
    """Llamada a graph.facebook.com. El token va en la cabecera, nunca en la dirección."""
    url = f"https://graph.facebook.com/{version}/{ruta.lstrip('/')}"
    if params:
        url += "?" + urllib.parse.urlencode(params)
    datos = json.dumps(cuerpo).encode() if cuerpo is not None else None
    req = urllib.request.Request(url, data=datos, method=metodo)
    req.add_header("Authorization", f"Bearer {token}")
    if datos is not None:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read().decode() or "{}")
    except urllib.error.HTTPError as e:
        try:
            err = json.loads(e.read().decode()).get("error", {})
        except Exception:
            err = {}
        codigo = err.get("code")
        texto = str(err.get("error_user_msg") or err.get("message") or f"HTTP {e.code}")[:200]
        if codigo == 190:
            raise ErrorMeta("El token ha caducado o se ha revocado: genera uno nuevo (paso 3 del README).")
        if codigo in (4, 17, 32, 613):
            raise ErrorMeta(f"Meta pide ir más despacio (límite de llamadas). Prueba dentro de una hora. ({texto})")
        if codigo == 10 or (isinstance(codigo, int) and 200 <= codigo < 300):
            raise ErrorMeta(f"Al token le falta un permiso: {texto}")
        raise ErrorMeta(f"Meta respondió con error {codigo}: {texto}")
    except urllib.error.URLError as e:
        raise ErrorMeta(f"No hay conexión con Meta: {e.reason}")


def subir_archivo(uri: str, token: str, archivo: Path):
    """Subida oficial «resumable» del vídeo a la dirección que devuelve Meta (rupload.facebook.com)."""
    contenido = archivo.read_bytes()
    req = urllib.request.Request(uri, data=contenido, method="POST")
    req.add_header("Authorization", f"OAuth {token}")
    req.add_header("offset", "0")
    req.add_header("file_size", str(len(contenido)))
    try:
        with urllib.request.urlopen(req, timeout=900) as r:
            j = json.loads(r.read().decode() or "{}")
    except urllib.error.HTTPError as e:
        raise ErrorMeta(f"Meta rechazó la subida del vídeo (HTTP {e.code}): {e.read().decode()[:200]}")
    if j.get("success") is False or j.get("debug_info"):
        raise ErrorMeta(f"Meta rechazó la subida del vídeo: {str(j)[:200]}")


# ───────────────────────── utilidades ─────────────────────────

def ahora() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc).astimezone()


def sha256(ruta: Path) -> str:
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for bloque in iter(lambda: f.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


def huella(item: dict) -> str:
    """Lo que se aprueba: el vídeo exacto + el texto exacto + la hora + el modo. Si algo cambia, hay que volver a aprobar."""
    partes = [item.get("video_sha256", ""), item.get("video_url", ""), item["caption"], item["publicar_a"], item["modo_prueba"]]
    return hashlib.sha256("\n".join(partes).encode()).hexdigest()


def leer_cola() -> list[tuple[Path, dict]]:
    COLA.mkdir(exist_ok=True)
    out = []
    for f in sorted(COLA.glob("*.json")):
        try:
            out.append((f, json.loads(f.read_text(encoding="utf-8"))))
        except Exception:
            print(f"Aviso: {f.name} no es un JSON válido; se ignora.")
    return out


def guardar(f: Path, item: dict):
    tmp = f.with_suffix(".tmp")
    tmp.write_text(json.dumps(item, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(f)


# ───────────────────────── órdenes ─────────────────────────

def cmd_comprobar(_a):
    token, cuenta, version = token_y_cuenta(necesita_cuenta=False)
    env = cargar_env()
    try:
        yo = graph(token, version, "GET", "me", {"fields": "id,name"})
        print(f"Token válido (usuario de Facebook: {yo.get('name', '?')}).")
        if cuenta and cuenta.isdigit():
            ig = graph(token, version, "GET", cuenta, {"fields": "username,followers_count,media_count"})
            print(f"Instagram conectado: {ig.get('username')} · {ig.get('followers_count')} seguidores · {ig.get('media_count')} publicaciones.")
            lim = graph(token, version, "GET", f"{cuenta}/content_publishing_limit", {"fields": "config,quota_usage"})
            d = (lim.get("data") or [{}])[0]
            print(f"Publicaciones por la API en las últimas 24 h: {d.get('quota_usage', '?')} de {d.get('config', {}).get('quota_total', '?')}.")
        else:
            print("Falta IG_USER_ID en el .env: ejecuta «python herramientas/ig.py cuentas».")
    except ErrorMeta as e:
        salir(f"NO FUNCIONA: {e}")
    fecha = env.get("IG_TOKEN_FECHA", "")
    try:
        dias = (dt.date.today() - dt.date.fromisoformat(fecha)).days
        print(f"El token tiene {dias} días (los de larga duración duran unos 60).")
        if dias >= 50:
            print("AVISO: renueva el token pronto (paso 3 del README).")
    except ValueError:
        print("Pon en IG_TOKEN_FECHA el día en que generaste el token (AAAA-MM-DD) para que te avise antes de que caduque.")


def cmd_cuentas(_a):
    token, _, version = token_y_cuenta(necesita_cuenta=False)
    try:
        r = graph(token, version, "GET", "me/accounts", {"fields": "name,instagram_business_account{id,username}"})
    except ErrorMeta as e:
        salir(f"NO FUNCIONA: {e}")
    hay = False
    for p in r.get("data", []):
        ig = p.get("instagram_business_account")
        if ig:
            hay = True
            print(f"Página «{p.get('name')}» → Instagram {ig.get('username')} → IG_USER_ID={ig.get('id')}")
        else:
            print(f"Página «{p.get('name')}» → sin Instagram profesional conectado")
    if not hay:
        print("No se ve ningún Instagram profesional. Revisa el paso 1 del README (Instagram profesional unido a una Página de Facebook) y que marcaste la Página al generar el token.")


def cmd_vigia(_a):
    """Business Discovery: la forma oficial de ver las cifras públicas de otras cuentas profesionales."""
    token, cuenta, version = token_y_cuenta()
    cfg = cargar_config()
    v = cfg.get("vigia", {})
    cuentas = [c.strip().lstrip("@") for c in cfg.get("cuentas_similares", []) if c and not c.isupper()]
    cuentas = cuentas[: int(v.get("max_cuentas_por_ronda", 20))]
    n = int(v.get("publicaciones_por_cuenta", 25))
    dias = int(v.get("dias_atras", 30))
    umbral = float(v.get("veces_su_mediana_para_ser_viral", 3))
    if not cuentas:
        salir("No hay cuentas en «cuentas_similares» de config.json.")
    limite = ahora() - dt.timedelta(days=dias)
    resultado = {"fecha": ahora().isoformat(timespec="minutes"), "cuentas": [], "virales": [], "errores": []}
    campos_media = "id,caption,media_type,media_product_type,like_count,comments_count,timestamp,permalink"
    for usuario in cuentas:
        campos = f"business_discovery.username({usuario}){{username,followers_count,media_count,media.limit({n}){{{campos_media}}}}}"
        try:
            r = graph(token, version, "GET", cuenta, {"fields": campos})
        except ErrorMeta as e:
            resultado["errores"].append(f"{usuario}: {e}")
            if "despacio" in str(e):
                break
            continue
        bd = r.get("business_discovery", {})
        seguidores = bd.get("followers_count") or 0
        posts = []
        for m in bd.get("media", {}).get("data", []):
            interaccion = (m.get("like_count") or 0) + (m.get("comments_count") or 0)
            posts.append({**m, "interaccion": interaccion})
        mediana = statistics.median([p["interaccion"] for p in posts]) if posts else 0
        resultado["cuentas"].append({"usuario": usuario, "seguidores": seguidores, "mediana_interaccion": mediana, "revisadas": len(posts)})
        for p in posts:
            try:
                fecha = dt.datetime.fromisoformat(p["timestamp"].replace("+0000", "+00:00"))
            except Exception:
                continue
            if fecha < limite or not mediana:
                continue
            veces = p["interaccion"] / mediana
            if veces >= umbral:
                resultado["virales"].append({
                    "usuario": usuario, "seguidores": seguidores, "tipo": p.get("media_product_type") or p.get("media_type"),
                    "fecha": p["timestamp"], "enlace": p.get("permalink"), "likes": p.get("like_count"),
                    "comentarios": p.get("comments_count"), "veces_su_mediana": round(veces, 1),
                    "texto": (p.get("caption") or "")[:600],
                })
        time.sleep(2)  # despacio: nada de ráfagas
    resultado["virales"].sort(key=lambda x: x["veces_su_mediana"], reverse=True)
    carpeta = DATOS / "vigia"
    carpeta.mkdir(parents=True, exist_ok=True)
    salida = carpeta / f"{dt.date.today().isoformat()}-api.json"
    salida.write_text(json.dumps(resultado, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Cuentas revisadas: {len(resultado['cuentas'])} · publicaciones que funcionan: {len(resultado['virales'])} · errores: {len(resultado['errores'])}")
    print(f"Guardado en {salida.relative_to(RAIZ)}")
    for e in resultado["errores"]:
        print("  error:", e)


def cmd_metricas(_a):
    token, cuenta, version = token_y_cuenta()
    try:
        r = graph(token, version, "GET", f"{cuenta}/media", {"fields": "id,caption,media_product_type,timestamp,permalink,like_count,comments_count", "limit": 25})
    except ErrorMeta as e:
        salir(f"NO FUNCIONA: {e}")
    lista = []
    for m in r.get("data", []):
        fila = {k: m.get(k) for k in ("id", "media_product_type", "timestamp", "permalink", "like_count", "comments_count")}
        fila["texto"] = (m.get("caption") or "")[:200]
        metricas = "views,reach,saved,shares,ig_reels_avg_watch_time" if m.get("media_product_type") == "REELS" else "views,reach,saved,shares"
        try:
            ins = graph(token, version, "GET", f"{m['id']}/insights", {"metric": metricas})
            for d in ins.get("data", []):
                fila[d["name"]] = (d.get("values") or [{}])[0].get("value")
        except ErrorMeta as e:
            fila["insights_error"] = str(e)[:120]
        lista.append(fila)
        time.sleep(0.5)
    DATOS.mkdir(exist_ok=True)
    f = DATOS / "metricas.json"
    f.write_text(json.dumps({"fecha": ahora().isoformat(timespec="minutes"), "publicaciones": lista}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Guardadas las cifras de {len(lista)} publicaciones en {f.relative_to(RAIZ)}")


def cmd_preparar(a):
    cfg = cargar_config().get("reels_prueba", {})
    modo = (a.modo or cfg.get("modo_prueba") or "MANUAL").upper()
    if modo not in ("MANUAL", "SS_PERFORMANCE", "NO"):
        salir("--modo tiene que ser MANUAL, SS_PERFORMANCE o NO.")
    if not a.video and not a.video_url:
        salir("Indica --video RUTA (archivo .mp4) o --video-url https://... (dirección pública del vídeo).")
    item = {"id": a.id, "estado": "pendiente", "creado": ahora().isoformat(timespec="seconds"), "modo_prueba": modo}
    if a.video:
        v = Path(a.video).resolve()
        if not v.exists() or v.suffix.lower() not in (".mp4", ".mov"):
            salir(f"No encuentro el vídeo {v} (tiene que ser .mp4 o .mov).")
        mb = v.stat().st_size / 1e6
        if mb > 300:
            salir(f"El vídeo pesa {mb:.0f} MB; Instagram admite como mucho 300 MB para reels.")
        item["video"] = str(v)
        item["video_sha256"] = sha256(v)
    if a.video_url:
        if not a.video_url.startswith("https://"):
            salir("--video-url tiene que empezar por https://")
        item["video_url"] = a.video_url
    caption = Path(a.texto).read_text(encoding="utf-8").strip() if a.texto else ""
    if len(caption) > 2200:
        salir(f"La descripción tiene {len(caption)} caracteres; Instagram admite 2.200.")
    if caption.count("#") > 30:
        salir("La descripción tiene más de 30 hashtags; Instagram no lo admite.")
    item["caption"] = caption
    try:
        hora = dt.datetime.fromisoformat(a.hora)
        if hora.tzinfo is None:
            hora = dt.datetime.fromisoformat(a.hora + str(cfg.get("zona_horaria", "+01:00")))
    except ValueError:
        salir("--hora tiene que ser como 2026-12-01T14:00 (o con zona: 2026-12-01T14:00+01:00).")
    item["publicar_a"] = hora.isoformat(timespec="minutes")
    item["notas"] = a.notas or ""
    COLA.mkdir(exist_ok=True)
    f = COLA / f"{a.id}.json"
    if f.exists():
        salir(f"Ya hay algo en la cola con el id {a.id}. Usa otro id.")
    guardar(f, item)
    print(f"En la cola, PENDIENTE de tu aprobación: {f.relative_to(RAIZ)} · sale el {item['publicar_a']} · modo {modo}")
    print("Para aprobarlo, abre una terminal en esta carpeta y escribe: python herramientas/ig.py aprobar")


def es_terminal_real() -> bool:
    """True solo si hay una persona con un teclado: una consola o terminal de verdad, no una tubería ni el dispositivo nulo."""
    if not sys.stdin.isatty():
        return False
    if os.name == "nt":
        # En Windows, el dispositivo nulo (NUL) también dice ser «tty»: se comprueba que sea una consola de verdad.
        try:
            import ctypes
            import msvcrt
            modo = ctypes.c_uint32()
            return bool(ctypes.windll.kernel32.GetConsoleMode(msvcrt.get_osfhandle(sys.stdin.fileno()), ctypes.byref(modo)))
        except Exception:
            return False
    return True


def preguntar(texto: str) -> str:
    try:
        return input(texto).strip().upper()
    except EOFError:
        salir("\nAprobación cancelada: no hay nadie escribiendo en esta terminal.")


def cmd_aprobar(_a):
    # Solo una persona delante del teclado puede aprobar: si no hay terminal de verdad, no se aprueba nada.
    if not es_terminal_real():
        salir("La aprobación solo se puede hacer a mano, en una terminal tuya (no desde una tarea automática).")
    pendientes = [(f, i) for f, i in leer_cola() if i.get("estado") == "pendiente"]
    if not pendientes:
        print("No hay nada pendiente de aprobar.")
        return
    for f, i in pendientes:
        print("\n" + "─" * 60)
        print(f"Id: {i['id']}   ·   sale el {i['publicar_a']}   ·   modo de prueba: {i['modo_prueba']}")
        print(f"Vídeo: {i.get('video') or i.get('video_url')}")
        if i.get("notas"):
            print(f"Notas: {i['notas']}")
        print("Descripción:\n" + (i["caption"] or "(vacía)"))
        if i.get("video") and (not Path(i["video"]).exists() or sha256(Path(i["video"])) != i.get("video_sha256")):
            print("OJO: el vídeo ha cambiado o ya no está desde que se preparó. Se rechaza; vuelve a prepararlo.")
            i["estado"] = "rechazada"
            guardar(f, i)
            continue
        r = preguntar("\n¿Lo apruebas? Escribe SI para aprobar, NO para rechazar o Enter para dejarlo para luego: ")
        if r == "SI":
            i["estado"] = "aprobada"
            i["aprobado"] = {"fecha": ahora().isoformat(timespec="seconds"), "huella": huella(i)}
            print("Aprobado. Se publicará a su hora (si el ordenador y Claude están encendidos).")
        elif r == "NO":
            i["estado"] = "rechazada"
            print("Rechazado. No se publicará.")
        else:
            print("Lo dejo pendiente.")
        guardar(f, i)


def cmd_publicar_pendientes(_a):
    cfg = cargar_config().get("reels_prueba", {})
    if not cfg.get("activado"):
        salir("Los reels de prueba están desactivados en config.json (reels_prueba.activado = false). No se publica nada.", 0)
    margen = dt.timedelta(minutes=int(cfg.get("margen_retraso_minutos", 120)))
    max_dia = int(cfg.get("max_por_dia", 3))
    cola = leer_cola()
    # Seguridad: si algo se quedó «publicando», no se reintenta nunca solo (podría salir dos veces).
    for f, i in cola:
        if i.get("estado") == "publicando":
            i["estado"] = "revisar"
            i["error"] = "Se cortó a mitad de publicar. Mira en Instagram si salió antes de volver a intentarlo."
            guardar(f, i)
            print(f"{i['id']}: se quedó a medias; marcado para que lo revises tú.")
    hoy = dt.date.today().isoformat()
    hechas_hoy = sum(1 for _, i in cola if i.get("estado") == "publicada" and str(i.get("publicada_el", "")).startswith(hoy))
    listas = [(f, i) for f, i in cola if i.get("estado") == "aprobada"]
    if not listas:
        print("Nada aprobado pendiente de publicar.")
        return
    token, cuenta, version = token_y_cuenta()
    for f, i in listas:
        hora = dt.datetime.fromisoformat(i["publicar_a"])
        if hora > ahora():
            print(f"{i['id']}: aprobado, sale el {i['publicar_a']}.")
            continue
        if ahora() - hora > margen:
            i["estado"] = "caducada"
            i["error"] = "Se pasó la hora (¿ordenador apagado?). Vuelve a prepararlo con otra hora."
            guardar(f, i)
            print(f"{i['id']}: caducado, no se publica.")
            continue
        if not i.get("aprobado") or i["aprobado"].get("huella") != huella(i):
            i["estado"] = "pendiente"
            i.pop("aprobado", None)
            guardar(f, i)
            print(f"{i['id']}: algo cambió después de aprobarlo; vuelve a estar pendiente de aprobación.")
            continue
        if i.get("video") and sha256(Path(i["video"])) != i.get("video_sha256"):
            i["estado"] = "rechazada"
            i["error"] = "El vídeo cambió después de aprobarlo."
            guardar(f, i)
            print(f"{i['id']}: el vídeo cambió después de aprobarlo; no se publica.")
            continue
        if hechas_hoy >= max_dia:
            print(f"{i['id']}: ya van {hechas_hoy} hoy (máximo {max_dia}); se queda para mañana.")
            continue
        i["estado"] = "publicando"
        guardar(f, i)
        try:
            enlace = publicar_reel(token, cuenta, version, i)
            i["estado"] = "publicada"
            i["publicada_el"] = ahora().isoformat(timespec="seconds")
            i["enlace"] = enlace
            hechas_hoy += 1
            print(f"{i['id']}: PUBLICADO → {enlace}")
        except ErrorMeta as e:
            i["estado"] = "fallida"
            i["error"] = str(e)
            print(f"{i['id']}: NO se publicó: {e}")
        guardar(f, i)


def publicar_reel(token: str, cuenta: str, version: str, i: dict) -> str:
    cuerpo = {"media_type": "REELS", "caption": i["caption"], "share_to_feed": True}
    if i.get("video_url"):
        cuerpo["video_url"] = i["video_url"]
    else:
        cuerpo["upload_type"] = "resumable"
    if i["modo_prueba"] in ("MANUAL", "SS_PERFORMANCE"):
        cuerpo["trial_params"] = {"graduation_strategy": i["modo_prueba"]}
    c = graph(token, version, "POST", f"{cuenta}/media", cuerpo=cuerpo)
    if not c.get("id"):
        raise ErrorMeta("Meta no devolvió el contenedor del reel.")
    if not i.get("video_url"):
        if not c.get("uri"):
            raise ErrorMeta("Meta no devolvió la dirección de subida del vídeo.")
        subir_archivo(c["uri"], token, Path(i["video"]))
    # Instagram procesa el vídeo antes de dejar publicarlo: se consulta cada 10 s, hasta 10 minutos.
    for _ in range(60):
        st = graph(token, version, "GET", c["id"], {"fields": "status_code,status"})
        if st.get("status_code") == "FINISHED":
            break
        if st.get("status_code") in ("ERROR", "EXPIRED"):
            raise ErrorMeta(f"Instagram no pudo procesar el vídeo: {str(st.get('status'))[:200]}")
        time.sleep(10)
    else:
        raise ErrorMeta("Instagram sigue procesando el vídeo tras 10 minutos; no se ha publicado.")
    pub = graph(token, version, "POST", f"{cuenta}/media_publish", cuerpo={"creation_id": c["id"]})
    if not pub.get("id"):
        raise ErrorMeta("Instagram no confirmó la publicación.")
    try:
        return graph(token, version, "GET", pub["id"], {"fields": "permalink"}).get("permalink") or f"id {pub['id']}"
    except ErrorMeta:
        return f"id {pub['id']}"


def cmd_estado(_a):
    cola = leer_cola()
    if not cola:
        print("La cola está vacía.")
        return
    cuenta = {}
    for _, i in cola:
        cuenta[i.get("estado", "?")] = cuenta.get(i.get("estado", "?"), 0) + 1
    print("Cola: " + ", ".join(f"{k}: {v}" for k, v in sorted(cuenta.items())))
    for _, i in cola:
        if i.get("estado") in ("pendiente", "aprobada", "fallida", "revisar", "caducada", "publicando"):
            extra = f" · {i['error']}" if i.get("error") else ""
            print(f"  {i['id']}: {i['estado']} · {i['publicar_a']}{extra}")


def main():
    p = argparse.ArgumentParser(description="API oficial de Instagram para la plantilla del creador.")
    sub = p.add_subparsers(dest="orden", required=True)
    sub.add_parser("comprobar").set_defaults(f=cmd_comprobar)
    sub.add_parser("cuentas").set_defaults(f=cmd_cuentas)
    sub.add_parser("vigia").set_defaults(f=cmd_vigia)
    sub.add_parser("metricas").set_defaults(f=cmd_metricas)
    pp = sub.add_parser("preparar")
    pp.add_argument("--id", required=True, help="nombre corto, por ejemplo 2026-12-01-gancho-a")
    pp.add_argument("--video", help="ruta del .mp4")
    pp.add_argument("--video-url", help="o una dirección https pública del vídeo")
    pp.add_argument("--texto", help="archivo .txt con la descripción")
    pp.add_argument("--hora", required=True, help="2026-12-01T14:00")
    pp.add_argument("--modo", help="MANUAL, SS_PERFORMANCE o NO")
    pp.add_argument("--notas", help="qué se prueba con este reel")
    pp.set_defaults(f=cmd_preparar)
    sub.add_parser("aprobar").set_defaults(f=cmd_aprobar)
    sub.add_parser("publicar-pendientes").set_defaults(f=cmd_publicar_pendientes)
    sub.add_parser("estado").set_defaults(f=cmd_estado)
    a = p.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    a.f(a)


if __name__ == "__main__":
    main()
