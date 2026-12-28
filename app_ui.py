"""Panel de control en Streamlit para la API de tareas.

Esta interfaz no accede a la base de datos: actúa como cliente HTTP de la API
FastAPI definida en ``src/main.py`` y la consume con ``requests``.

Funcionalidad:
    * Crear tareas mediante un formulario (título y descripción opcional).
    * Ver contadores de tareas totales, pendientes y completadas.
    * Listar las tareas en una tabla, con botones para completarlas o eliminarlas.

Ejecución (con la API ya arrancada, por ejemplo con ``dev.ps1``)::

    streamlit run app_ui.py

Configuración:
    TODOS_API_URL: URL base de la API (por defecto ``http://127.0.0.1:8000``).

Funcionamiento de Streamlit: el script entero se vuelve a ejecutar tras cada
interacción del usuario. Los callbacks (``on_click``) se ejecutan *antes* de
ese redibujado, por lo que los resultados de las acciones se pasan a la
siguiente ejecución mediante ``st.session_state`` (ver ``flash``).
"""

import os

import requests
import streamlit as st

# URL base de la API; se quita la barra final para poder concatenar rutas sin duplicarla.
API_URL = os.getenv("TODOS_API_URL", "http://127.0.0.1:8000").rstrip("/")
# Endpoint de la colección de tareas.
TODOS_URL = f"{API_URL}/api/todos"
# Segundos máximos de espera por petición, para que la interfaz no se quede colgada.
TIMEOUT = 5
# Color del badge de estado según el valor de ``status`` devuelto por la API.
STATUS_COLORS = {"done": "green", "pending": "orange"}
# Anchos relativos de las columnas de la tabla: ID, título, descripción, estado,
# completar y eliminar. Cabecera y filas comparten anchos para quedar alineadas.
COLUMN_WIDTHS = [1, 3, 4, 2, 2, 2]


def call_api(method: str, url: str, **kwargs) -> requests.Response:
    """Hace una petición HTTP a la API y devuelve la respuesta.

    Args:
        method: Verbo HTTP (``"GET"``, ``"POST"``, ``"PATCH"``, ``"DELETE"``).
        url: URL completa del endpoint.
        **kwargs: Argumentos adicionales para ``requests.request`` (p. ej. ``json``).

    Returns:
        La respuesta, solo si el código de estado es correcto (2xx).

    Raises:
        requests.RequestException: Si hay un fallo de red, se agota el tiempo de
            espera (``TIMEOUT``) o la API responde con un error 4xx/5xx
            (``requests.HTTPError``).
    """
    response = requests.request(method, url, timeout=TIMEOUT, **kwargs)
    response.raise_for_status()
    return response


def run_action(method: str, url: str, success: str, **kwargs) -> bool:
    """Ejecuta una acción que modifica datos y guarda el resultado para mostrarlo.

    No muestra el mensaje directamente: lo guarda en ``st.session_state.flash``
    como una tupla ``(tipo, texto)``, y ``main`` lo pinta en el siguiente
    redibujado y lo elimina.

    Args:
        method: Verbo HTTP de la acción.
        url: URL completa del endpoint.
        success: Mensaje que se mostrará si la acción termina bien.
        **kwargs: Argumentos adicionales para ``call_api`` (p. ej. ``json``).

    Returns:
        ``True`` si la API aceptó la petición, ``False`` si hubo algún error.
    """
    try:
        call_api(method, url, **kwargs)
    except requests.RequestException as error:
        st.session_state.flash = ("error", f"No se pudo completar la acción: {error}")
        return False
    st.session_state.flash = ("success", success)
    return True


def create_todo() -> None:
    """Callback del formulario: crea una tarea con los valores de los campos.

    Lee ``title`` y ``description`` de ``st.session_state`` (son las ``key`` de
    los widgets del formulario). El título es obligatorio y la descripción vacía
    se envía como ``None``.
    """
    title = st.session_state.title.strip()
    if not title:
        st.session_state.flash = ("error", "El título es obligatorio.")
        return
    payload = {"title": title, "description": st.session_state.description.strip() or None}
    # Los campos solo se vacían si la tarea se creó, para no perder lo escrito.
    if run_action("POST", TODOS_URL, "Tarea creada.", json=payload):
        st.session_state.title = ""
        st.session_state.description = ""


