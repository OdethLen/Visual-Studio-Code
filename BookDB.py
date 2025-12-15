import tkinter as tk
from tkinter import messagebox
from tkinter import ttk 
import psycopg2
from psycopg2 import OperationalError
import hashlib
import sys
import os 
from datetime import datetime

from tkinter import filedialog

import csv
import json
from xml.etree.ElementTree import Element, SubElement, ElementTree

# --- 1. CONFIGURACIÓN DE LA CONEXIÓN A POSTGRESQL (¡AJUSTA ESTOS VALORES!) ---
DB_NAME = "BookDB"
DB_USER = "postgres"
DB_PASS = "elike63194" 
DB_HOST = "localhost"
DB_PORT = "5432"

# ID del usuario loggeado para auditoría (simulado)
CURRENT_USER_ID = 1 
# ----------------------------------------------------------------------------

# --- 2. FUNCIONES AUXILIARES ---

def create_db_connection():
    """Intenta establecer y devolver una conexión a la BD, o None si falla."""
    conn = None
    try:
        conn = psycopg2.connect(
            database=DB_NAME,
            user=DB_USER, 
            password=DB_PASS, 
            host=DB_HOST,
            port=DB_PORT,
            client_encoding='utf8'
        )
        return conn
    except OperationalError as e:
        raise e 
    except Exception as e:
        raise e

def hash_password(password: str) -> str:
    """Genera el hash SHA-256 de una contraseña en mayúsculas."""
    password_bytes = password.encode('utf-8')
    hashed_hex = hashlib.sha256(password_bytes).hexdigest()
    return hashed_hex.upper()

def load_simple_data(table_name, display_column, id_column='id', status_filter=True):
    """Carga datos simples (id, name) de una tabla para un ComboBox."""
    data_dict = {}
    display_list = []
    conn = None
    try:
        conn = create_db_connection()
        cursor = conn.cursor()
        
        status_clause = "WHERE status = TRUE" if status_filter else ""
        query = f'SELECT "{id_column}", "{display_column}" FROM "{table_name}" {status_clause} ORDER BY "{display_column}";'
        
        cursor.execute(query)
        
        for id_val, display_val in cursor.fetchall():
            display_list.append(str(display_val))
            data_dict[str(display_val)] = id_val
            
    except Exception as e:
        messagebox.showerror("Error de Carga", f"Error al cargar {table_name}: {e}")
    finally:
        if conn:
            conn.close()
    return data_dict, display_list

def load_person_data(table_name):
    """Carga datos de personas (id, name, lastname) y une nombre completo."""
    data_dict = {}
    full_names = []
    conn = None
    try:
        conn = create_db_connection()
        cursor = conn.cursor()
        
        query = f'SELECT id, name, lastname FROM "{table_name}" WHERE status = TRUE ORDER BY name;'
        
        cursor.execute(query)
        
        for id_person, name, lastname in cursor.fetchall():
            full_name = f"{name} {lastname}"
            full_names.append(full_name)
            data_dict[full_name] = id_person
            
    except Exception as e:
        messagebox.showerror("Error de Carga", f"Error al cargar {table_name}: {e}")
    finally:
        if conn:
            conn.close()
    return data_dict, full_names


# --- 3. CLASE DEL FORMULARIO DE EDICIÓN/INSERCIÓN DE LIBROS (MEJORA ESTÉTICA FINAL) ---

