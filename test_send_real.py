#!/usr/bin/env python3
"""
Script de prueba para enviar un SMS real y verificar el envío.
USO: python test_send_real.py <numero> <mensaje>

Ejemplo:
    python test_send_real.py +34612345678 "Mensaje de prueba"
"""
import subprocess
import time
import re
import sys

ADB_PATH = r'C:\platform-tools\adb.exe'

def run_adb(cmd, timeout=30):
    """Ejecutar comando ADB"""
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

def get_last_sms_id():
    """Obtener ID del último SMS"""
    stdout, _, _ = run_adb('content query --uri content://sms/sent --projection _id --sort "date DESC LIMIT 1"')
    match = re.search(r'_id=(\d+)', stdout)
    return int(match.group(1)) if match else None

def get_last_sms_details():
    """Obtener detalles del último SMS"""
    stdout, _, _ = run_adb('content query --uri content://sms/sent --projection _id:address:body:date --sort "date DESC LIMIT 1"')
    return stdout.strip()

def wake_and_unlock():
    """Despertar y desbloquear pantalla"""
    run_adb('input keyevent 26')  # POWER
    time.sleep(0.5)
    run_adb('input keyevent 82')  # UNLOCK
    time.sleep(0.5)
    run_adb('input swipe 500 1500 500 500')
    time.sleep(1)

def get_screen_size():
    """Obtener tamaño de pantalla"""
    stdout, _, _ = run_adb('wm size')
    if 'Physical size:' in stdout:
        size_str = stdout.split('Physical size: ')[1].strip()
        try:
            width, height = map(int, size_str.split('x'))
            return width, height
        except:
            pass
    return 1080, 2400

def find_send_button(xml_dump):
    """Buscar botón enviar"""
    patterns = [
        (r'resource-id="[^"]*[Ss]end[^"]*"[^>]*bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', 'send'),
        (r'resource-id="[^"]*Compose:Draft:Send[^"]*"[^>]*bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', 'Compose:Draft:Send'),
        (r'content-desc="[^"]*[Ee]nviar[^"]*"[^>]*bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', 'enviar'),
    ]

    for pattern, desc in patterns:
        match = re.search(pattern, xml_dump)
        if match:
            groups = match.groups()
            x1, y1, x2, y2 = int(groups[0]), int(groups[1]), int(groups[2]), int(groups[3])
            return (x1 + x2) // 2, (y1 + y2) // 2
    return None, None

def send_sms_real(phone_number, message):
    """Enviar SMS real con verificación"""
    print(f"\n{'='*60}")
    print(f"ENVIO DE SMS REAL")
    print(f"{'='*60}")
    print(f"Numero: {phone_number}")
    print(f"Mensaje: {message}")

    # 1. Verificar conexion
    print("\n[1] Verificando conexion ADB...")
    result = subprocess.run([ADB_PATH, 'devices'], capture_output=True, text=True)
    print(result.stdout)

    # 2. Despertar pantalla
    print("\n[2] Despertando pantalla...")
    wake_and_unlock()

    # 3. Obtener ID antes
    print("\n[3] Obteniendo ID del ultimo SMS antes del envio...")
    sms_id_before = get_last_sms_id()
    print(f"    ID antes: {sms_id_before}")

    # 4. Ir a Home
    print("\n[4] Yendo a Home...")
    run_adb('input keyevent 3')
    time.sleep(1)

    # 5. Abrir app SMS
    print("\n[5] Abriendo app de SMS...")
    escaped_message = message.replace('"', '\\"').replace("'", "\\'")
    run_adb(f'am start -a android.intent.action.SENDTO -d sms:{phone_number} --es sms_body "{escaped_message}"')
    time.sleep(3)

    # 6. Obtener UI dump
    print("\n[6] Analizando UI...")
    run_adb('rm /sdcard/uidump_test.xml', timeout=5)
    run_adb('uiautomator dump /sdcard/uidump_test.xml', timeout=15)
    stdout, _, _ = run_adb('cat /sdcard/uidump_test.xml', timeout=10)

    # Guardar dump
    with open('uidump_test.xml', 'w', encoding='utf-8') as f:
        f.write(stdout)

    # 7. Buscar boton enviar
    print("\n[7] Buscando boton enviar...")
    send_x, send_y = find_send_button(stdout)

    # 8. Obtener tamaño pantalla
    width, height = get_screen_size()
    print(f"    Pantalla: {width}x{height}")

    # 9. Presionar boton
    if send_x and send_y:
        print(f"\n[8] Presionando boton enviar en ({send_x}, {send_y})...")
        run_adb(f'input tap {send_x} {send_y}')
        time.sleep(0.5)
    else:
        print("\n[8] Boton no encontrado, intentando coordenadas heuristicas...")
        tap_x = int(width * 0.90)
        for ratio_y in [0.85, 0.90, 0.58]:
            tap_y = int(height * ratio_y)
            print(f"    Tap en ({tap_x}, {tap_y})")
            run_adb(f'input tap {tap_x} {tap_y}')
            time.sleep(0.3)

    # 10. Intentar con keyevents
    print("\n[9] Intentando con keyevents...")
    run_adb('input keyevent 66')
    time.sleep(0.3)
    run_adb('input keyevent 22')
    time.sleep(0.3)
    run_adb('input keyevent 66')
    time.sleep(0.3)

    # 11. Volver a Home
    print("\n[10] Volviendo a Home...")
    run_adb('input keyevent 3')

    # 12. Verificar envio
    print("\n[11] Verificando envio en content provider...")
    print("    Esperando hasta 15 segundos...")

    start_time = time.time()
    success = False

    while time.time() - start_time < 15:
        sms_id_after = get_last_sms_id()

        if sms_id_after and sms_id_before and sms_id_after > sms_id_before:
            # Verificar que es al numero correcto
            details = get_last_sms_details()
            if phone_number in details or phone_number.replace('+', '') in details:
                print(f"\n{'='*60}")
                print(f"EXITO: SMS enviado correctamente!")
                print(f"ID antes: {sms_id_before} -> ID despues: {sms_id_after}")
                print(f"Detalles: {details}")
                print(f"{'='*60}")
                success = True
                break

        time.sleep(1)
        print(".", end="", flush=True)

    if not success:
        print(f"\n{'='*60}")
        print(f"FALLO: No se pudo verificar el envio")
        print(f"ID antes: {sms_id_before}, ID despues: {get_last_sms_id()}")
        print(f"{'='*60}")

    return success

def main():
    if len(sys.argv) < 3:
        print("USO: python test_send_real.py <numero> <mensaje>")
        print("\nEjemplo:")
        print('    python test_send_real.py +34612345678 "Mensaje de prueba"')
        sys.exit(1)

    phone_number = sys.argv[1]
    message = sys.argv[2]

    send_sms_real(phone_number, message)

if __name__ == "__main__":
    main()