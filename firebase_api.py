import threading
import requests
from kivy.clock import Clock
from config import FIREBASE_DB_URL


class FirebaseClient:
    def __init__(self, base_url: str = FIREBASE_DB_URL):
        self.base_url = base_url.strip().rstrip("/")
        self.poll_inflight = False

    @property
    def enabled(self) -> bool:
        return bool(self.base_url)

    def url(self, path: str) -> str:
        clean = path.lstrip("/")
        return f"{self.base_url}/{clean}.json"

    def request(self, method: str, path: str, payload=None, on_done=None, on_error=None):
        if not self.enabled:
            return

        def worker():
            try:
                resp = requests.request(method, self.url(path), json=payload, timeout=8)
                data = resp.json() if resp.content else None
                ok = resp.ok
                Clock.schedule_once(lambda dt: self._handle_resp(ok, data, on_done, on_error), 0)
            except Exception as e:
                if on_error:
                    Clock.schedule_once(lambda dt, err=e: on_error(err), 0)

        threading.Thread(target=worker, daemon=True).start()

    def _handle_resp(self, ok: bool, data, on_done, on_error):
        if not ok:
            if on_error:
                on_error(RuntimeError("Ошибка записи в Firebase"))
            return
        if on_done:
            on_done(data)

    def fetch_root(self, on_success, on_error=None):
        if not self.enabled or self.poll_inflight:
            return
        self.poll_inflight = True

        def worker():
            try:
                resp = requests.get(self.url(""), timeout=8)
                data = resp.json() if resp.ok and resp.content else {}
                Clock.schedule_once(lambda dt: self._finish_fetch(data or {}, on_success), 0)
            except Exception as e:
                Clock.schedule_once(lambda dt, err=e: self._fail_fetch(err, on_error), 0)

        threading.Thread(target=worker, daemon=True).start()

    def _finish_fetch(self, data: dict, on_success):
        self.poll_inflight = False
        on_success(data)

    def _fail_fetch(self, err, on_error):
        self.poll_inflight = False
        if on_error:
            on_error(err)
