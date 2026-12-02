"""
Script de carga inicial para el sitio 'blogdev'.
Configura los metadatos del sitio, crea las categorías base y publica
las entradas iniciales a través de la API 1.

Uso:
  python scripts/seed_blog.py --api1-url http://localhost:8000
"""
import argparse
import sys
import httpx


CONFIG_BLOGDEV = {
    "autora": "Kamila Selvas",
    "rol": "Estudiante de Ingeniería en Tecnologías de la Información e Innovación Digital",
    "bio": "En este espacio comparto cosas que voy aprendiendo en mis clases. Espero disfrutes de mi contenido.",
    "avatar_url": "./avatar.jpg",
    "color_acento": "#6E5B92",
    "github": "https://github.com/kamila-selvas",
    "instagram": "https://www.instagram.com/skam.xy",
    "linkedin": "https://www.linkedin.com/in/kamila-selvas-0b08b9349/",
    "email": "kamilaselvas@gmail.com"
}

ARTICULOS_REALES = [
    {
        "categoria_nombre": "Android · Kotlin",
        "categoria_slug": "android-kotlin",
        "titulo": "Terminé mi primera ruta de Android Basics with Compose",
        "slug": "mi-primera-ruta-android-basics-compose",
        "imagen_url": "./thumb-android-compose.svg",
        "resumen": "Configurar Android Studio, aprender Kotlin y construir mi primera interfaz con Jetpack Compose.",
        "contenido": """
<p>Esta semana terminé mi primera ruta de aprendizaje en el Google Developer Program: <em>Android Basics with Compose</em>. La empecé un poco por curiosidad, después de que en clase tocamos por encima el tema de desarrollo móvil, y terminé enganchada más de lo que esperaba.</p>

<h2>Configurar el entorno, la parte menos glamurosa</h2>
<p>Lo primero fue instalar y configurar Android Studio. No es la parte más emocionante, pero es donde te das cuenta de que un IDE hecho específicamente para una plataforma se siente distinto a escribir código en un editor genérico: el emulador, el preview de las interfaces, el autocompletado pensado para Compose. Obtener la insignia de <strong>Configura Android Studio</strong> se sintió como el primer check real de "esto ya empezó en serio".</p>

<h2>Kotlin: menos ceremonia de la que esperaba</h2>
<p>Antes de tocar interfaces, la ruta pasa por los fundamentos de Kotlin. Venía con la idea de que un lenguaje "para Android" iba a ser verboso, y me sorprendió lo contrario: variables con <code>val</code> y <code>var</code>, inferencia de tipos, funciones como ciudadanos de primera clase. Terminé el cuestionario de <em>Introduction to programming in Kotlin</em> con 10 de 10, aunque no fue sin tropezar antes en null safety, que al principio se siente como una regla extra y termina siendo la razón por la que el compilador te salva de un error en tiempo de ejecución.</p>

<h2>Construyendo mi primera interfaz con Compose</h2>
<p>Esta fue la parte que más me gustó. Jetpack Compose es declarativo: en vez de ir mutando la pantalla paso a paso, describes cómo se ve la UI para un estado dado, y el framework se encarga de actualizar lo que cambió. Fui completando esto en orden: <em>Build a Basic Layout</em>, <em>Add a button to an app</em> e <em>Interacting with UI and state</em>, y en el último quedó más claro el concepto de estado como algo que "recuerdas" entre recomposiciones:</p>

<pre><code>@Composable
fun SaludoConContador() {
    var contador by remember { mutableStateOf(0) }

    Column {
        Text(text = "Clics: $contador")
        Button(onClick = { contador++ }) {
            Text("Presióname")
        }
    }
}</code></pre>

<p>Lo que antes me costaba entender en teoría —por qué la UI "sabe" que debe redibujarse— se volvió obvio al ver <code>remember</code> y <code>mutableStateOf</code> en acción: el composable simplemente se vuelve a ejecutar cuando el estado cambia.</p>

<h2>Lo que sigue</h2>
<p>Terminé la ruta con un 9 de 10 en el último cuestionario (todavía tengo que repasar cuándo Compose decide recomponer y cuándo no) y con seis insignias nuevas en el perfil. Lo que más me gustó no fue la teoría suelta, sino ir completando algo tangible: un botón que responde, un layout que se ve como esperaba. Ahora quiero seguir con listas, navegación entre pantallas y, en algún momento, intentar mi primer proyecto propio con Compose.</p>
""".strip()
    },
    {
        "categoria_nombre": "Estructura de Datos",
        "categoria_slug": "estructura-de-datos",
        "titulo": "Arreglos y recursividad: mis apuntes de Estructura de Datos",
        "slug": "arreglos-y-recursividad-estructura-de-datos",
        "imagen_url": "./thumb-estructura-datos.svg",
        "resumen": "Estructuras estáticas vs. dinámicas, arreglos de objetos en Java y por qué la recursividad no es un ciclo disfrazado.",
        "contenido": """
<p>Empezamos la Unidad 1 de Estructura de Datos y quiero dejar por escrito lo que se quedó de la primera semana, sobre todo porque hay dos ideas que sonaban obvias en la diapositiva y que solo terminé de entender al ver el código.</p>

<h2>Estructura de datos vs. tipo de dato abstracto</h2>
<p>La primera distinción que anoté: una <strong>estructura de datos</strong> es una colección de datos que se caracteriza por su organización y por las operaciones que se definen sobre ella. Un <strong>tipo de dato abstracto (TDA)</strong>, en cambio, es un tipo definido por quien programa, no por el lenguaje. En la práctica, cuando defines una clase <code>Alumno</code> con sus propios atributos y métodos, ya estás creando un TDA.</p>

<h2>Estáticas vs. dinámicas</h2>
<p>La clasificación que vimos depende de si la estructura puede crecer o no en memoria una vez que el programa ya está corriendo:</p>
<ul>
  <li><strong>Estáticas</strong>: almacenan una cantidad fija de datos, establecida antes de ejecutar el programa. Ejemplo clásico: los arreglos.</li>
  <li><strong>Dinámicas</strong>: su tamaño se puede incrementar o disminuir según se necesite. Aquí entran pilas, colas, listas y árboles.</li>
</ul>

<h2>Arreglos en Java: son objetos</h2>
<p>Algo que no tenía tan claro: en Java los arreglos son objetos, así que se crean con <code>new</code>. Se pueden declarar y crear en un solo paso o por separado:</p>
<pre><code>tipo_dato identificador[] = new tipo_elemento[tamaño];

// o en dos pasos:
tipo_dato identificador[];              // declara la variable arreglo
identificador = new tipo_elemento[tamaño]; // crea el arreglo</code></pre>
<p>Y un detalle que se me había pasado: al crear un arreglo, cada elemento recibe un valor predeterminado por el lenguaje (0 para <code>int</code>, <code>null</code> para <code>String</code>), no queda "vacío" de verdad.</p>

<h2>Arreglos de objetos en POO</h2>
<p>Donde de verdad conecté esto con lo que ya sabía de programación orientada a objetos fue con los arreglos de objetos: un arreglo puede guardar instancias completas de una clase, no solo tipos primitivos.</p>
<pre><code>// 1. Declarar el arreglo de la clase Alumno
Alumno[] lista = new Alumno[5];

// 2. Crear los objetos
Alumno alumno1 = new Alumno("Juan", 181234);
Alumno alumno2 = new Alumno("Ana", 193234);

// 3. Asignarlos al arreglo
lista[0] = alumno1;
lista[1] = alumno2;

// 4. Acceder a sus métodos
System.out.println(lista[0].getNombre() + " " + lista[0].getMatricula());</code></pre>

<h2>Recursividad: no es magia, es dividir el problema</h2>
<p>La segunda mitad de la unidad fue recursividad: una técnica en la que un método se llama a sí mismo para resolver un problema dividiéndolo en subproblemas más pequeños, hasta llegar a un <strong>caso base</strong> que detiene la recursión. El ejemplo de siempre, el factorial, es el que más me ayudó a visualizarlo:</p>
<pre><code>public static int factorial(int n) {
    if (n == 0)
        return 1;              // caso base
    else
        return n * factorial(n - 1);
}</code></pre>
<p>Lo que se ve raro al inicio es que la función "confía" en que la llamada siguiente le va a devolver el resultado correcto, y solo se preocupa por combinarlo con su propio paso. La búsqueda binaria en un arreglo ordenado sigue la misma lógica: en cada llamada se divide el conjunto de datos a la mitad, se compara el elemento central con lo que se busca y, según el resultado, se repite la búsqueda solo en la mitad izquierda o derecha, hasta encontrar el valor o quedarse sin rango donde buscar.</p>

<h2>El error que marcaron en clase: confundir recursividad con un ciclo</h2>
<p>Esta fue la parte que más se quedó grabada. Vimos un ejemplo de una función <code>verMenu()</code> que se llamaba a sí misma solo para repetir un menú cuando el usuario elegía una opción inválida. Se ve como recursividad porque la función se invoca a sí misma, pero no lo es: no hay un problema que se esté dividiendo en subproblemas más pequeños ni un caso base que reduzca algo. Es, literalmente, un ciclo disfrazado de recursividad, y con cada opción inválida se sigue apilando una llamada nueva sin necesidad.</p>

<p>Dejo aquí las tres aplicaciones típicas de la recursividad que anotamos, para no olvidarlas: búsqueda (búsqueda binaria), ordenamiento (QuickSort) y estructuras de datos (árboles binarios). Voy a ir completando esta serie conforme avancemos en el semestre.</p>
""".strip()
    }
]


