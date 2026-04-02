# Base de datos SQLite para Holidays Envios
import sqlite3
import os
from datetime import datetime
from config import DATABASE_PATH

def get_connection():
    """Crear conexión a la base de datos"""
    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_database():
    """Inicializar tablas de la base de datos"""
    conn = get_connection()
    cursor = conn.cursor()

    # Tabla de campañas
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS campaigns (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            total_contacts INTEGER DEFAULT 0,
            sent_count INTEGER DEFAULT 0,
            failed_count INTEGER DEFAULT 0,
            pending_count INTEGER DEFAULT 0,
            status TEXT DEFAULT 'pending',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            completed_at TIMESTAMP
        )
    ''')

    # Tabla de mensajes
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            campaign_id INTEGER,
            phone TEXT NOT NULL,
            subject TEXT,
            body TEXT NOT NULL,
            status TEXT DEFAULT 'pending',
            error_message TEXT,
            attempts INTEGER DEFAULT 0,
            sent_at TIMESTAMP,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (campaign_id) REFERENCES campaigns (id)
        )
    ''')

    # Tabla de configuración
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT
        )
    ''')

    conn.commit()
    conn.close()

def create_campaign(name, contacts):
    """Crear una nueva campaña de envío"""
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute('''
        INSERT INTO campaigns (name, total_contacts, pending_count, status)
        VALUES (?, ?, ?, 'pending')
    ''', (name, len(contacts), len(contacts)))

    campaign_id = cursor.lastrowid

    # Insertar mensajes pendientes
    for contact in contacts:
        cursor.execute('''
            INSERT INTO messages (campaign_id, phone, subject, body, status)
            VALUES (?, ?, ?, ?, 'pending')
        ''', (campaign_id, contact['phone'], contact.get('subject', ''), contact.get('body', '')))

    conn.commit()
    conn.close()

    return campaign_id

def get_campaign(campaign_id):
    """Obtener una campaña por ID"""
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute('SELECT * FROM campaigns WHERE id = ?', (campaign_id,))
    campaign = cursor.fetchone()

    conn.close()
    return dict(campaign) if campaign else None

def get_all_campaigns():
    """Obtener todas las campañas"""
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute('SELECT * FROM campaigns ORDER BY created_at DESC')
    campaigns = [dict(row) for row in cursor.fetchall()]

    conn.close()
    return campaigns

def update_message_status(message_id, status, error_message=None):
    """Actualizar estado de un mensaje"""
    conn = get_connection()
    cursor = conn.cursor()

    sent_at = datetime.now().isoformat() if status == 'sent' else None

    cursor.execute('''
        UPDATE messages
        SET status = ?, error_message = ?, sent_at = ?, attempts = attempts + 1
        WHERE id = ?
    ''', (status, error_message, sent_at, message_id))

    conn.commit()
    conn.close()

def update_campaign_stats(campaign_id):
    """Actualizar estadísticas de una campaña"""
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute('''
        SELECT
            COUNT(CASE WHEN status = 'sent' THEN 1 END) as sent_count,
            COUNT(CASE WHEN status = 'failed' THEN 1 END) as failed_count,
            COUNT(CASE WHEN status = 'pending' THEN 1 END) as pending_count
        FROM messages WHERE campaign_id = ?
    ''', (campaign_id,))

    stats = cursor.fetchone()

    # Determinar estado de la campaña
    status = 'in_progress'
    if stats['pending_count'] == 0:
        status = 'completed'

    cursor.execute('''
        UPDATE campaigns
        SET sent_count = ?, failed_count = ?, pending_count = ?, status = ?,
            completed_at = CASE WHEN ? = 'completed' THEN ? ELSE completed_at END
        WHERE id = ?
    ''', (stats['sent_count'], stats['failed_count'], stats['pending_count'],
          status, status, datetime.now().isoformat(), campaign_id))

    conn.commit()
    conn.close()

def get_pending_messages(campaign_id):
    """Obtener mensajes pendientes de una campaña"""
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute('''
        SELECT * FROM messages
        WHERE campaign_id = ? AND status = 'pending'
    ''', (campaign_id,))

    messages = [dict(row) for row in cursor.fetchall()]
    conn.close()

    return messages

def get_messages_by_status(campaign_id, status=None):
    """Obtener mensajes filtrados por estado"""
    conn = get_connection()
    cursor = conn.cursor()

    if status and status != 'all':
        cursor.execute('''
            SELECT * FROM messages
            WHERE campaign_id = ? AND status = ?
            ORDER BY created_at DESC
        ''', (campaign_id, status))
    else:
        cursor.execute('''
            SELECT * FROM messages
            WHERE campaign_id = ?
            ORDER BY created_at DESC
        ''', (campaign_id,))

    messages = [dict(row) for row in cursor.fetchall()]
    conn.close()

    return messages

def get_latest_campaign():
    """Obtener la campaña más reciente"""
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute('SELECT * FROM campaigns ORDER BY id DESC LIMIT 1')
    campaign = cursor.fetchone()

    conn.close()
    return dict(campaign) if campaign else None

def stop_campaign(campaign_id):
    """Detener una campaña en progreso"""
    conn = get_connection()
    cursor = conn.cursor()

    # Marcar pendientes como stopped
    cursor.execute('''
        UPDATE messages
        SET status = 'stopped'
        WHERE campaign_id = ? AND status = 'pending'
    ''', (campaign_id,))

    # Actualizar estado de la campaña
    cursor.execute('''
        UPDATE campaigns
        SET status = 'stopped'
        WHERE id = ?
    ''', (campaign_id,))

    conn.commit()
    conn.close()

def get_setting(key, default=None):
    """Obtener un valor de configuración"""
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute('SELECT value FROM settings WHERE key = ?', (key,))
    row = cursor.fetchone()

    conn.close()
    return row['value'] if row else default

def update_setting(key, value):
    """Actualizar un valor de configuración"""
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute('''
        INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)
    ''', (key, str(value)))

    conn.commit()
    conn.close()

def get_all_settings():
    """Obtener todas las configuraciones"""
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute('SELECT * FROM settings')
    rows = cursor.fetchall()

    conn.close()
    return {row['key']: row['value'] for row in rows}

# Inicializar base de datos y configuraciones por defecto
if not os.path.exists(DATABASE_PATH):
    init_database()
    # Valores por defecto
    defaults = {
        'min_delay': '2',
        'max_delay': '5',
        'max_per_hour': '50',
        'pause_every': '20',
        'pause_duration': '300',
        'adb_path': r'C:\platform-tools\adb.exe'
    }
    for k, v in defaults.items():
        update_setting(k, v)
else:
    init_database()