class BookEditForm(tk.Toplevel):
    """Formulario para agregar o editar detalles de un Libro."""
    
    # Parámetros de Estilo
    FIELD_WIDTH = 40  # Ancho uniforme para todas las entradas y comboboxes
    PAD_Y = 10 
    PAD_X = 10
    BG_COLOR = "#F7F7F7" # Color de fondo claro y neutro
    LABEL_FONT = ('Helvetica', 10, 'bold')
    
    # Color de fondo de las entradas (similar a ttk Combobox, o un gris suave)
    ENTRY_BG_COLOR = "#EBEBEB" 
    
    def __init__(self, master=None, book_id=None):
        super().__init__(master, bg=self.BG_COLOR)
        self.book_id = book_id
        
        if self.book_id is None:
            self.title("Agregar Nuevo Libro")
        else:
            self.title(f"Editar Libro (ID: {self.book_id})")

        self.geometry("1000x650") 
        self.resizable(True, True) 
        
        self.data_maps = {} 
        
        self.apply_styles()
        self.create_widgets()
        self.load_all_comboboxes()
        
        if self.book_id is not None:
            self.load_book_data_for_edit()
            
    def apply_styles(self):
        """Configura los estilos de TTK para uniformidad."""
        style = ttk.Style()
        # Usamos el tema 'clam' o 'alt' que permite más personalización de colores
        style.theme_use('clam') 
        
        # Estilo para Entradas y Comboboxes
        style.configure("TCombobox", padding=5, font=('Helvetica', 10))
        # No necesitamos TEntry ya que usaremos tk.Entry para más control del color de fondo
        
        # Estilo de Botones para un look más plano
        style.configure('Green.TButton', background='#36B34A', foreground='white', font=('Helvetica', 10, 'bold'), borderwidth=1)
        style.map('Green.TButton', background=[('active', '#3C8C4E')])
        
        style.configure('Red.TButton', background='#B33636', foreground='white', font=('Helvetica', 10, 'bold'), borderwidth=1)
        style.map('Red.TButton', background=[('active', '#8C3C3C')])

        # Estilo para el Frame interno del canvas
        style.configure("TFrame", background=self.BG_COLOR)


    def create_widgets(self):
        # Frame principal para contener Canvas y Scrollbars
        main_frame = tk.Frame(self, bg=self.BG_COLOR)
        main_frame.pack(fill="both", expand=True, padx=self.PAD_X, pady=self.PAD_Y)

        # 1. Canvas para el contenido desplazable
        canvas = tk.Canvas(main_frame, bg=self.BG_COLOR)
        
        # 2. Scrollbar Vertical
        scrollbar_y = ttk.Scrollbar(main_frame, orient="vertical", command=canvas.yview)
        scrollbar_y.pack(side="right", fill="y")
        
        # 3. Scrollbar Horizontal
        scrollbar_x = ttk.Scrollbar(main_frame, orient="horizontal", command=canvas.xview)
        scrollbar_x.pack(side="bottom", fill="x")
        
        # 4. Configurar Canvas
        canvas.configure(yscrollcommand=scrollbar_y.set, xscrollcommand=scrollbar_x.set)
        canvas.pack(side="left", fill="both", expand=True)

        # 5. Frame interno donde va el Grid (el contenido real)
        scrollable_frame = ttk.Frame(canvas, padding="20 10", style="TFrame")
        
        # 6. Bind para que el canvas sepa el tamaño del frame interno
        scrollable_frame.bind(
            "<Configure>",
            lambda e: canvas.configure(
                scrollregion=canvas.bbox("all")
            )
        )
        
        # 7. Crear la ventana dentro del Canvas
        canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
        
        # Frame de Entradas (lado izquierdo y derecho)
        # Hemos eliminado el padding extra para que el fondo gris del scrollable_frame sea visible alrededor
        left_frame = tk.Frame(scrollable_frame, padx=20, bg=self.BG_COLOR) 
        left_frame.grid(row=0, column=0, sticky="n")
        
        right_frame = tk.Frame(scrollable_frame, padx=20, bg=self.BG_COLOR)
        right_frame.grid(row=0, column=1, sticky="n")
        
        # --- Listado de campos de entrada (Lado Izquierdo) ---
        fields = [
            ("Título del Libro:", "title_entry", left_frame, tk.Entry),
            ("Año de Publicación:", "year_entry", left_frame, tk.Entry),
            ("ISBN:", "isbn_entry", left_frame, tk.Entry),
            # Etiqueta limpia
            ("Autor:", "author_combobox", left_frame, ttk.Combobox),
            ("Categoría:", "category_combobox", left_frame, ttk.Combobox),
            ("Género:", "genre_combobox", left_frame, ttk.Combobox),
            # Etiqueta limpia
            ("Editorial:", "publisher_combobox", left_frame, ttk.Combobox),
            ("Serie:", "series_combobox", left_frame, ttk.Combobox),
        ]

        # --- Listado de campos de entrada (Lado Derecho) ---
        fields_right = [
            ("Idioma:", "language_combobox", right_frame, ttk.Combobox),
            ("Traductor:", "translator_combobox", right_frame, ttk.Combobox),
            ("Ilustrador:", "illustrator_combobox", right_frame, ttk.Combobox),
            # Etiqueta limpia
            ("Editor:", "editor_combobox", right_frame, ttk.Combobox),
            ("Premio:", "award_combobox", right_frame, ttk.Combobox),
            # Etiqueta limpia
            ("Tema:", "subject_combobox", right_frame, ttk.Combobox),
        ]
        
        # Función auxiliar para crear campos con estilo uniforme
        def create_field(parent, label_text, attr_name, widget_type, row):
            # Etiqueta
            tk.Label(parent, text=label_text, font=self.LABEL_FONT, bg=self.BG_COLOR).grid(
                row=row, column=0, sticky="w", pady=self.PAD_Y, padx=self.PAD_X
            ) 
            
            # Widget
            if widget_type == ttk.Combobox:
                 widget = widget_type(parent, width=self.FIELD_WIDTH, state="readonly")
            elif widget_type == tk.Entry:
                 # ⭐ AJUSTE DE ESTILO: Color de fondo gris claro para Entry ⭐
                 widget = widget_type(
                     parent, 
                     width=self.FIELD_WIDTH + 2, 
                     relief='flat', 
                     bd=2, 
                     font=('Helvetica', 10),
                     bg=self.ENTRY_BG_COLOR # Nuevo color
                 )
            else:
                 widget = widget_type(parent, width=self.FIELD_WIDTH + 2)

            widget.grid(row=row, column=1, padx=self.PAD_X, pady=self.PAD_Y) 
            setattr(self, attr_name, widget)

        # Crear campos en el lado izquierdo
        for i, (label_text, attr_name, parent, widget_type) in enumerate(fields):
            create_field(parent, label_text, attr_name, widget_type, i)

        # Crear campos en el lado derecho
        for i, (label_text, attr_name, parent, widget_type) in enumerate(fields_right):
            create_field(parent, label_text, attr_name, widget_type, i)
            
        # --- Descripción (Área de Texto - Lado Derecho Inferior) ---
        desc_row = len(fields_right) 
        tk.Label(right_frame, text="Descripción:", font=self.LABEL_FONT, bg=self.BG_COLOR).grid(
            row=desc_row, column=0, sticky="nw", pady=self.PAD_Y, padx=self.PAD_X
        ) 
        self.description_text = tk.Text(
            right_frame, 
            width=self.FIELD_WIDTH + 2,
            height=8, 
            relief='flat', 
            bd=2, 
            font=('Helvetica', 10),
            padx=5, 
            pady=5,
            bg=self.ENTRY_BG_COLOR
        ) 
        self.description_text.grid(row=desc_row, column=1, padx=self.PAD_X, pady=self.PAD_Y)


        # --- Botones de Acción ---
        button_frame = tk.Frame(scrollable_frame, bg=self.BG_COLOR)
        # Se coloca debajo de la columna izquierda, pero abarcando ambas columnas
        button_frame.grid(row=1, column=0, columnspan=2, pady=30) 
        
        ttk.Button(button_frame, text="Guardar Libro", command=self.save_book, 
                   width=18, style='Green.TButton').pack(side=tk.LEFT, padx=15)
        
        ttk.Button(button_frame, text="Cancelar", command=self.destroy, 
                   width=18, style='Red.TButton').pack(side=tk.LEFT, padx=15)
        
        
        scrollable_frame.grid_columnconfigure(0, weight=1)
        scrollable_frame.grid_columnconfigure(1, weight=1)
        
        # El problema del cuadro gris desequilibrado se resuelve asegurando que:
        # 1. Ambos frames (left_frame y right_frame) estén anclados arriba (sticky="n").
        # 2. El `scrollable_frame` use el mismo color de fondo (`BG_COLOR`).
        # 3. El `scrollable_frame` se adapte a su contenido (grid/pack).
        # Los cambios en `left_frame` y `right_frame` para que tengan menos padding `padx=20` 
        # y la uniformidad de color en `scrollable_frame` y `canvas` lo solucionan.


    def load_all_comboboxes(self):
        """Carga todos los datos para los ComboBoxes usando métodos especializados y genéricos."""
        
        # 1. Carga de Personas (Autores, Traductores, Ilustradores, Editores)
        person_fields = {
            'author': self.author_combobox, 
            'translator': self.translator_combobox, 
            'illustrator': self.illustrator_combobox, 
            'editor': self.editor_combobox
        }
        for table_name, combobox in person_fields.items():
            data_map, display_list = load_person_data(table_name)
            self.data_maps[table_name] = data_map
            combobox['values'] = display_list

        # 2. Carga de datos simples 
        simple_fields = {
            'category': (self.category_combobox, 'name'),
            'genre': (self.genre_combobox, 'name'),
            'publisher': (self.publisher_combobox, 'name'),
            'series': (self.series_combobox, 'title'),
            'language': (self.language_combobox, 'name'),
            'award': (self.award_combobox, 'name'),
            'subject': (self.subject_combobox, 'name'),
        }
        for table_name, (combobox, display_col) in simple_fields.items():
            data_map, display_list = load_simple_data(table_name, display_col)
            self.data_maps[table_name] = data_map
            combobox['values'] = display_list

    def get_selected_id(self, combobox_name):
        """Devuelve el ID seleccionado para un ComboBox dado su nombre."""
        selected_text = getattr(self, f"{combobox_name}_combobox").get()
        data_map = self.data_maps.get(combobox_name, {})
        return data_map.get(selected_text)

    def load_book_data_for_edit(self):
        """Carga los datos del libro seleccionado para rellenar el formulario."""
        conn = None
        try:
            conn = create_db_connection()
            cursor = conn.cursor()
            
            # Consulta para obtener todos los datos necesarios para rellenar el formulario
            query = """
                SELECT 
                    b.title, b.publicationYear, b.isbn, b.description, 
                    c.name as category, g.name as genre, 
                    t.name || ' ' || t.lastname as translator, 
                    i.name || ' ' || i.lastname as illustrator, 
                    e.name || ' ' || e.lastname as editor, 
                    p.name as publisher, s.title as series, 
                    l.name as language, a.name as award,
                    ba.authorid, sub.subjectid
                FROM book b
                LEFT JOIN category c ON b.idCategory = c.id
                LEFT JOIN genre g ON b.idGenre = g.id
                LEFT JOIN author t ON b.idTranslator = t.id 
                LEFT JOIN author i ON b.idIllustrator = i.id 
                LEFT JOIN author e ON b.idEditor = e.id 
                LEFT JOIN publisher p ON b.idPublisher = p.id
                LEFT JOIN series s ON b.idSeries = s.id
                LEFT JOIN language l ON b.idLanguage = l.id
                LEFT JOIN award a ON b.idAward = a.id
                LEFT JOIN bookauthor ba ON b.id = ba.bookid AND ba.status = TRUE
                LEFT JOIN booksubject sub ON b.id = sub.bookid AND sub.status = TRUE
                WHERE b.id = %s;
            """
            cursor.execute(query, (self.book_id,))
            record = cursor.fetchone()
            
            if record:
                # Mapeo de columnas de la BD a nombres de widgets/campos
                data = {
                    'title': record[0], 'year': record[1], 'isbn': record[2], 'description': record[3],
                    'category': record[4], 'genre': record[5], 'translator': record[6], 
                    'illustrator': record[7], 'editor': record[8], 'publisher': record[9],
                    'series': record[10], 'language': record[11], 'award': record[12]
                }
                id_author = record[13]
                id_subject = record[14]

                # Rellenar campos simples (manejo de None)
                self.title_entry.delete(0, tk.END); self.title_entry.insert(0, data['title'] if data['title'] is not None else '')
                self.year_entry.delete(0, tk.END); self.year_entry.insert(0, data['year'] if data['year'] is not None else '')
                self.isbn_entry.delete(0, tk.END); self.isbn_entry.insert(0, data['isbn'] if data['isbn'] is not None else '')
                self.description_text.delete("1.0", tk.END); self.description_text.insert("1.0", data['description'] if data['description'] is not None else '')

                # Rellenar Comboboxes
                self.category_combobox.set(data['category'] or '')
                self.genre_combobox.set(data['genre'] or '')
                self.publisher_combobox.set(data['publisher'] or '')
                self.series_combobox.set(data['series'] or '')
                self.language_combobox.set(data['language'] or '')
                self.award_combobox.set(data['award'] or '')
                
                self.translator_combobox.set(data['translator'] or '')
                self.illustrator_combobox.set(data['illustrator'] or '')
                self.editor_combobox.set(data['editor'] or '')
                
                # Rellenar Autor y Subject 
                if id_author:
                    author_map = self.data_maps['author']
                    author_name = next((name for name, id_val in author_map.items() if id_val == id_author), '')
                    self.author_combobox.set(author_name)

                if id_subject:
                    subject_map = self.data_maps['subject']
                    subject_name = next((name for name, id_val in subject_map.items() if id_val == id_subject), '')
                    self.subject_combobox.set(subject_name)

            
        except Exception as e:
            messagebox.showerror("Error de Carga", f"Error al cargar datos del libro ID {self.book_id}: {e}")
        finally:
            if conn:
                conn.close()

    def save_book(self):
        """Maneja la lógica de Inserción y Actualización, incluyendo auditoría."""
        
        # 1. Obtención de datos del formulario
        title = self.title_entry.get().strip()
        year = self.year_entry.get().strip()
        isbn = self.isbn_entry.get().strip()
        description = self.description_text.get("1.0", tk.END).strip() 
        
        # 2. Obtención de IDs
        id_category = self.get_selected_id('category')
        id_genre = self.get_selected_id('genre')
        id_translator = self.get_selected_id('translator')
        id_illustrator = self.get_selected_id('illustrator')
        id_editor = self.get_selected_id('editor')
        id_publisher = self.get_selected_id('publisher')
        id_series = self.get_selected_id('series')
        id_language = self.get_selected_id('language')
        id_award = self.get_selected_id('award')
        
        id_author = self.get_selected_id('author')
        id_subject = self.get_selected_id('subject')

        if not (title and year and isbn and id_category and id_author):
            messagebox.showwarning("Datos Incompletos", "Debe completar al menos Título, Año, ISBN, Categoría y Autor.")
            return
        
        conn = None
        try:
            conn = create_db_connection()
            cursor = conn.cursor()
            current_time = datetime.now()

            if self.book_id is None:
                # --- INSERCIÓN ---
                book_query = """
                    INSERT INTO book (
                        title, publicationYear, description, isbn, 
                        idCategory, idGenre, idTranslator, idIllustrator, idEditor, idPublisher, 
                        idSeries, idLanguage, idAward, status, idUserCreate, dateCreate
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, TRUE, %s, %s) 
                    RETURNING id;
                """
                cursor.execute(book_query, (
                    title, year, description, isbn,
                    id_category, id_genre, id_translator, id_illustrator, id_editor, id_publisher,
                    id_series, id_language, id_award, CURRENT_USER_ID, current_time
                ))
                book_id = cursor.fetchone()[0]
                action_message = f"Libro '{title}' (ID: {book_id}) guardado exitosamente."
            else:
                # --- ACTUALIZACIÓN ---
                book_id = self.book_id
                book_query = """
                    UPDATE book SET
                        title = %s, publicationYear = %s, description = %s, isbn = %s, 
                        idCategory = %s, idGenre = %s, idTranslator = %s, idIllustrator = %s, idEditor = %s, idPublisher = %s, 
                        idSeries = %s, idLanguage = %s, idAward = %s, 
                        idUserUpdate = %s, dateUpdate = %s
                    WHERE id = %s;
                """
                cursor.execute(book_query, (
                    title, year, description, isbn,
                    id_category, id_genre, id_translator, id_illustrator, id_editor, id_publisher,
                    id_series, id_language, id_award, 
                    CURRENT_USER_ID, current_time, book_id
                ))
                action_message = f"Libro '{title}' (ID: {book_id}) actualizado exitosamente."
            
            # --- MANEJO DE TABLAS M-a-M (bookauthor) ---
            
            deactivate_author_query = """
                UPDATE bookauthor 
                SET status = FALSE, idUserDelete = %s, dateDelete = %s 
                WHERE bookid = %s AND status = TRUE;
            """
            cursor.execute(deactivate_author_query, (CURRENT_USER_ID, current_time, book_id))

            if id_author:
                reactivate_author_query = """
                    UPDATE bookauthor 
                    SET status = TRUE, idUserUpdate = %s, dateUpdate = %s, idUserDelete = NULL, dateDelete = NULL
                    WHERE bookid = %s AND authorid = %s;
                """
                cursor.execute(reactivate_author_query, (CURRENT_USER_ID, current_time, book_id, id_author))
                
                if cursor.rowcount == 0:
                    insert_author_query = """
                        INSERT INTO bookauthor (bookid, authorid, status, idUserCreate, dateCreate) 
                        VALUES (%s, %s, TRUE, %s, %s);
                    """
                    cursor.execute(insert_author_query, (book_id, id_author, CURRENT_USER_ID, current_time))


            # --- MANEJO DE TABLAS M-a-M (booksubject) ---
            
            deactivate_subject_query = """
                UPDATE booksubject 
                SET status = FALSE, idUserDelete = %s, dateDelete = %s 
                WHERE bookid = %s AND status = TRUE;
            """
            cursor.execute(deactivate_subject_query, (CURRENT_USER_ID, current_time, book_id))

            if id_subject:
                reactivate_subject_query = """
                    UPDATE booksubject 
                    SET status = TRUE, idUserUpdate = %s, dateUpdate = %s, idUserDelete = NULL, dateDelete = NULL
                    WHERE bookid = %s AND subjectid = %s;
                """
                cursor.execute(reactivate_subject_query, (CURRENT_USER_ID, current_time, book_id, id_subject))
                
                if cursor.rowcount == 0:
                    insert_subject_query = """
                        INSERT INTO booksubject (bookid, subjectid, status, idUserCreate, dateCreate) 
                        VALUES (%s, %s, TRUE, %s, %s);
                    """
                    cursor.execute(insert_subject_query, (book_id, id_subject, CURRENT_USER_ID, current_time))

            conn.commit()
            
            messagebox.showinfo("Éxito", action_message)
            
            if self.master and hasattr(self.master, 'filter_data'):
                self.master.filter_data() 
            self.destroy()

        except Exception as e:
            messagebox.showerror("Error de Base de Datos", f"Error al guardar/actualizar el libro: {e}")
            if conn:
                conn.rollback()
        finally:
            if conn:
                conn.close()


