# Holidays Envios - Sistema de Envío SMS

Sistema de envío de SMS automáticos utilizando un teléfono Android conectado por USB.

## Requisitos Previos

1. **Python 3.8+** instalado en tu computadora
2. **ADB (Android Debug Bridge)** instalado y en el PATH del sistema
3. **Teléfono Android** con Depuración USB activada

### Instalar ADB

1. Descarga Android SDK Platform Tools desde: https://developer.android.com/studio/releases/platform-tools
2. Extrae el archivo ZIP
3. Agrega la carpeta al PATH del sistema

### Activar Depuración USB en Android

1. Ve a Configuración > Acerca del teléfono
2. Toca "Número de compilación" 7 veces para activar opciones de desarrollador
3. Ve a Configuración > Opciones de desarrollador
4. Activa "Depuración USB"

## Instalación

1. Abre una terminal en la carpeta del proyecto

2. Instala las dependencias:
```bash
pip install -r requirements.txt
```

## Uso

1. Conecta tu teléfono Android por USB

2. Acepta la conexión de depuración en tu teléfono cuando aparezca el diálogo

3. Ejecuta la aplicación:
```bash
python app.py
```

4. Abre tu navegador en: http://127.0.0.1:5000

5. Sube un archivo CSV o Excel con los números de teléfono
   - El archivo debe tener una columna con números de teléfono
   - Columnas reconocidas automáticamente: telefono, phone, numero, movil, celular, tel

6. Escribe tu mensaje

7. Haz clic en "Vista Previa" para verificar los contactos

8. Inicia el envío

## Formato del Archivo

### CSV Ejemplo:
```
telefono
+34600123456
+34600234567
+34600345678
```

### Excel Ejemplo:
| telefono    | mensaje (opcional) |
|-------------|-------------------|
| +34600123456| Mensaje personalizado |

## Sistema Anti-Bloqueo

La aplicación incluye medidas para evitar bloqueos:

- **Delay aleatorio**: 2-5 segundos entre mensajes
- **Límite por hora**: Máximo 50 SMS/hora
- **Pausas automáticas**: 5 minutos cada 20 mensajes
- **Variación humana**: Tiempos aleatorios adicionales

## Configuración

Puedes modificar los parámetros en `config.py`:

```python
RATE_LIMIT = {
    'min_delay': 2,        # Delay mínimo (segundos)
    'max_delay': 5,        # Delay máximo (segundos)
    'max_per_hour': 50,    # Máximo SMS por hora
    'pause_every': 20,     # Pausa cada X mensajes
    'pause_duration': 300, # Duración de pausa (segundos)
}
```

## Estructura del Proyecto

```
holidays-envios/
├── app.py              # Servidor Flask principal
├── config.py           # Configuración
├── database.py         # Modelos SQLite
├── sms_sender.py       # Lógica de envío SMS
├── file_processor.py   # Procesamiento CSV/Excel
├── requirements.txt    # Dependencias Python
├── static/
│   ├── css/
│   │   └── style.css   # Estilos
│   └── js/
│       └── app.js       # Lógica frontend
├── templates/
│   └── index.html      # Interfaz principal
└── uploads/            # Archivos subidos
```

## Advertencia

El envío masivo de SMS puede resultar en bloqueos por parte de operadores de telefonía. Use esta herramienta responsablemente y cumpla con las regulaciones locales sobre comunicaciones electrónicas.