# Módulo de envío SMS vía ADB - Holidays Envios
import subprocess
import time
import random
import threading
import os
from datetime import datetime, timedelta
from config import RATE_LIMIT, ADB_CHECK_TIMEOUT

# Ruta completa a ADB
ADB_PATH = r'C:\platform-tools\adb.exe'

class SMSSender:
    def __init__(self):
        self.is_sending = False
        self.should_stop = False
        self.sent_this_hour = 0
        self.hour_start = datetime.now()
        self.current_campaign_id = None
        self.message_callback = None
        self.complete_callback = None

    def check_adb_connection(self):
        """Verificar si hay un dispositivo Android conectado vía ADB"""
        try:
            result = subprocess.run(
                [ADB_PATH, 'devices'],
                capture_output=True,
                text=True,
                timeout=ADB_CHECK_TIMEOUT
            )

            lines = result.stdout.strip().split('\n')
            # Buscar dispositivos (ignorar la línea de encabezado)
            devices = [line for line in lines[1:] if line.strip() and 'device' in line]

            return len(devices) > 0

        except subprocess.TimeoutExpired:
            return False
        except FileNotFoundError:
            return False
        except Exception as e:
            print(f"Error checking ADB: {e}")
            return False

    def get_connected_devices(self):
        """Obtener lista de dispositivos conectados"""
        try:
            result = subprocess.run(
                [ADB_PATH, 'devices'],
                capture_output=True,
                text=True,
                timeout=ADB_CHECK_TIMEOUT
            )

            devices = []
            lines = result.stdout.strip().split('\n')

            for line in lines[1:]:
                if line.strip() and 'device' in line:
                    parts = line.split('\t')
                    if len(parts) >= 2:
                        devices.append({
                            'id': parts[0],
                            'status': parts[1]
                        })

            return devices

        except Exception as e:
            print(f"Error getting devices: {e}")
            return []

    def _get_random_delay(self):
        """Calcular delay aleatorio para anti-bloqueo"""
        base_delay = random.uniform(RATE_LIMIT['min_delay'], RATE_LIMIT['max_delay'])
        variance = random.uniform(0, RATE_LIMIT['random_variance'])
        return base_delay + variance

    def _check_hourly_limit(self):
        """Verificar límite por hora"""
        now = datetime.now()

        # Reiniciar contador si pasó una hora
        if (now - self.hour_start).total_seconds() >= 3600:
            self.sent_this_hour = 0
            self.hour_start = now

        return self.sent_this_hour < RATE_LIMIT['max_per_hour']

    def _wait_for_hourly_limit(self):
        """Esperar hasta que haya espacio en el límite horario"""
        while not self._check_hourly_limit():
            wait_time = 60 - (datetime.now() - self.hour_start).total_seconds() % 60
            time.sleep(wait_time)

    def send_sms(self, phone_number, message):
        """Enviar un SMS vía ADB"""
        try:
            # Escapar comillas en el mensaje
            escaped_message = message.replace('"', '\\"').replace("'", "\\'")

            # Comando ADB para enviar SMS
            # Usamos el servicio isms con el método 7
            cmd = [
                ADB_PATH, 'shell',
                f'service call isms 7 i32 0 s16 "{phone_number}" s16 "null" s16 "{escaped_message}" s16 "null" s16 "null" s16 "null" s16 "null" s16 "null"'
            ]

            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=30
            )

            # Verificar resultado
            if result.returncode == 0:
                return True, "Enviado correctamente"
            else:
                return False, f"Error ADB: {result.stderr}"

        except subprocess.TimeoutExpired:
            return False, "Timeout al enviar"
        except Exception as e:
            return False, f"Error: {str(e)}"

    def send_sms_alternative(self, phone_number, message):
        """Método alternativo para enviar SMS (am broadcast)"""
        try:
            escaped_message = message.replace('"', '\\"').replace("'", "\\'")

            cmd = [
                ADB_PATH, 'shell',
                f'am broadcast -a android.intent.action.SENDTO -d sms:{phone_number} --es sms_body "{escaped_message}"'
            ]

            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=30
            )

            if result.returncode == 0:
                return True, "Enviado (método alternativo)"
            else:
                return False, f"Error: {result.stderr}"

        except Exception as e:
            return False, f"Error: {str(e)}"

    def _send_with_retry(self, phone_number, message, max_retries=2):
        """Enviar SMS con reintentos"""
        last_error = ""

        for attempt in range(max_retries):
            success, result = self.send_sms(phone_number, message)

            if success:
                return True, result

            last_error = result

            # Intentar método alternativo en segundo intento
            if attempt == 0:
                success, result = self.send_sms_alternative(phone_number, message)
                if success:
                    return True, result

            if attempt < max_retries - 1:
                time.sleep(2)

        return False, last_error

    def send_campaign(self, campaign_id, messages, message_callback=None, complete_callback=None):
        """Enviar una campaña completa de SMS"""
        self.is_sending = True
        self.should_stop = False
        self.current_campaign_id = campaign_id
        self.message_callback = message_callback
        self.complete_callback = complete_callback
        self.sent_this_hour = 0
        self.hour_start = datetime.now()

        messages_sent = 0
        messages_failed = 0
        messages_in_batch = 0

        for msg in messages:
            if self.should_stop:
                break

            # Verificar límite horario
            if not self._check_hourly_limit():
                self._wait_for_hourly_limit()

            # Enviar mensaje
            success, result = self._send_with_retry(msg['phone'], msg['body'])

            if success:
                messages_sent += 1
                self.sent_this_hour += 1
            else:
                messages_failed += 1

            # Callback de progreso
            if self.message_callback:
                self.message_callback(msg['id'], 'sent' if success else 'failed', result)

            # Actualizar en base de datos
            from database import update_message_status
            update_message_status(msg['id'], 'sent' if success else 'failed', result if not success else None)

            # Pausa anti-bloqueo
            messages_in_batch += 1

            if messages_in_batch >= RATE_LIMIT['pause_every']:
                # Pausa larga cada X mensajes
                if not self.should_stop:
                    time.sleep(RATE_LIMIT['pause_duration'])
                messages_in_batch = 0
            else:
                # Delay aleatorio entre mensajes
                if not self.should_stop:
                    time.sleep(self._get_random_delay())

        # Actualizar estadísticas de campaña
        from database import update_campaign_stats
        update_campaign_stats(campaign_id)

        self.is_sending = False

        # Callback de finalización
        if self.complete_callback and not self.should_stop:
            self.complete_callback(campaign_id, messages_sent, messages_failed)

        return {
            'sent': messages_sent,
            'failed': messages_failed,
            'total': len(messages)
        }

    def stop_sending(self):
        """Detener el envío actual"""
        self.should_stop = True

        if self.current_campaign_id:
            from database import stop_campaign
            stop_campaign(self.current_campaign_id)

    def get_status(self):
        """Obtener estado actual del sender"""
        return {
            'is_sending': self.is_sending,
            'sent_this_hour': self.sent_this_hour,
            'hour_start': self.hour_start.isoformat() if self.hour_start else None,
            'current_campaign': self.current_campaign_id
        }


# Instancia global del sender
sms_sender = SMSSender()