# --- 6. CLASE DEL MENÚ PRINCIPAL (Muestra la tabla de datos y el buscador) ---

class MainForm(tk.Frame):
    """Ventana principal que muestra los datos de la vista vw_bookdetails y permite filtrar."""
    def __init__(self, master=None):
        super().__init__(master, bg='#F0F0F0') 
        self.master = master
        self.master.title("Menú Principal BookDB - Detalles de Libros")
        self.master.geometry("800x450") 
        self.master.resizable(True, True)
        self.pack(fill="both", expand=True) 
        self.create_widgets()
        self.load_data() 

    def open_book_edit_form(self, book_id=None):
        """Abre el formulario para agregar o editar un libro."""
        edit_window = BookEditForm(master=self, book_id=book_id) 
        edit_window.grab_set() 
        self.master.wait_window(edit_window)

    def create_widgets(self):
        # Frame de Controles (donde van los botones y el buscador)
        control_frame = tk.Frame(self, bg='#F0F0F0')
        control_frame.pack(pady=10, padx=20, fill="x")

        # --- Botones de Acción ---
        action_frame = tk.Frame(control_frame, bg='#F0F0F0')
        action_frame.pack(side=tk.LEFT)

        #Botones de exportación 

                # --- Botones de Exportación ---
        export_frame = tk.Frame(control_frame, bg='#F0F0F0')
        export_frame.pack(side=tk.LEFT, padx=20)

        tk.Button(export_frame, text="Exportar CSV",
                  command=self.export_to_csv).pack(side=tk.LEFT, padx=3)

        tk.Button(export_frame, text="Exportar JSON",
                  command=self.export_to_json).pack(side=tk.LEFT, padx=3)

        tk.Button(export_frame, text="Exportar XML",
                  command=self.export_to_xml).pack(side=tk.LEFT, padx=3)

        tk.Button(export_frame, text="Exportar HTML",
                  command=self.export_to_html).pack(side=tk.LEFT, padx=3)


        # Botón para Agregar Nuevo Libro
        tk.Button(action_frame, text="➕ Agregar Libro", 
                  command=lambda: self.open_book_edit_form(book_id=None), 
                  bg="#36B34A", fg="white", font=('Arial', 10, 'bold')).pack(side=tk.LEFT, padx=5)
        
        # Botón para Editar Libro
        self.edit_btn = tk.Button(action_frame, text="✏️ Editar Libro", 
                  command=self.edit_selected_book, 
                  bg="#3670B3", fg="white", font=('Arial', 10, 'bold'), state=tk.DISABLED)
        self.edit_btn.pack(side=tk.LEFT, padx=5)
        
        # Botón para Eliminar Lógico
        self.delete_btn = tk.Button(action_frame, text="🗑️ Eliminar Libro", 
                  command=self.delete_selected_book, 
                  bg="#B33636", fg="white", font=('Arial', 10, 'bold'), state=tk.DISABLED)
        self.delete_btn.pack(side=tk.LEFT, padx=5)

        # --- Buscador ---
        search_frame = tk.Frame(control_frame, bg='#F0F0F0')
        search_frame.pack(side=tk.RIGHT)
        
        tk.Label(search_frame, text="Buscar:", font=('Arial', 10), bg='#F0F0F0').pack(side=tk.LEFT, padx=(10, 5))
        self.search_entry = tk.Entry(search_frame, width=30)
        self.search_entry.pack(side=tk.LEFT, padx=5)
        self.search_entry.bind("<KeyRelease>", self.filter_data) 
        
        # Frame para contener el Treeview y los Scrollbars
        table_frame = tk.Frame(self)
        table_frame.pack(pady=10, padx=20, fill="both", expand=True)

        # Treeview (la tabla) y Scrollbars
        scroll_y = ttk.Scrollbar(table_frame, orient="vertical")
        scroll_y.pack(side="right", fill="y")
        scroll_x = ttk.Scrollbar(table_frame, orient="horizontal")
        scroll_x.pack(side="bottom", fill="x") 
        
        self.tree = ttk.Treeview(
            table_frame, 
            yscrollcommand=scroll_y.set, 
            xscrollcommand=scroll_x.set, 
            selectmode="browse" 
        )
        self.tree.pack(fill="both", expand=True)
        self.tree.bind('<<TreeviewSelect>>', self.on_tree_select) 
        
        scroll_y.config(command=self.tree.yview)
        scroll_x.config(command=self.tree.xview) 

        # Configurar estilos 
        style = ttk.Style()
        style.theme_use("clam") 
        style.configure("Treeview.Heading", font=('Arial', 10, 'bold'), background="#3670B3", foreground="white")
        style.configure("Treeview", font=('Arial', 10), rowheight=25)

    def on_tree_select(self, event):
        """Habilita o deshabilita los botones de edición/eliminación según la selección."""
        selected_item = self.tree.selection()
        if selected_item:
            self.edit_btn.config(state=tk.NORMAL)
            self.delete_btn.config(state=tk.NORMAL)
        else:
            self.edit_btn.config(state=tk.DISABLED)
            self.delete_btn.config(state=tk.DISABLED)

    def get_selected_book_id(self):
        """Retorna el ID del libro seleccionado (asumiendo que es la columna 0)."""
        selected_item = self.tree.focus()
        if not selected_item:
            return None
        values = self.tree.item(selected_item, 'values')
        try:
            return int(values[0])
        except (IndexError, ValueError):
            return None

    def edit_selected_book(self):
        """Llama al formulario de edición con el ID del libro seleccionado."""
        book_id = self.get_selected_book_id()
        if book_id:
            self.open_book_edit_form(book_id=book_id)

    def delete_selected_book(self):
        """Llama a la función de eliminación lógica para el libro seleccionado."""
        book_id = self.get_selected_book_id()
        if not book_id:
            messagebox.showwarning("Selección", "Debe seleccionar un libro para eliminar.")
            return

        selected_item = self.tree.focus()
        try:
            book_title = self.tree.item(selected_item, 'values')[1] 
        except IndexError:
            book_title = f"ID: {book_id}"

        if messagebox.askyesno("Confirmar Eliminación Lógica", f"¿Está seguro de eliminar lógicamente el libro: '{book_title}'?"):
            self._execute_delete_logic(book_id)

    def _execute_delete_logic(self, book_id):
        """Ejecuta la actualización del estado y los campos de auditoría de eliminación."""
        conn = None
        try:
            conn = create_db_connection()
            cursor = conn.cursor()
            current_time = datetime.now()
            
            delete_query = """
                UPDATE book 
                SET status = FALSE, 
                    idUserDelete = %s, 
                    dateDelete = %s
                WHERE id = %s;
            """
            cursor.execute(delete_query, (CURRENT_USER_ID, current_time, book_id))
            conn.commit()
            
            messagebox.showinfo("Éxito", f"Libro ID {book_id} eliminado lógicamente (status=FALSE).")
            self.filter_data() 
            
        except Exception as e:
            messagebox.showerror("Error de Eliminación", f"Error al realizar la eliminación lógica: {e}")
            if conn:
                conn.rollback()
        finally:
            if conn:
                conn.close()

    def load_data(self, query="SELECT * FROM public.vw_bookdetails WHERE status = TRUE;"):
        """Obtiene los datos de la vista y los carga en el Treeview usando una query dada."""
        conn = None
        try:
            conn = create_db_connection()
            cursor = conn.cursor()
            
            cursor.execute(query)
            
            columns = [desc[0] for desc in cursor.description]
            
            if not self.tree["columns"]:
                self.tree["columns"] = columns
                self.tree["show"] = "headings" 
                for col in columns:
                    self.tree.heading(col, text=col.replace('_', ' ').title(), anchor="w")
                    self.tree.column(col, anchor="w", width=120)

            self.tree.delete(*self.tree.get_children())
            
            for row in cursor.fetchall():
                self.tree.insert("", "end", values=row)
            
            cursor.close()
            
        except OperationalError as e:
            messagebox.showerror(
                "Error de Conexión a DB", 
                f"No se pudo cargar la vista. Revise la conexión o si 'vw_bookdetails' existe.\nDetalles: {e}"
            )
        except Exception as e:
            messagebox.showerror("Error de Datos", f"Ocurrió un error inesperado al cargar los datos: {e}")
        finally:
            if conn is not None:
                conn.close()

    def filter_data(self, event=None):
        """Filtra los datos de vw_bookdetails SOLAMENTE por el Título."""
        search_term = self.search_entry.get().strip()
        
        base_query = "SELECT * FROM public.vw_bookdetails WHERE status = TRUE" 
        
        if not search_term:
            self.load_data(base_query + ";")
            return
            
        # Consulta filtrada solo por 'title'
        filter_query = f"""
            {base_query}
            AND (title ILIKE '%{search_term}%');
        """
        self.load_data(filter_query)

