"""Actividad de consultas a PokeAPI mediante requests."""
import hashlib
import json
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path
from threading import Lock

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

BASE_URL = "https://pokeapi.co/api/v2/"
CACHE = Path(__file__).resolve().parent / ".cache_pokeapi"
ERRORES = set()
AVISOS = Counter()
BLOQUEO = Lock()


def aviso(mensaje):
    with BLOQUEO:
        AVISOS[mensaje] += 1


@lru_cache(maxsize=None)
def consultar(ruta):
    """Consulta HTTP con tiempo límite, reintentos y caché local."""
    url = ruta if ruta.startswith("https://") else BASE_URL + ruta.lstrip("/")
    archivo = CACHE / (hashlib.sha256(url.encode()).hexdigest() + ".json")
    try:
        datos = json.loads(archivo.read_text(encoding="utf-8"))
        if isinstance(datos, dict):
            return datos
    except (OSError, ValueError):
        pass

    try:
        with requests.Session() as sesion:
            reintentos = Retry(total=2, backoff_factor=0.5,
                               status_forcelist=[429, 500, 502, 503, 504],
                               allowed_methods=["GET"])
            sesion.mount("https://", HTTPAdapter(max_retries=reintentos))
            respuesta = sesion.get(url, timeout=(5, 20))
            respuesta.raise_for_status()
            datos = respuesta.json()
            if not isinstance(datos, dict):
                raise ValueError("La respuesta no es un objeto JSON")
    except (requests.RequestException, ValueError) as error:
        with BLOQUEO:
            ERRORES.add(url)
            print(f"Error consultando {url}: {error}")
        return None

    try:
        CACHE.mkdir(exist_ok=True)
        archivo.write_text(json.dumps(datos, ensure_ascii=False), encoding="utf-8")
    except OSError:
        aviso("No se pudo guardar la caché local")
    return datos


def listar_pokemon():
    """Recorre las páginas hasta que la API indica que no hay más."""
    ruta = "pokemon/?limit=200"
    resultados = []
    while ruta:
        datos = consultar(ruta)
        if datos is None:
            break
        if not isinstance(datos.get("results"), list):
            aviso("Página sin lista de resultados")
            break
        resultados.extend(datos["results"])
        ruta = datos.get("next")
    return resultados


def descargar(referencias, etiqueta):
    """Descarga varios recursos con un máximo de cinco consultas simultáneas."""
    urls = list(dict.fromkeys(r["url"] for r in referencias if r and r.get("url")))
    resultados = []
    with ThreadPoolExecutor(max_workers=5) as executor:
        for i, datos in enumerate(executor.map(consultar, urls), 1):
            if datos is not None:
                resultados.append(datos)
            if i % 100 == 0 or i == len(urls):
                print(f"  {etiqueta}: {i}/{len(urls)} procesados")
    return resultados


def nombre(pokemon):
    return pokemon.get("name", "desconocido")


def es_tipo(pokemon, tipo):
    return any((item.get("type") or {}).get("name") == tipo
               for item in pokemon.get("types") or [])


def estadistica(pokemon, clave):
    for item in pokemon.get("stats") or []:
        if (item.get("stat") or {}).get("name") == clave:
            return item.get("base_stat")
    return None


def especie(pokemon):
    ref = pokemon.get("species") or {}
    if not ref.get("url"):
        aviso("Pokémon sin referencia de especie")
        return None
    return consultar(ref["url"])


def regional(pokemones, pokedex):
    datos = consultar(f"pokedex/{pokedex}/")
    if datos is None:
        return []
    entradas = datos.get("pokemon_entries")
    if not isinstance(entradas, list):
        aviso(f"Pokédex {pokedex} sin entradas")
        return []
    especies = {e["pokemon_species"]["name"] for e in entradas}
    seleccion = [p for p in pokemones
                 if (p.get("species") or {}).get("name") in especies]
    if len(seleccion) != len(especies):
        aviso(f"Pokédex {pokedex} con especies sin datos descargados")
    return seleccion


def a1_fuego_kanto(pokemones):
    fuego = sorted(nombre(p) for p in regional(pokemones, "kanto") if es_tipo(p, "fire"))
    print(f"\n1a. Pokémon de fuego de Kanto: {len(fuego)}")
    print(", ".join(fuego) or "Sin datos")