def complete_todo(todo_id: int) -> None:
    """Callback del botón «Completar»: marca la tarea como ``done`` (PATCH parcial)."""
    run_action("PATCH", f"{TODOS_URL}/{todo_id}", "Tarea completada.", json={"status": "done"})


def delete_todo(todo_id: int) -> None:
    """Callback del botón «Eliminar»: borra la tarea indicada (DELETE)."""
    run_action("DELETE", f"{TODOS_URL}/{todo_id}", "Tarea eliminada.")


def show_counters(todos: list[dict]) -> None:
    """Muestra tres métricas: total, pendientes y completadas.

    Args:
        todos: Lista de tareas tal y como las devuelve la API (diccionarios con
            al menos la clave ``status``).
    """
    done = sum(todo["status"] == "done" for todo in todos)
    total_col, pending_col, done_col = st.columns(3)
    total_col.metric("Total", len(todos))
    pending_col.metric("Pendientes", len(todos) - done)
    done_col.metric("Completadas", done)


def show_table(todos: list[dict]) -> None:
    """Dibuja la tabla de tareas con sus botones de acción.

    Streamlit no tiene una tabla con botones por fila, así que se construye con
    ``st.columns``: una fila de cabecera y una fila por tarea. Cada botón usa una
    ``key`` única por id de tarea y recibe ese id mediante ``args``.

    Args:
        todos: Lista de tareas devuelta por la API. Si está vacía, se muestra un
            aviso en lugar de la tabla.
    """
    if not todos:
        st.info("Todavía no hay tareas.")
        return

    headers = ["ID", "Título", "Descripción", "Estado", "Completar", "Eliminar"]
    for column, header in zip(st.columns(COLUMN_WIDTHS), headers):
        column.markdown(f"**{header}**")

    for todo in todos:
        st.divider()
        id_col, title_col, desc_col, status_col, done_col, delete_col = st.columns(
            COLUMN_WIDTHS, vertical_alignment="center"
        )
        id_col.text(todo["id"])
        # st.text muestra el contenido tal cual, sin interpretar Markdown.
        title_col.text(todo["title"])
        desc_col.text(todo["description"] or "—")
        status_col.badge(todo["status"], color=STATUS_COLORS[todo["status"]])
        # Una tarea ya completada no se puede volver a completar.
        done_col.button(
            "✅ Completar",
            key=f"done_{todo['id']}",
            on_click=complete_todo,
            args=(todo["id"],),
            disabled=todo["status"] == "done",
        )
        delete_col.button(
            "🗑️ Eliminar",
            key=f"delete_{todo['id']}",
            on_click=delete_todo,
            args=(todo["id"],),
        )


def main() -> None:
    """Construye la página completa; se ejecuta en cada redibujado.

    Orden de la página:
        1. Mensaje de la última acción (si lo hay).
        2. Formulario de nueva tarea.
        3. Carga de tareas desde la API (si falla, se avisa y se detiene la página).
        4. Contadores y tabla de tareas.
    """
    st.set_page_config(page_title="Panel de tareas", page_icon="📋", layout="wide")
    st.title("📋 Panel de tareas")

    # ``pop`` consume el mensaje para que se muestre una sola vez.
    if "flash" in st.session_state:
        kind, message = st.session_state.pop("flash")
        (st.success if kind == "success" else st.error)(message)

    # Dentro de un formulario, los widgets no provocan redibujado hasta pulsar el botón.
    with st.form("new_todo"):
        st.subheader("Nueva tarea")
        # Los límites de caracteres coinciden con los de los modelos de la API.
        st.text_input("Título", key="title", max_chars=200)
        st.text_area("Descripción", key="description", max_chars=2000)
        st.form_submit_button("Crear tarea", on_click=create_todo)

    try:
        todos = call_api("GET", TODOS_URL).json()
    except requests.RequestException as error:
        st.error(f"No se pudo conectar con la API en {API_URL}. ¿Está arrancada?\n\n{error}")
        return

    show_counters(todos)
    st.subheader("Tareas")
    show_table(todos)


main()