#MÉTODOS PARA EXPORTAR

        # ---------------- EXPORTACIONES ----------------

    def get_treeview_data(self):
        columns = self.tree["columns"]
        rows = []
        for item in self.tree.get_children():
            rows.append(self.tree.item(item)["values"])
        return columns, rows

    def export_to_csv(self):
        file_path = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv")],
            title="Guardar archivo CSV"
        )

        if not file_path:
            return

        columns, rows = self.get_treeview_data()

        with open(file_path, "w", newline="", encoding="utf-8") as file:
            writer = csv.writer(file)
            writer.writerow(columns)
            for row in rows:
                writer.writerow(row)

        messagebox.showinfo("Exportación", "Archivo CSV exportado correctamente")

    def export_to_json(self):
        file_path = filedialog.asksaveasfilename(
            defaultextension=".json",
            filetypes=[("JSON files", "*.json")],
            title="Guardar archivo JSON"
        )

        if not file_path:
            return

        columns, rows = self.get_treeview_data()
        data = []

        for row in rows:
            data.append(dict(zip(columns, row)))

        with open(file_path, "w", encoding="utf-8") as file:
            json.dump(data, file, indent=4, ensure_ascii=False)

        messagebox.showinfo("Exportación", "Archivo JSON exportado correctamente")

   

    def export_to_xml(self):
        file_path = filedialog.asksaveasfilename(
            defaultextension=".xml",
            filetypes=[("XML files", "*.xml")],
            title="Guardar archivo XML"
        )

        if not file_path:
            return

        columns, rows = self.get_treeview_data()

        root = Element("Books")

        def sanitize_tag(tag):
            return (
                tag.strip()
                   .lower()
                   .replace(" ", "_")
                   .replace("-", "_")
            )

        for row in rows:
            book = SubElement(root, "Book")
            for col, val in zip(columns, row):
                safe_col = sanitize_tag(col)
                field = SubElement(book, safe_col)
                field.text = "" if val is None else str(val)

        tree = ElementTree(root)
        tree.write(file_path, encoding="utf-8", xml_declaration=True)

        messagebox.showinfo("Exportación", "Archivo XML exportado correctamente")



    def export_to_html(self):
        file_path = filedialog.asksaveasfilename(
            defaultextension=".html",
            filetypes=[("HTML files", "*.html")],
            title="Guardar archivo HTML"
        )

        if not file_path:
            return

        columns, rows = self.get_treeview_data()

        html = """
        <html>
        <head>
            <meta charset="UTF-8">
            <title>BookDB Export</title>
            <style>
                body { font-family: Arial; background-color: #f4f4f4; padding: 20px; }
                table {
                    border-collapse: collapse;
                    width: 100%;
                    background-color: white;
                }
                th, td {
                    border: 1px solid #ccc;
                    padding: 8px;
                    text-align: left;
                }
                th {
                    background-color: #3670B3;
                    color: white;
                }
                tr:nth-child(even) {
                    background-color: #f2f2f2;
                }
            </style>
        </head>
        <body>
            <h2>Listado de Libros</h2>
            <table>
                <tr>
        """

        for col in columns:
            html += f"<th>{col}</th>"

        html += "</tr>"

        for row in rows:
            html += "<tr>"
            for val in row:
                html += f"<td>{val}</td>"
            html += "</tr>"

        html += """
            </table>
        </body>
        </html>
        """

        with open(file_path, "w", encoding="utf-8") as file:
            file.write(html)

        messagebox.showinfo("Exportación", "Archivo HTML exportado correctamente")