def a2_agua_altura(pokemones):
    agua = [p for p in pokemones if es_tipo(p, "water")]
    altos = []
    for p in agua:
        altura = p.get("height")
        if isinstance(altura, (int, float)):
            if altura > 10:
                altos.append(p)
        else:
            aviso("Pokémon de agua sin altura")
    print(f"\n1b. Pokémon de agua con altura > 10 dm (1 m): {len(altos)}")
    for p in sorted(altos, key=nombre):
        print(f"  {nombre(p)}: {p['height']} dm ({p['height']/10:g} m)")


def cadena_evolutiva(datos_especie):
    ref = (datos_especie or {}).get("evolution_chain") or {}
    if not ref.get("url"):
        aviso("Especie sin referencia de cadena evolutiva")
        return None
    datos = consultar(ref["url"])
    raiz = (datos or {}).get("chain")
    if not raiz:
        aviso("Cadena evolutiva no disponible")
    return raiz


def mostrar_cadena(nodo, camino=None):
    """Recursividad: muestra todos los caminos, incluso si hay ramas."""
    camino = (camino or []) + [(nodo.get("species") or {}).get("name", "?")]
    siguientes = nodo.get("evolves_to") or []
    if not siguientes:
        print("  " + " -> ".join(camino))
    for siguiente in siguientes:
        mostrar_cadena(siguiente, camino)


def b1_evolucion_inicial():
    print("\n2a. Cadena evolutiva de Charmander")
    datos = consultar("pokemon-species/charmander/")
    raiz = cadena_evolutiva(datos)
    if raiz:
        mostrar_cadena(raiz)
        # Los niveles se leen de la API, no se escriben manualmente.
        def niveles(nodo):
            for siguiente in nodo.get("evolves_to") or []:
                for detalle in siguiente.get("evolution_details") or []:
                    nivel = detalle.get("min_level")
                    if nivel is not None:
                        print(f"  {nombre(siguiente.get('species') or {})}: nivel {nivel}")
                niveles(siguiente)
        niveles(raiz)
    else:
        print("  No se pudo obtener la cadena")


def b2_electricos_sin_evolucion(pokemones):
    print("\n2b. Pokémon eléctricos sin evolución ni preevolución")
    electricos = [p for p in pokemones if es_tipo(p, "electric")]
    datos = descargar([p.get("species") for p in electricos], "Especies eléctricas")
    cadenas = descargar([s.get("evolution_chain") for s in datos], "Cadenas eléctricas")
    por_raiz = {(c.get("chain") or {}).get("species", {}).get("name"): c["chain"]
                for c in cadenas if c.get("chain")}
    sin_evolucion = []
    for s in datos:
        raiz = por_raiz.get(nombre(s))
        if raiz and not raiz.get("evolves_to") and s.get("evolves_from_species") is None:
            sin_evolucion.append(nombre(s))
    print(f"  Total: {len(sin_evolucion)}")
    print("  " + (", ".join(sorted(sin_evolucion)) or "Sin datos"))


def mostrar_maximo(pokemones, clave):
    valores = []
    for p in pokemones:
        valor = estadistica(p, clave)
        if isinstance(valor, (int, float)):
            valores.append((valor, nombre(p)))
        else:
            aviso(f"Pokémon sin estadística {clave}")
    if not valores:
        print("  Sin datos suficientes")
        return
    maximo = max(v for v, _ in valores)
    print(f"  {', '.join(sorted(n for v, n in valores if v == maximo))}: {maximo}")


def c1_ataque_johto(pokemones):
    print("\n3a. Mayor ataque base de la Pokédex original de Johto")
    mostrar_maximo(regional(pokemones, "original-johto"), "attack")


