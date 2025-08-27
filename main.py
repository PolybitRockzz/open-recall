import threading
import time
from screenshot_thread import ScreenshotThread, create_tray_icon
from server import start_server_in_thread

if __name__ == "__main__":
    import os
    from pathlib import Path
    appdata = os.environ.get('APPDATA')
    if appdata:
        base = Path(appdata)
    else:
        base = Path.home()
    storage_dir = base / '.open-recall' / 'snaps'
    storage_dir.mkdir(parents=True, exist_ok=True)

    screenshot_thread = ScreenshotThread(interval=10)
    setattr(screenshot_thread, "storage_dir", storage_dir)
    screenshot_thread.start()

    server_thread = start_server_in_thread()

    icon = create_tray_icon(screenshot_thread, server_url="http://127.0.0.1:8000")
    tray_thread = threading.Thread(target=icon.run, daemon=True)
    tray_thread.start()

    print("Screenshot thread and tray icon started. Press Ctrl+C to exit.")
    try:
        while tray_thread.is_alive():
            time.sleep(0.2)
    except KeyboardInterrupt:
        print("Exiting...")
    finally:
        try:
            icon.stop()
        except Exception:
            pass
        screenshot_thread.stop()
        tray_thread.join()
        screenshot_thread.join()
        exit(0)