def cargar_contenido(api1_url: str, email: str, password: str) -> None:
    base = api1_url.rstrip("/") + "/api/v1"
    with httpx.Client(timeout=15.0) as client:
        res_login = client.post(f"{base}/auth/login", json={"email": email, "password": password})
        res_login.raise_for_status()
        headers = {"Authorization": f"Bearer {res_login.json()['token_acceso']}"}

        sitios = client.get(f"{base}/sitios", headers=headers).json()
        blogdev = next((s for s in sitios if s["slug"] == "blogdev"), sitios[0])
        sitio_id = blogdev["sitio_id"]

        client.patch(
            f"{base}/sitios/{sitio_id}",
            headers=headers,
            json={
                "nombre": "BlogDev Personal — Kamila Selvas",
                "url_destino": "https://kamila-selvas.github.io",
                "configuracion": CONFIG_BLOGDEV
            }
        ).raise_for_status()
        print(f"[OK] Sitio #{sitio_id} ({blogdev['slug']}) actualizado.")

        cats_existentes = client.get(f"{base}/sitios/{sitio_id}/categorias", headers=headers).json()
        cat_por_slug = {c["slug"]: c["categoria_id"] for c in cats_existentes}

        pubs_existentes = client.get(f"{base}/publicaciones", params={"sitio_id": sitio_id}, headers=headers).json()
        pubs_por_slug = {p["slug"]: p for p in pubs_existentes}

        for art in ARTICULOS_REALES:
            cat_id = cat_por_slug.get(art["categoria_slug"])
            if not cat_id:
                r_cat = client.post(
                    f"{base}/sitios/{sitio_id}/categorias",
                    headers=headers,
                    json={"nombre": art["categoria_nombre"], "slug": art["categoria_slug"]}
                )
                r_cat.raise_for_status()
                cat_id = r_cat.json()["categoria_id"]
                cat_por_slug[art["categoria_slug"]] = cat_id
                print(f"[OK] Categoría creada: {art['categoria_nombre']} (#{cat_id})")

            existente = pubs_por_slug.get(art["slug"])
            if not existente:
                r_pub = client.post(
                    f"{base}/publicaciones",
                    headers=headers,
                    json={
                        "sitio_id": sitio_id,
                        "categoria_id": cat_id,
                        "titulo": art["titulo"],
                        "slug": art["slug"],
                        "resumen": art["resumen"],
                        "imagen_url": art.get("imagen_url"),
                        "contenido": art["contenido"]
                    }
                )
                r_pub.raise_for_status()
                pub_id = r_pub.json()["publicacion_id"]
                r_publicar = client.post(f"{base}/publicaciones/{pub_id}/publicar", headers=headers)
                r_publicar.raise_for_status()
                dep_id = r_publicar.json().get("despliegue_id")
                print(f"[OK] Publicación creada y publicada: '{art['titulo']}' (despliegue #{dep_id})")
            elif existente["estado"] == "BORRADOR":
                r_publicar = client.post(f"{base}/publicaciones/{existente['publicacion_id']}/publicar", headers=headers)
                r_publicar.raise_for_status()
                print(f"[OK] Borrador existente publicado: '{art['titulo']}'")
            else:
                print(f"[INFO] Ya existía publicada: '{art['titulo']}'")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Carga categorías y entradas iniciales del blog en la API 1.")
    parser.add_argument("--api1-url", default="http://localhost:8000")
    parser.add_argument("--email", default="admin@blogdev.com")
    parser.add_argument("--password", default="Admin123456!")
    args = parser.parse_args()
    try:
        cargar_contenido(args.api1_url, args.email, args.password)
    except Exception as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        sys.exit(1)
