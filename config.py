# Configuración de la aplicación Holidays Envios

# Configuración del servidor Flask
FLASK_HOST = '0.0.0.0'
FLASK_PORT = 5000
FLASK_DEBUG = True

# Configuración de rate limiting (anti-bloqueo)
RATE_LIMIT = {
    # Delay mínimo entre mensajes (segundos)
    'min_delay': 2,
    # Delay máximo entre mensajes (segundos)
    'max_delay': 5,
    # Máximo de mensajes por hora
    'max_per_hour': 50,
    # Pausa cada X mensajes
    'pause_every': 20,
    # Duración de la pausa (segundos)
    'pause_duration': 300,  # 5 minutos
    # Variación aleatoria adicional (segundos)
    'random_variance': 2,
}

# Configuración de la base de datos
DATABASE_PATH = 'holidays_envios.db'

# Configuración de ADB
ADB_CHECK_TIMEOUT = 5  # segundos

# Extensiones permitidas para archivos
ALLOWED_EXTENSIONS = {'csv', 'xlsx', 'xls'}

# Tamaño máximo de archivo (5MB)
MAX_FILE_SIZE = 5 * 1024 * 1024