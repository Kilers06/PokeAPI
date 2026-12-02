# Investigación Pokémon con PokeAPI

Programa de consola en Python que consulta la API pública de Pokémon mediante `requests` y responde ocho preguntas sobre tipos, evoluciones, estadísticas y datos curiosos.

## Requisitos y ejecución

- Python 3.9 o superior.
- Conexión a Internet (no requiere token ni cuenta).

Desde la terminal de VS Code, dentro de la carpeta del proyecto:

```bash
python -m pip install -r requirements.txt
python main.py
```

En la primera ejecución se descargan numerosos recursos. El progreso aparece en consola. Las respuestas exitosas se guardan en `.cache_pokeapi/`, que se crea automáticamente; las siguientes ejecuciones usan esa caché. Elimina esa carpeta cuando quieras actualizar los datos. No la subas al repositorio.

## Preguntas

1. Tipos: Pokémon de fuego de Kanto y Pokémon de agua con altura superior a 10.
2. Evoluciones: cadena de Charmander y Pokémon eléctricos sin cadena de más de una especie.
3. Estadísticas: ataque máximo en la Pokédex original de Johto y velocidad máxima de Pokémon no legendarios.
4. Extras: hábitat más frecuente de planta y mínimo peso de toda la API.

## Criterios utilizados

- Kanto y Johto se determinan por las Pokédex `kanto` y `original-johto`. Johto incluye especies de Kanto presentes en su Pokédex regional, no solamente las introducidas en la segunda generación.
- Tipos, hábitat y estadísticas regionales se calculan sobre las formas predeterminadas de cada especie, para evitar duplicados. Se incluyen los Pokémon de tipo doble.
- La API almacena altura en decímetros (10 dm = 1 m) y peso en hectogramos (1 hg = 0.1 kg).
- Sin evoluciones significa sin evolución ni preevolución; las especies en una cadena evolutiva de varias etapas se excluyen.
- Velocidad y peso globales incluyen todas las variantes devueltas por `/pokemon/`. Se muestran los empates.
- Para velocidad, se muestran tanto el filtro literal `is_legendary=false` como el que excluye también `is_mythical=true`.
- Los hábitats nulos no entran en el conteo; se informa cuántos no están registrados.
- El peso mínimo incluye ceros si existen en la API, y también se muestra el mínimo positivo; un cero puede no representar una medición física.

## Aspectos técnicos

El programa realiza solicitudes GET, comprueba los códigos HTTP, usa tiempo límite y reintentos, procesa JSON, sigue la paginación mediante `next`, limita la concurrencia a cinco hilos, reutiliza una caché y avisa si hay errores o datos incompletos. Usa bucles, condiciones, listas, diccionarios, conjuntos, ordenamiento, conteos y recursividad para la cadena evolutiva.

Documentación: https://pokeapi.co/v2
