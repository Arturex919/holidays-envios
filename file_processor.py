# Procesador de archivos CSV/Excel - Holidays Envios
import pandas as pd
import os
import re
from werkzeug.utils import secure_filename
from config import ALLOWED_EXTENSIONS, MAX_FILE_SIZE

def allowed_file(filename):
    """Verificar si la extensión del archivo es permitida"""
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def validate_phone_number(phone):
    """Validar y normalizar número de teléfono"""
    if phone is None:
        return None, "Número vacío"

    # Convertir a string y limpiar
    phone_str = str(phone).strip()

    # Remover espacios, guiones, paréntesis
    phone_str = re.sub(r'[\s\-\(\)\.]', '', phone_str)

    # Verificar que solo contiene dígitos y opcionalmente +
    if not re.match(r'^\+?\d+$', phone_str):
        return None, f"Formato inválido: {phone}"

    # Verificar longitud mínima (mínimo 8 dígitos para números locales)
    if len(phone_str.replace('+', '')) < 8:
        return None, f"Número demasiado corto: {phone}"

    # Verificar longitud máxima (máximo 15 dígitos según E.164)
    if len(phone_str.replace('+', '')) > 15:
        return None, f"Número demasiado largo: {phone}"

    return phone_str, None

def process_file(filepath, default_subject='', default_body=''):
    """Procesar archivo CSV o Excel y extraer contactos"""
    try:
        # Determinar tipo de archivo
        ext = filepath.rsplit('.', 1)[1].lower()

        # Leer archivo
        if ext == 'csv':
            df = pd.read_csv(filepath, dtype=str)
        else:  # xlsx, xls
            df = pd.read_excel(filepath, dtype=str)

        # Buscar columna de números de teléfono
        phone_columns = ['telefono', 'teléfono', 'phone', 'numero', 'número',
                         'movil', 'móvil', 'celular', 'cell', 'mobile', 'tlf', 'tel']

        phone_col = None
        for col in df.columns:
            if col.lower().strip() in phone_columns:
                phone_col = col
                break

        # Si no encuentra columna conocida, usar la primera columna
        if phone_col is None:
            phone_col = df.columns[0]

        # Buscar columna de mensaje (opcional)
        message_columns = ['mensaje', 'message', 'msg', 'texto', 'body', 'cuerpo']
        message_col = None
        for col in df.columns:
            if col.lower().strip() in message_columns:
                message_col = col
                break

        # Buscar columna de asunto (opcional)
        subject_columns = ['asunto', 'subject', 'titulo', 'título', 'title']
        subject_col = None
        for col in df.columns:
            if col.lower().strip() in subject_columns:
                subject_col = col
                break

        # Procesar contactos
        contacts = []
        errors = []

        for idx, row in df.iterrows():
            phone = row.get(phone_col)
            validated_phone, error = validate_phone_number(phone)

            if validated_phone:
                contact = {
                    'phone': validated_phone,
                    'body': str(row.get(message_col, '')).strip() if message_col else default_body,
                    'subject': str(row.get(subject_col, '')).strip() if subject_col else default_subject,
                    'original_row': idx + 1
                }

                # Si hay mensaje personalizado, combinarlo
                if contact['body'] and default_body and contact['body'] != default_body:
                    contact['body'] = f"{default_body}\n{contact['body']}"

                # Si no hay cuerpo, usar el default
                if not contact['body']:
                    contact['body'] = default_body

                contacts.append(contact)
            else:
                errors.append({
                    'row': idx + 1,
                    'phone': str(phone),
                    'error': error
                })

        return {
            'success': True,
            'total_rows': len(df),
            'valid_contacts': len(contacts),
            'invalid_contacts': len(errors),
            'contacts': contacts,
            'errors': errors,
            'columns': list(df.columns),
            'phone_column': phone_col
        }

    except Exception as e:
        return {
            'success': False,
            'error': str(e),
            'contacts': []
        }

def get_file_preview(filepath, max_rows=10):
    """Obtener vista previa del archivo"""
    try:
        ext = filepath.rsplit('.', 1)[1].lower()

        if ext == 'csv':
            df = pd.read_csv(filepath, dtype=str, nrows=max_rows)
        else:
            df = pd.read_excel(filepath, dtype=str, nrows=max_rows)

        return {
            'success': True,
            'columns': list(df.columns),
            'rows': df.to_dict('records'),
            'total_shown': len(df)
        }

    except Exception as e:
        return {
            'success': False,
            'error': str(e)
        }

def save_uploaded_file(file, upload_folder):
    """Guardar archivo subido de forma segura"""
    if not file:
        return None, "No se proporcionó archivo"

    if not allowed_file(file.filename):
        return None, f"Extensión no permitida. Permitidas: {', '.join(ALLOWED_EXTENSIONS)}"

    # Verificar tamaño (approximado)
    file.seek(0, os.SEEK_END)
    size = file.tell()
    file.seek(0)

    if size > MAX_FILE_SIZE:
        return None, f"Archivo demasiado grande. Máximo: {MAX_FILE_SIZE // (1024*1024)}MB"

    # Nombre seguro
    filename = secure_filename(file.filename)
    timestamp = pd.Timestamp.now().strftime('%Y%m%d_%H%M%S')
    filename = f"{timestamp}_{filename}"

    filepath = os.path.join(upload_folder, filename)
    file.save(filepath)

    return filepath, None