def c2_velocidad(pokemones):
    print("\n3b. Mayor velocidad base sin ser legendario (incluye formas)")
    candidatos = []
    for p in pokemones:
        velocidad = estadistica(p, "speed")
        if isinstance(velocidad, (int, float)):
            candidatos.append((velocidad, p))
        else:
            aviso("Pokémon sin velocidad")
    candidatos.sort(key=lambda item: item[0], reverse=True)
    # Se revisan primero los más rápidos; se conservan todos los empates.
    for excluir_miticos in (False, True):
        mejores = []
        maximo = None
        for velocidad, p in candidatos:
            if maximo is not None and velocidad < maximo:
                break
            s = especie(p)
            if s is None or not isinstance(s.get("is_legendary"), bool):
                aviso("No se pudo comprobar si un Pokémon es legendario")
                continue
            if s["is_legendary"]:
                continue
            if excluir_miticos:
                if not isinstance(s.get("is_mythical"), bool):
                    aviso("No se pudo comprobar si un Pokémon es mítico")
                    continue
                if s["is_mythical"]:
                    continue
            maximo = velocidad
            mejores.append(nombre(p))
        etiqueta = "Sin legendarios ni míticos" if excluir_miticos else "Sin legendarios (literal)"
        resultado = f"{', '.join(sorted(mejores))}: {maximo}" if mejores else "Sin datos suficientes"
        print(f"  {etiqueta}: {resultado}")


def d1_habitat_planta(pokemones):
    print("\n4a. Hábitat más común entre Pokémon de planta")
    plantas = [p for p in pokemones if es_tipo(p, "grass")]
    datos = descargar([p.get("species") for p in plantas], "Especies de planta")
    habitats = Counter()
    sin_habitat = 0
    for s in datos:
        habitat = (s.get("habitat") or {}).get("name")
        if habitat:
            habitats[habitat] += 1
        else:
            sin_habitat += 1
    print(f"  Con hábitat: {sum(habitats.values())}; sin hábitat: {sin_habitat}; sin respuesta de especie: {len(plantas)-len(datos)}")
    if habitats:
        maximo = max(habitats.values())
        print(f"  Más común: {', '.join(sorted(h for h, n in habitats.items() if n == maximo))} ({maximo})")
        print(f"  Distribución: {dict(habitats.most_common())}")
    else:
        print("  No hay hábitats registrados en los datos consultados")


def d2_menor_peso(pokemones):
    print("\n4b. Menor peso registrado en toda la API (incluye formas)")
    pesos = []
    for p in pokemones:
        peso = p.get("weight")
        if isinstance(peso, (int, float)) and peso >= 0:
            pesos.append((peso, nombre(p)))
        else:
            aviso("Pokémon sin peso válido")
    for etiqueta, valores in (("Mínimo registrado (incluye ceros)", pesos),
                              ("Mínimo positivo", [(v, n) for v, n in pesos if v > 0])):
        if valores:
            minimo = min(v for v, _ in valores)
            print(f"  {etiqueta}: {minimo} hg ({minimo/10:g} kg)")
            print("  " + ", ".join(sorted(n for v, n in valores if v == minimo)))
        else:
            print(f"  {etiqueta}: sin datos")


def main():
    print("=== INVESTIGACIÓN POKÉMON CON POKEAPI ===")
    print("Primera ejecución: se descargan los datos; luego se reutiliza la caché.")
    referencias = listar_pokemon()
    if not referencias:
        print("No se pudo obtener el listado. Comprueba tu conexión y vuelve a ejecutar.")
        return
    todos = descargar(referencias, "Pokémon")
    if not todos:
        print("No se pudieron descargar los datos de Pokémon.")
        return
    normales = [p for p in todos if p.get("is_default") is True]
    print(f"\nRecursos descargados: {len(todos)}; formas predeterminadas: {len(normales)}")
    for p in todos:
        if not isinstance(p.get("is_default"), bool):
            aviso("Pokémon sin indicador de forma predeterminada")
        if not p.get("types"):
            aviso("Pokémon sin tipos registrados")
    a1_fuego_kanto(normales)
    a2_agua_altura(normales)
    b1_evolucion_inicial()
    b2_electricos_sin_evolucion(normales)
    c1_ataque_johto(normales)
    c2_velocidad(todos)
    d1_habitat_planta(normales)
    d2_menor_peso(todos)
    print("\n=== FIN DE LA INVESTIGACIÓN ===")
    if ERRORES or AVISOS:
        print(f"ATENCIÓN: resultados posiblemente parciales. URLs con errores: {len(ERRORES)}")
        for mensaje, cantidad in AVISOS.items():
            print(f"  {mensaje}: {cantidad}")
        print("Vuelve a ejecutar para intentar recuperar las consultas fallidas.")


if __name__ == "__main__":
    main()
