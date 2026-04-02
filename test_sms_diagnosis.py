#!/usr/bin/env python3
"""
Script de diagnóstico para probar envío de SMS vía ADB
y verificar si realmente se envían.
"""
import subprocess
import time
import re

ADB_PATH = r'C:\platform-tools\adb.exe'

def run_adb(cmd, timeout=10):
    """Ejecutar comando ADB y retornar resultado"""
    try:
        result = subprocess.run(
            [ADB_PATH, 'shell', cmd],
            capture_output=True,
            text=True,
            timeout=timeout
        )
        return result.stdout, result.stderr, result.returncode
    except subprocess.TimeoutExpired:
        return "", "Timeout", -1
    except Exception as e:
        return "", str(e), -1

def wake_screen():
    """Despertar pantalla"""
    print("    Despertando pantalla...")
    run_adb('input keyevent 26')  # POWER
    time.sleep(0.5)
    run_adb('input keyevent 82')  # UNLOCK
    time.sleep(0.5)
    # Swipe up para desbloquear (si tiene PIN/pattern)
    run_adb('input swipe 500 1500 500 500')
    time.sleep(1)

def get_last_sms_id():
    """Obtener el ID del último SMS en el content provider"""
    stdout, _, _ = run_adb(
        'content query --uri content://sms/sent --projection _id --sort "date DESC LIMIT 1"'
    )
    match = re.search(r'_id=(\d+)', stdout)
    return int(match.group(1)) if match else None

def get_last_sms_details():
    """Obtener detalles del último SMS enviado"""
    stdout, _, _ = run_adb(
        'content query --uri content://sms/sent --projection _id:address:body:date --sort "date DESC LIMIT 1"'
    )
    return stdout.strip()

def get_screen_size():
    """Obtener tamaño de pantalla"""
    stdout, _, _ = run_adb('wm size')
    if 'Physical size:' in stdout:
        size_str = stdout.split('Physical size: ')[1].strip()
        width, height = map(int, size_str.split('x'))
        return width, height
    return 1080, 2400  # Default

def get_ui_dump():
    """Obtener dump de la UI actual"""
    # Limpiar dump anterior
    run_adb('rm /sdcard/uidump.xml', timeout=5)
    # Crear nuevo dump
    run_adb('uiautomator dump /sdcard/uidump.xml', timeout=15)
    # Leer dump
    stdout, _, _ = run_adb('cat /sdcard/uidump.xml', timeout=10)
    return stdout

def find_send_button(xml_dump):
    """Buscar botón de envío en el dump de UI"""
    # Patrones comunes para botón enviar (sin flags globales en medio)
    patterns = [
        # content-desc con enviar/send
        (r'content-desc="[^"]*[Ee]nviar[^"]*"[^>]*bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', 'content-desc enviar'),
        (r'content-desc="[^"]*[Ss]end[^"]*"[^>]*bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', 'content-desc send'),
        # text con enviar/send
        (r'text="[^"]*[Ee]nviar[^"]*"[^>]*bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', 'text enviar'),
        (r'text="[^"]*[Ss]end[^"]*"[^>]*bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', 'text send'),
        # resource-id con send
        (r'resource-id="[^"]*[Ss]end[^"]*"[^>]*bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', 'resource-id send'),
    ]

    for pattern, desc in patterns:
        match = re.search(pattern, xml_dump)
        if match:
            groups = match.groups()
            x1, y1, x2, y2 = int(groups[0]), int(groups[1]), int(groups[2]), int(groups[3])
            center_x = (x1 + x2) // 2
            center_y = (y1 + y2) // 2
            print(f"    Encontrado por {desc}: ({center_x}, {center_y})")
            return center_x, center_y

    return None, None

def find_edit_text(xml_dump):
    """Buscar campo de texto para escribir el mensaje"""
    # Buscar EditText con hint o resource-id relacionado con mensaje
    patterns = [
        (r'class="android.widget.EditText"[^>]*bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', 'EditText'),
    ]

    for pattern, desc in patterns:
        matches = list(re.finditer(pattern, xml_dump))
        if matches:
            # Tomar el último EditText (normalmente el campo de mensaje)
            match = matches[-1]
            groups = match.groups()
            x1, y1, x2, y2 = int(groups[0]), int(groups[1]), int(groups[2]), int(groups[3])
            center_x = (x1 + x2) // 2
            center_y = (y1 + y2) // 2
            print(f"    Campo de texto encontrado en: ({center_x}, {center_y})")
            return center_x, center_y

    return None, None

