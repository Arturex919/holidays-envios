# Holidays Envios - Servidor Flask Principal
import os
import threading
from flask import Flask, render_template, request, jsonify, redirect, url_for
from werkzeug.utils import secure_filename

from config import *
from database import *
from sms_sender import sms_sender
from file_processor import process_file, save_uploaded_file, get_file_preview

# Crear aplicación Flask
app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = 'uploads'
app.config['MAX_CONTENT_LENGTH'] = MAX_FILE_SIZE

# Crear carpetas necesarias
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

# Variable global para el archivo actual
current_file = None
current_contacts = []

# Inicializar base de datos
init_database()

# Variable global para el thread de envío
sending_thread = None


@app.route('/')
def index():
    """Página principal"""
    return render_template('index.html')


@app.route('/api/status')
def api_status():
    """Estado de la conexión ADB"""
    connected = sms_sender.check_adb_connection()
    devices = sms_sender.get_connected_devices() if connected else []
    status = sms_sender.get_status()

    return jsonify({
        'adb_connected': connected,
        'devices': devices,
        'sender_status': status
    })


@app.route('/api/upload', methods=['POST'])
def api_upload():
    """Subir archivo CSV/Excel"""
    global current_file, current_contacts

    if 'file' not in request.files:
        return jsonify({'success': False, 'error': 'No se seleccionó archivo'}), 400

    file = request.files['file']

    if file.filename == '':
        return jsonify({'success': False, 'error': 'No se seleccionó archivo'}), 400

    # Guardar archivo
    filepath, error = save_uploaded_file(file, app.config['UPLOAD_FOLDER'])

    if error:
        return jsonify({'success': False, 'error': error}), 400

    current_file = filepath

    # Obtener vista previa
    preview = get_file_preview(filepath)

    return jsonify({
        'success': True,
        'filepath': filepath,
        'preview': preview
    })


@app.route('/api/preview', methods=['POST'])
def api_preview():
    """Vista previa del archivo procesado con mensaje"""
    global current_file, current_contacts

    if not current_file:
        return jsonify({'success': False, 'error': 'No hay archivo cargado'}), 400

    data = request.get_json()
    subject = data.get('subject', '')
    body = data.get('body', '')

    if not body:
        return jsonify({'success': False, 'error': 'El mensaje es requerido'}), 400

    # Procesar archivo
    result = process_file(current_file, subject, body)

    if result['success']:
        current_contacts = result['contacts']

    return jsonify(result)


@app.route('/api/send', methods=['POST'])
def api_send():
    """Iniciar envío de SMS"""
    global current_contacts, sending_thread

    if sms_sender.is_sending:
        return jsonify({'success': False, 'error': 'Ya hay un envío en progreso'}), 400

    if not current_contacts:
        return jsonify({'success': False, 'error': 'No hay contactos cargados'}), 400

    data = request.get_json()
    campaign_name = data.get('name', f'Campaña {pd.Timestamp.now().strftime("%Y-%m-%d %H:%M")}')

    # Verificar conexión ADB
    if not sms_sender.check_adb_connection():
        return jsonify({'success': False, 'error': 'No hay dispositivo Android conectado'}), 400

    # Crear campaña en la base de datos
    campaign_id = create_campaign(campaign_name, current_contacts)

    # Obtener mensajes pendientes
    messages = get_pending_messages(campaign_id)

    # Función de callback para actualizar progreso
    def message_callback(msg_id, status, result):
        pass  # Las actualizaciones se hacen en sms_sender

    # Función de callback para finalización
    def complete_callback(camp_id, sent, failed):
        pass  # Las actualizaciones se hacen en sms_sender

    # Iniciar envío en thread separado
    sending_thread = threading.Thread(
        target=sms_sender.send_campaign,
        args=(campaign_id, messages, message_callback, complete_callback)
    )
    sending_thread.start()

    return jsonify({
        'success': True,
        'campaign_id': campaign_id,
        'total_messages': len(messages)
    })


@app.route('/api/stop', methods=['POST'])
def api_stop():
    """Detener envío actual"""
    if not sms_sender.is_sending:
        return jsonify({'success': False, 'error': 'No hay envío en progreso'}), 400

    sms_sender.stop_sending()

    return jsonify({'success': True, 'message': 'Envío detenido'})


@app.route('/api/stats/<int:campaign_id>')
def api_stats(campaign_id):
    """Obtener estadísticas de una campaña"""
    campaign = get_campaign(campaign_id)

    if not campaign:
        return jsonify({'success': False, 'error': 'Campaña no encontrada'}), 404

    messages = get_messages_by_status(campaign_id)

    return jsonify({
        'success': True,
        'campaign': campaign,
        'messages': messages,
        'stats': {
            'total': campaign['total_contacts'],
            'sent': campaign['sent_count'],
            'failed': campaign['failed_count'],
            'pending': campaign['pending_count']
        }
    })


@app.route('/api/messages/<int:campaign_id>')
def api_messages(campaign_id):
    """Obtener mensajes filtrados de una campaña"""
    status = request.args.get('status', 'all')

    messages = get_messages_by_status(campaign_id, status)
    campaign = get_campaign(campaign_id)

    return jsonify({
        'success': True,
        'messages': messages,
        'campaign': campaign
    })


@app.route('/api/campaigns')
def api_campaigns():
    """Obtener todas las campañas"""
    campaigns = get_all_campaigns()

    return jsonify({
        'success': True,
        'campaigns': campaigns
    })


@app.route('/api/settings', methods=['GET', 'POST'])
def api_settings():
    """Obtener o actualizar configuraciones"""
    if request.method == 'POST':
        data = request.get_json()
        for key, value in data.items():
            update_setting(key, value)
        
        # Aplicar configuraciones al sender
        from sms_sender import sms_sender
        sms_sender.refresh_adb_path()
        
        return jsonify({'success': True})
    
    settings = get_all_settings()
    return jsonify({
        'success': True,
        'settings': settings
    })


@app.route('/api/latest')
def api_latest():
    """Obtener la campaña más reciente"""
    campaign = get_latest_campaign()

    if campaign:
        messages = get_messages_by_status(campaign['id'])
        return jsonify({
            'success': True,
            'campaign': campaign,
            'messages': messages
        })

    return jsonify({
        'success': True,
        'campaign': None,
        'messages': []
    })


# Importar pandas para timestamps
import pandas as pd


if __name__ == '__main__':
    print("=" * 50)
    print("  HOLIDAYS ENVIOS - Sistema de Envío SMS")
    print("=" * 50)
    print(f"  Servidor: http://{FLASK_HOST}:{FLASK_PORT}")
    print(f"  Base de datos: {DATABASE_PATH}")
    print("=" * 50)
    print("\nPara usar la aplicación:")
    print("1. Conecta tu teléfono Android por USB")
    print("2. Activa la 'Depuración USB' en tu teléfono")
    print("3. Abre el navegador en la dirección indicada")
    print("\n")

    app.run(host=FLASK_HOST, port=FLASK_PORT, debug=FLASK_DEBUG)