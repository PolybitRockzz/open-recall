import threading
from pathlib import Path
import time
from datetime import datetime
from PIL import ImageGrab, Image, ImageDraw
import pystray
import webbrowser
import sys
import json
import ctypes
from ctypes import wintypes

class ScreenshotThread(threading.Thread):
    def __init__(self, interval=10):
        super().__init__()
        self.interval = interval
        self._running = True
        self._paused = threading.Event()
        self._paused.clear()
        try:
            self.storage_dir = Path.cwd()
        except Exception:
            self.storage_dir = Path('.')
        # last focused executable path observed (None until first screenshot)
        self._last_exe = None

    def run(self):
        while self._running:
            if not self._paused.is_set():
                current_exe = self.get_focused_executable()
                # if no window is focused, don't take a screenshot and reset last_exe
                if current_exe is None:
                    self._last_exe = None
                else:
                    # take screenshot if this is the first one, or focused exe changed
                    if self._last_exe is None or current_exe != self._last_exe:
                        self.take_screenshot(current_exe)
                        self._last_exe = current_exe
            time.sleep(self.interval)

    def take_screenshot(self, focused_exe=None):
        # capture screenshot and record mapping to focused executable
        img = ImageGrab.grab()
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f'{timestamp}.jpeg'
        try:
            dest = self.storage_dir / filename
        except Exception:
            dest = Path(filename)
        img.save(str(dest))
        exe = focused_exe if focused_exe is not None else self.get_focused_executable()
        print(f"Screenshot saved as {dest} (focused exe: {exe})")
        # append to index.json in parent directory (appdata/.open-recall/index.json)
        try:
            index_file = (self.storage_dir.parent) / 'index.json'
            if index_file.exists():
                with index_file.open('r', encoding='utf-8') as f:
                    data = json.load(f)
                    if not isinstance(data, list):
                        data = []
            else:
                data = []
            data.append({'file': str(dest.name), 'executable': exe})
            with index_file.open('w', encoding='utf-8') as f:
                json.dump(data, f, indent=2)
        except Exception as e:
            print(f"Failed to update index.json: {e}")

    def stop(self):
        self._running = False

    def pause(self):
        self._paused.set()

    def resume(self):
        self._paused.clear()

    def is_paused(self):
        return self._paused.is_set()

    def get_focused_executable(self):
        """Return the full path to the executable owning the currently focused window on Windows.
        Returns None on failure or non-Windows platforms.
        """
        try:
            user32 = ctypes.windll.user32
            kernel32 = ctypes.windll.kernel32
            hwnd = user32.GetForegroundWindow()
            if not hwnd:
                return None
            pid = wintypes.DWORD()
            tid = user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            process_id = pid.value
            # PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
            PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
            handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, process_id)
            if not handle:
                return None
            # QueryFullProcessImageNameW
            buffer_len = wintypes.DWORD(260)
            buffer = ctypes.create_unicode_buffer(buffer_len.value)
            success = kernel32.QueryFullProcessImageNameW(handle, 0, buffer, ctypes.byref(buffer_len))
            exe = None
            if success:
                exe = buffer.value
            kernel32.CloseHandle(handle)
            return exe
        except Exception:
            return None

def create_image():
    try:
        from PIL import Image, ImageDraw
        img = Image.open('assets/logo.png')
        try:
            resample = Image.Resampling.LANCZOS
        except AttributeError:
            resample = 1
        img = img.resize((64, 64), resample)
        return img
    except Exception as e:
        print(f"Error loading tray icon: {e}")
        from PIL import Image, ImageDraw
        img = Image.new('RGB', (64, 64), color=(0, 128, 255))
        d = ImageDraw.Draw(img)
        d.rectangle([16, 16, 48, 48], fill=(255, 255, 255))
        return img

def create_tray_icon(screenshot_thread, server_url: str = "http://127.0.0.1:8000"):
    """Create and return a pystray.Icon configured for the screenshot thread.

    The caller is responsible for calling `icon.run()` (typically in a thread)
    and calling `icon.stop()` when shutdown is desired.
    """
    pause_resume_state = {'paused': False}

    def on_quit(icon, item):
        screenshot_thread.stop()
        try:
            icon.stop()
        except Exception:
            pass

    def on_recall(icon, item):
        try:
            webbrowser.open_new_tab(server_url)
        except Exception as e:
            print(f"Failed to open browser to {server_url}: {e}")

    def on_pause_resume(icon, item):
        if screenshot_thread.is_paused():
            screenshot_thread.resume()
            pause_resume_state['paused'] = False
        else:
            screenshot_thread.pause()
            pause_resume_state['paused'] = True
        try:
            icon.update_menu()
        except Exception:
            pass

    def pause_resume_text(item=None):
        return "Resume" if screenshot_thread.is_paused() else "Pause"

    class DynamicMenu(pystray.Menu):
        def __init__(self):
            super().__init__(
                pystray.MenuItem("Recall", on_recall),
                pystray.MenuItem(pause_resume_text, on_pause_resume),
                pystray.MenuItem("Quit", on_quit)
            )

        def __call__(self, icon):
            return [
                pystray.MenuItem("Recall", on_recall),
                pystray.MenuItem(pause_resume_text, on_pause_resume),
                pystray.MenuItem("Quit", on_quit)
            ]

    icon = pystray.Icon(
        "ScreenshotThread",
        create_image(),
        "Screenshot Thread",
        menu=DynamicMenu()
    )
    return icon