def test_send_sms_ui(phone_number, message):
    """
    Probar envío de SMS usando automatización UI
    Retorna (success, message, sms_id_before, sms_id_after)
    """
    print(f"\n{'='*60}")
    print(f"DIAGNÓSTICO DE ENVÍO SMS")
    print(f"{'='*60}")
    print(f"Destinatario: {phone_number}")
    print(f"Mensaje: {message}")

    # 0. Despertar pantalla
    print("\n[0] Despertando y desbloqueando pantalla...")
    wake_screen()

    # 1. Obtener ID del último SMS ANTES del intento
    print("\n[1] Verificando último SMS antes del envío...")
    sms_id_before = get_last_sms_id()
    print(f"    Último SMS ID antes: {sms_id_before}")

    # 2. Obtener tamaño de pantalla
    print("\n[2] Obteniendo tamaño de pantalla...")
    width, height = get_screen_size()
    print(f"    Resolución: {width}x{height}")

    # 3. Ir a Home primero
    print("\n[3] Yendo a Home...")
    run_adb('input keyevent 3')  # HOME
    time.sleep(1)

    # 4. Abrir app de SMS con el intent
    print("\n[4] Abriendo app de SMS...")
    escaped_message = message.replace('"', '\\"').replace("'", "\\'")
    cmd = f'am start -a android.intent.action.SENDTO -d sms:{phone_number} --es sms_body "{escaped_message}"'
    stdout, stderr, retcode = run_adb(cmd)
    print(f"    Resultado: {stdout.strip()}")

    if retcode != 0:
        print(f"    Error: {stderr}")

    # 5. Esperar a que la app se abra
    print("\n[5] Esperando que la app cargue (3s)...")
    time.sleep(3)

    # 6. Obtener dump de UI para analizar
    print("\n[6] Analizando UI...")
    xml_dump = get_ui_dump()

    # Guardar dump para análisis
    with open('C:/Users/artur/Claude-Workspace/holidays-envios/uidump_debug.xml', 'w', encoding='utf-8') as f:
        f.write(xml_dump)
    print(f"    UI dump guardado en: uidump_debug.xml")

    # Verificar que estamos en la app correcta
    if 'messaging' in xml_dump.lower() or 'message' in xml_dump.lower() or 'sms' in xml_dump.lower():
        print("    App de SMS detectada en UI")
    else:
        print("    ADVERTENCIA: No se detectó app de SMS en UI")
        print("    La pantalla puede estar bloqueada o la app no se abrió")

    # 7. Buscar botón enviar
    print("\n[7] Buscando botón enviar...")
    send_x, send_y = find_send_button(xml_dump)

    # 8. Intentar enviar
    if send_x and send_y:
        print(f"\n[8] Presionando botón enviar en ({send_x}, {send_y})...")
        run_adb(f'input tap {send_x} {send_y}')
        time.sleep(0.5)
    else:
        print("    Botón enviar NO encontrado con patrones habituales")
        print("\n[8] Intentando con coordenadas heuristicas...")

        # Heuristicas para encontrar botón enviar
        tap_x = int(width * 0.90)

        # Intentar varias posiciones Y
        for ratio_y in [0.85, 0.90, 0.58, 0.75]:
            tap_y = int(height * ratio_y)
            print(f"    Tap en ({tap_x}, {tap_y}) - ratio {ratio_y}")
            run_adb(f'input tap {tap_x} {tap_y}')
            time.sleep(0.3)

    # 9. Intentar con keyevents
    print("\n[9] Intentando con keyevents...")
    run_adb('input keyevent 66')  # ENTER
    time.sleep(0.3)
    run_adb('input keyevent 22')  # Flecha derecha
    time.sleep(0.3)
    run_adb('input keyevent 66')  # ENTER
    time.sleep(0.3)

    # 10. Esperar para que se procese el envío
    print("\n[10] Esperando 5 segundos para que se procese el envío...")
    time.sleep(5)

    # 11. Verificar si se registró nuevo SMS
    print("\n[11] Verificando si se registró nuevo SMS...")
    sms_id_after = get_last_sms_id()
    print(f"    Último SMS ID después: {sms_id_after}")

    # 12. Mostrar último SMS
    print("\n[12] Detalles del último SMS en content provider:")
    last_sms = get_last_sms_details()
    print(f"    {last_sms}")

    # 13. Volver a Home
    print("\n[13] Regresando a Home...")
    run_adb('input keyevent 3')

    # Determinar éxito
    success = sms_id_after is not None and sms_id_before is not None and sms_id_after > sms_id_before

    print(f"\n{'='*60}")
    if success:
        print(f"✓ ÉXITO: Se detectó nuevo SMS (ID {sms_id_before} -> {sms_id_after})")
    else:
        print(f"✗ FALLO: No se detectó nuevo SMS en content provider")
        print(f"  ID antes: {sms_id_before}, ID después: {sms_id_after}")
    print(f"{'='*60}\n")

    return success, sms_id_before, sms_id_after

def main():
    """Función principal de diagnóstico"""
    print("\n" + "="*60)
    print("DIAGNÓSTICO DE ENVÍO SMS VÍA ADB")
    print("="*60)

    # Verificar conexión ADB
    print("\n[0] Verificando conexión ADB...")
    result = subprocess.run(
        [ADB_PATH, 'devices'],
        capture_output=True,
        text=True
    )
    print(result.stdout)

    # Ejecutar prueba
    # IMPORTANTE: Cambiar este número por uno real para probar
    test_send_sms_ui("+34666666666", "Test de diagnostico desde ADB")

if __name__ == "__main__":
    main()