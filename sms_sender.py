# Módulo de envío SMS vía ADB - Holidays Envios
# CORREGIDO: Verificación real de envío mediante content provider
import subprocess
import time
import random
import re
from datetime import datetime
from config import RATE_LIMIT, ADB_CHECK_TIMEOUT

class SMSSender:
    def __init__(self):
        self.is_sending = False
        self.should_stop = False
        self.sent_this_hour = 0
        self.hour_start = datetime.now()
        self.current_campaign_id = None
        self.message_callback = None
        self.complete_callback = None
        self._adb_path = r'C:\platform-tools\adb.exe'
        self.refresh_adb_path()

    def refresh_adb_path(self):
        """Cargar ADB_PATH desde la base de datos"""
        try:
            from database import get_setting
            path = get_setting('adb_path')
            if path:
                self._adb_path = path
        except:
            pass

    @property
    def adb_path(self):
        return self._adb_path

    def check_adb_connection(self):
        """Verificar si hay un dispositivo Android conectado vía ADB"""
        try:
            result = subprocess.run(
                [self.adb_path, 'devices'],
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
                [self.adb_path, 'devices'],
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

    def _run_adb(self, cmd, timeout=30):
        """Ejecutar comando ADB y retornar stdout, stderr, returncode"""
        try:
            result = subprocess.run(
                [self.adb_path, 'shell', cmd],
                capture_output=True,
                text=True,
                timeout=timeout
            )
            return result.stdout, result.stderr, result.returncode
        except subprocess.TimeoutExpired:
            return "", "Timeout", -1
        except Exception as e:
            return "", str(e), -1

    def _get_last_sms_id(self):
        """Obtener el ID del último SMS en el content provider de enviados"""
        stdout, _, _ = self._run_adb(
            'content query --uri content://sms/sent --projection _id --sort "date DESC LIMIT 1"'
        )
        match = re.search(r'_id=(\d+)', stdout)
        return int(match.group(1)) if match else None

    def _get_last_sms_details(self):
        """Obtener detalles del último SMS enviado"""
        stdout, _, _ = self._run_adb(
            'content query --uri content://sms/sent --projection _id:address:body:date --sort "date DESC LIMIT 1"'
        )
        return stdout.strip()

    def _verify_sms_sent(self, phone_number, expected_id_before, timeout=10):
        """
        Verificar si un SMS se envió realmente consultando el content provider.

        Args:
            phone_number: Número de teléfono destino
            expected_id_before: ID del último SMS antes del intento de envío
            timeout: Segundos máximos a esperar para verificar

        Returns:
            (success, message)
        """
        start_time = time.time()

        while time.time() - start_time < timeout:
            current_id = self._get_last_sms_id()

            # Si hay un nuevo SMS con ID mayor
            if current_id and expected_id_before and current_id > expected_id_before:
                # Verificar que el SMS es al número correcto
                details = self._get_last_sms_details()
                if phone_number in details or phone_number.replace('+', '') in details:
                    return True, f"SMS enviado correctamente (ID {current_id})"
                else:
                    # Hay un nuevo SMS pero no es nuestro - esperar más
                    pass

            time.sleep(1)

        # Timeout sin verificar envío
        return False, "No se pudo verificar el envío en el content provider"

    def _get_screen_size(self):
        """Obtener tamaño de pantalla del dispositivo"""
        stdout, _, _ = self._run_adb('wm size')
        if 'Physical size:' in stdout:
            size_str = stdout.split('Physical size: ')[1].strip()
            try:
                width, height = map(int, size_str.split('x'))
                return width, height
            except:
                pass
        return 1080, 2400  # Default

    def _wake_and_unlock(self):
        """Despertar y desbloquear pantalla"""
        self._run_adb('input keyevent 26')  # POWER
        time.sleep(0.5)
        self._run_adb('input keyevent 82')  # UNLOCK
        time.sleep(0.5)
        # Swipe up para desbloquear (si tiene PIN/pattern)
        self._run_adb('input swipe 500 1500 500 500')
        time.sleep(1)

    def _find_send_button_coords(self, xml_dump):
        """Buscar coordenadas del botón enviar en el dump de UI"""
        # Patrones para encontrar el botón enviar
        patterns = [
            # Resource-id con "send"
            (r'resource-id="[^"]*[Ss]end[^"]*"[^>]*bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', 'resource-id send'),
            # Resource-id con "Compose:Draft:Send" (Google Messages)
            (r'resource-id="[^"]*Compose:Draft:Send[^"]*"[^>]*bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', 'Compose:Draft:Send'),
            # Content-desc con "enviar" o "send"
            (r'content-desc="[^"]*[Ee]nviar[^"]*"[^>]*bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', 'content-desc enviar'),
            (r'content-desc="[^"]*[Ss]end[^"]*"[^>]*bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', 'content-desc send'),
        ]

        for pattern, desc in patterns:
            match = re.search(pattern, xml_dump)
            if match:
                groups = match.groups()
                x1, y1, x2, y2 = int(groups[0]), int(groups[1]), int(groups[2]), int(groups[3])
                center_x = (x1 + x2) // 2
                center_y = (y1 + y2) // 2
                return center_x, center_y

        return None, None

    def send_sms(self, phone_number, message):
        """
        Enviar un SMS vía ADB - Método principal con verificación real.

        Returns:
            (success, message)
        """
        # 1. Obtener ID del último SMS antes del intento
        sms_id_before = self._get_last_sms_id()

        try:
            # 2. Escapar comillas en el mensaje
            escaped_message = message.replace('"', '\\"').replace("'", "\\'")

            # 3. Intentar con service call isms (método directo)
            # Firma típica: sendTextForSubscriber(int subId, String callingPkg, String destinationAddress, String scAddress, String text, ...)
            cmd = f'service call isms 7 i32 0 s16 "com.android.mms.service" s16 "{phone_number}" s16 "null" s16 "{escaped_message}" s16 "null" s16 "null"'
            stdout, stderr, returncode = self._run_adb(cmd, timeout=30)

            # 4. Verificar en content provider si se envió
            success, msg = self._verify_sms_sent(phone_number, sms_id_before, timeout=5)

            if success:
                return True, "Enviado correctamente (verificado en content provider)"

        except Exception as e:
            pass

        # 5. Si service call falló, intentar método alternativo
        return self.send_sms_alternative(phone_number, message)

    def send_sms_alternative(self, phone_number, message):
        """
        Método alternativo: Abre la app de SMS y usa automatización UI.
        Con verificación real del envío.

        Returns:
            (success, message)
        """
        # 1. Obtener ID del último SMS antes del intento
        sms_id_before = self._get_last_sms_id()

        try:
            # 2. Despertar pantalla si está dormida
            self._wake_and_unlock()

            # 3. Ir a Home primero
            self._run_adb('input keyevent 3')
            time.sleep(1)

            # 4. Escapar mensaje
            escaped_message = message.replace('"', '\\"').replace("'", "\\'")

            # 5. Abrir app de SMS con el intent
            cmd = f'am start -a android.intent.action.SENDTO -d sms:{phone_number} --es sms_body "{escaped_message}"'
            stdout, stderr, returncode = self._run_adb(cmd, timeout=10)

            if returncode != 0:
                return False, f"Error al abrir app SMS: {stderr}"

            # 6. Esperar que la app cargue
            time.sleep(3)

            # 7. Obtener tamaño de pantalla
            width, height = self._get_screen_size()

            # 8. Obtener dump de UI
            self._run_adb('rm /sdcard/uidump_temp.xml', timeout=5)
            self._run_adb('uiautomator dump /sdcard/uidump_temp.xml', timeout=15)
            stdout, _, _ = self._run_adb('cat /sdcard/uidump_temp.xml', timeout=10)

            # 9. Buscar botón enviar
            send_x, send_y = self._find_send_button_coords(stdout)

            # 10. Presionar botón enviar
            if send_x and send_y:
                self._run_adb(f'input tap {send_x} {send_y}', timeout=5)
                time.sleep(0.5)
            else:
                # Intentar coordenadas heuristicas
                tap_x = int(width * 0.90)
                # Intentar varias posiciones Y
                for ratio_y in [0.85, 0.90, 0.58]:
                    tap_y = int(height * ratio_y)
                    self._run_adb(f'input tap {tap_x} {tap_y}', timeout=5)
                    time.sleep(0.3)

            # 11. Intentar con keyevents también
            self._run_adb('input keyevent 66', timeout=5)  # ENTER
            time.sleep(0.3)
            self._run_adb('input keyevent 22', timeout=5)  # Flecha derecha
            time.sleep(0.3)
            self._run_adb('input keyevent 66', timeout=5)  # ENTER
            time.sleep(0.3)

            # 12. Volver a Home
            self._run_adb('input keyevent 3', timeout=5)

            # 13. VERIFICACIÓN REAL: Esperar y verificar en content provider
            success, msg = self._verify_sms_sent(phone_number, sms_id_before, timeout=15)

            if success:
                return True, msg
            else:
                return False, f"No se verificó envío: {msg}"

        except Exception as e:
            return False, f"Error en método alternativo: {str(e)}"

    def _send_with_retry(self, phone_number, message, max_retries=2):
        """Enviar SMS con reintentos y verificación real"""
        last_error = ""

        for attempt in range(max_retries):
            # Intentar método principal primero
            success, result = self.send_sms(phone_number, message)

            if success:
                return True, result

            last_error = result

            # Pausa antes de reintentar
            if attempt < max_retries - 1:
                time.sleep(2)

        return False, last_error

    def send_campaign(self, campaign_id, messages, message_callback=None, complete_callback=None):
        """Enviar una campaña completa de SMS con reintento final de fallidos"""
        from database import get_all_settings
        db_settings = get_all_settings()
        
        self.is_sending = True
        self.should_stop = False
        self.current_campaign_id = campaign_id
        self.message_callback = message_callback
        self.complete_callback = complete_callback
        self.sent_this_hour = 0
        self.hour_start = datetime.now()

        # Configuración dinámica
        max_per_hour = int(db_settings.get('max_per_hour', 50))
        min_delay = float(db_settings.get('min_delay', 2))
        max_delay = float(db_settings.get('max_delay', 5))
        pause_every = int(db_settings.get('pause_every', 20))
        pause_duration = int(db_settings.get('pause_duration', 300))

        messages_sent = 0
        messages_failed = 0
        messages_in_batch = 0
        failed_queue = []

        # Primera pasada
        for msg in messages:
            if self.should_stop:
                break

            # Límite horario
            if self.sent_this_hour >= max_per_hour:
                print("Límite horario alcanzado, esperando...")
                time.sleep(60)
                continue

            success, result = self._send_with_retry(msg['phone'], msg['body'])

            if success:
                messages_sent += 1
                self.sent_this_hour += 1
            else:
                failed_queue.append(msg)
                messages_failed += 1

            if self.message_callback:
                self.message_callback(msg['id'], 'sent' if success else 'failed', result)

            from database import update_message_status
            update_message_status(msg['id'], 'sent' if success else 'failed', result if not success else None)

            if not self.should_stop:
                # Pausa por batch
                messages_in_batch += 1
                if messages_in_batch >= pause_every:
                    time.sleep(pause_duration)
                    messages_in_batch = 0
                else:
                    delay = random.uniform(min_delay, max_delay)
                    time.sleep(delay)

        # Segunda pasada: Reintento de fallidos al final
        if failed_queue and not self.should_stop:
            print("Iniciando reintentos...")
            time.sleep(5)
            for msg in failed_queue:
                if self.should_stop: break
                
                success, result = self.send_sms_alternative(msg['phone'], msg['body'])
                if success:
                    messages_sent += 1
                    messages_failed -= 1
                
                if self.message_callback:
                    self.message_callback(msg['id'], 'sent' if success else 'failed', f"REINTENTO: {result}")
                
                from database import update_message_status
                update_message_status(msg['id'], 'sent' if success else 'failed', result if not success else None)
                
                time.sleep(random.uniform(min_delay, max_delay))

        from database import update_campaign_stats
        update_campaign_stats(campaign_id)

        self.is_sending = False

        if self.complete_callback and not self.should_stop:
            self.complete_callback(campaign_id, messages_sent, messages_failed)

        return {
            'sent': messages_sent,
            'failed': messages_failed,
            'total': len(messages)
        }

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