# --- 7. CLASE DEL FORMULARIO DE LOGIN ---

class LoginForm(tk.Frame):
    def __init__(self, master=None):
        super().__init__(master, bg='#E9967A') 
        
        self.master = master
        self.master.title("Login BookDB (Python)")
        self.master.geometry("350x250")
        self.master.resizable(False, False)
        self.master.configure(bg='#E9967A') 
        self.pack(fill="both", expand=True) 
        self.create_widgets()

    def create_widgets(self):
        input_frame = tk.Frame(self, bg='#E9967A') 
        input_frame.pack(pady=20, padx=20)

        # Campo de Usuario
        tk.Label(input_frame, text="Usuario:", bg='#E9967A').grid(row=0, column=0, padx=5, pady=5, sticky="w")
        self.user_entry = tk.Entry(input_frame)
        self.user_entry.grid(row=0, column=1, padx=5, pady=5)
        
        # Campo de Contraseña
        tk.Label(input_frame, text="Contraseña:", bg='#E9967A').grid(row=1, column=0, padx=5, pady=5, sticky="w")
        self.pass_entry = tk.Entry(input_frame, show="*") 
        self.pass_entry.grid(row=1, column=1, padx=5, pady=5)
        
        # Botón de Login
        self.login_button = tk.Button(
            self, 
            text="Login", 
            command=self.handle_login,
            bg="#3670B3", 
            fg="white", 
            width=15, 
            font=('Times New Roman', 15, 'bold')
        )
        self.login_button.pack(pady=10)
        self.user_entry.focus()
        
        self.master.bind('<Return>', lambda event: self.handle_login()) 


    def handle_login(self):
        """Maneja la lógica de validación de credenciales."""
        username = self.user_entry.get().strip()
        password = self.pass_entry.get().strip()

        if not username or not password:
            messagebox.showwarning("Campos Vacíos", "Por favor, ingresa tu usuario y contraseña.")
            return

        hashed_password = hash_password(password)
        
        conn = None
        try:
            conn = create_db_connection()
            cursor = conn.cursor()

            query = """
                SELECT COUNT(*) FROM "public"."user" 
                WHERE name = %s AND password = %s;
            """
            
            cursor.execute(query, (username, hashed_password))
            count = cursor.fetchone()[0]
            
            cursor.close()
            
            if count == 1:
                messagebox.showinfo("Éxito", "Acceso concedido.")
                self.show_main_form() 
            else:
                messagebox.showerror("Error de Login", " Usuario o contraseña incorrectos.")
                self.pass_entry.delete(0, tk.END) 
                self.user_entry.focus()
            
        except OperationalError as e:
            messagebox.showerror(
                "Error de Conexión a DB", 
                f"No se pudo conectar a PostgreSQL. Revisa la configuración del servidor.\nDetalles: {e}"
            )
        except Exception as e:
            messagebox.showerror(
                "Error Inesperado", 
                f"Ocurrió un error inesperado durante el proceso de login: {e}"
            )
        finally:
            if conn is not None:
                conn.close()

    def show_main_form(self):
        """Abre la ventana principal con el Treeview de datos."""
        self.master.withdraw() 
        
        main_window = tk.Toplevel(self.master)
        app = MainForm(master=main_window) 
        
        main_window.protocol("WM_DELETE_WINDOW", lambda: self.master.destroy()) 


# --- 8. INICIO DE LA APLICACIÓN ---

if __name__ == "__main__":
    if sys.platform.startswith('win'):
        os.environ['PYTHONIOENCODING'] = 'utf-8'

    root = tk.Tk()
    app = LoginForm(master=root)
    root.mainloop()
