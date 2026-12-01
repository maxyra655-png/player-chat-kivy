import time
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.scrollview import ScrollView
from kivy.uix.label import Label
from kivy.uix.textinput import TextInput
from kivy.uix.button import Button
from config import ADMIN_PASS, MUTE_SECONDS, sanitize_key


class AdminModule:
    def __init__(self, screen):
        self.screen = screen
        self.is_admin = False
        self.muted_users = {}  # {sanitized_nick: mute_until_ts}
        self.players = {}  # {sanitized_nick: original_nick}

        self.pass_input = TextInput(
            hint_text="Пароль админа",
            multiline=False,
            write_tab=False,
            password=True,
            size_hint_x=0.45,
            font_size="14sp",
            background_color=(0.16, 0.19, 0.28, 0.95),
            foreground_color=(1, 1, 1, 1),
            hint_text_color=(0.65, 0.7, 0.8, 1),
        )
        self.toggle_btn = Button(
            text="Админ",
            size_hint_x=0.25,
            font_size="14sp",
            background_color=(0.24, 0.45, 0.85, 1),
        )
        self.toggle_btn.bind(on_press=self.toggle_admin)

        self.panel = BoxLayout(orientation="horizontal", spacing=6, size_hint_y=None, height="42dp")
        self.target_input = TextInput(
            hint_text="Ник нарушителя...",
            multiline=False,
            write_tab=False,
            font_size="14sp",
            background_color=(0.20, 0.14, 0.18, 0.95),
            foreground_color=(1, 1, 1, 1),
            hint_text_color=(0.8, 0.65, 0.7, 1),
        )
        self.mute_btn = Button(
            text="Мьют 5м",
            size_hint_x=0.32,
            font_size="14sp",
            background_color=(0.85, 0.45, 0.15, 1),
        )
        self.mute_btn.bind(on_press=self.mute_user)

        self.unmute_btn = Button(
            text="Размут",
            size_hint_x=0.28,
            font_size="14sp",
            background_color=(0.20, 0.68, 0.38, 1),
        )
        self.unmute_btn.bind(on_press=self.unmute_user)

        self.panel.add_widget(self.target_input)
        self.panel.add_widget(self.mute_btn)
        self.panel.add_widget(self.unmute_btn)

        self.players_box = BoxLayout(orientation="vertical", spacing=4, size_hint_y=None, height="88dp")
        self.players_title = Label(
            text="Игроки в чате (нажми на ник):",
            font_size="13sp",
            halign="left",
            size_hint_y=None,
            height="18dp",
            color=(1, 0.85, 0.45, 1),
        )
        self.players_title.bind(size=self.players_title.setter("text_size"))

        self.players_scroll = ScrollView(size_hint_y=None, height="64dp", do_scroll_y=False)
        self.players_list_layout = BoxLayout(
            orientation="horizontal",
            spacing=6,
            size_hint_x=None,
            size_hint_y=1,
        )
        self.players_list_layout.bind(minimum_width=self.players_list_layout.setter("width"))
        self.players_scroll.add_widget(self.players_list_layout)

        self.players_box.add_widget(self.players_title)
        self.players_box.add_widget(self.players_scroll)

    def sync_state(self, raw_players: dict, raw_mutes: dict):
        if isinstance(raw_players, dict):
            self.players = {str(k): str(v) for k, v in raw_players.items() if v}
            if self.is_admin:
                self.refresh_players_list()

        if isinstance(raw_mutes, dict):
            now = time.time()
            active = {}
            for k, until in raw_mutes.items():
                try:
                    ts = float(until)
                    if ts > now:
                        active[str(k)] = ts
                except (TypeError, ValueError):
                    pass
            self.muted_users = active

    def register_player_remote(self, nick: str):
        key = sanitize_key(nick)
        self.players[key] = nick
        self.screen.fb.request("PUT", f"players/{key}", nick)

    def refresh_players_list(self):
        self.players_list_layout.clear_widgets()
        for _, nick in self.players.items():
            rem = self.get_remaining_mute(nick)
            btn_text = f"{nick} [M:{rem}s]" if rem > 0 else nick
            btn_color = (0.85, 0.35, 0.20, 1) if rem > 0 else (0.22, 0.35, 0.55, 1)
            btn = Button(
                text=btn_text,
                size_hint_x=None,
                width="135dp",
                font_size="13sp",
                background_color=btn_color,
            )
            btn.bind(on_press=lambda inst, chosen_nick=nick: self.select_player(chosen_nick))
            self.players_list_layout.add_widget(btn)

    def select_player(self, nick: str):
        self.screen.unfocus_all()
        self.target_input.text = nick
        rem = self.get_remaining_mute(nick)
        if rem > 0:
            self.screen.set_status(f"Выбран {nick} (в муте ещё {rem} сек.)")
        else:
            self.screen.set_status(f"Выбран игрок: {nick}")

    def toggle_admin(self, instance):
        self.screen.unfocus_all()
        if not self.is_admin:
            if self.pass_input.text.strip() == ADMIN_PASS:
                self.is_admin = True
                self.toggle_btn.text = "Выйти"
                self.pass_input.text = ""
                self.screen.set_admin_panels_visible(True)
                self.refresh_players_list()
                self.screen.support.refresh_tickets_list()
                self.screen.refresh_default_status()
            else:
                self.screen.set_status("Неверный пароль")
        else:
            self.is_admin = False
            self.toggle_btn.text = "Админ"
            self.screen.set_admin_panels_visible(False)
            self.screen.refresh_default_status()

    def get_remaining_mute(self, nick: str) -> int:
        key = sanitize_key(nick)
        until = self.muted_users.get(key, 0)
        now = time.time()
        if until > now:
            return int(until - now)
        if key in self.muted_users:
            del self.muted_users[key]
        return 0

    def mute_user(self, instance):
        self.screen.unfocus_all()
        if not self.is_admin:
            self.screen.set_status("Сначала войди в админку!")
            return
        target = self.target_input.text.strip()
        if not target:
            self.screen.set_status("Укажи или выбери ник нарушителя")
            return

        key = sanitize_key(target)
        until_ts = time.time() + MUTE_SECONDS
        sys_msg = {
            "type": "system",
            "color": "ffaa00",
            "text": f"[Система] {target} замучен на 5 мин.",
            "ts": time.time(),
        }

        def after_mute(_):
            self.target_input.text = ""
            self.screen.set_status(f"Замучен: {target}")
            self.screen.fb.request("PUT", f"players/{key}", target)
            self.screen.fb.request("POST", "messages", sys_msg, on_done=lambda _: self.screen.sync_now())

        self.screen.fb.request(
            "PUT",
            f"mutes/{key}",
            until_ts,
            on_done=after_mute,
            on_error=lambda e: self.screen.set_status(f"Ошибка сети: {e}"),
        )

    def unmute_user(self, instance):
        self.screen.unfocus_all()
        if not self.is_admin:
            self.screen.set_status("Сначала войди в админку!")
            return
        target = self.target_input.text.strip()
        if not target:
            self.screen.set_status("Укажи или выбери ник для размута")
            return

        key = sanitize_key(target)
        sys_msg = {
            "type": "system",
            "color": "55ff88",
            "text": f"[Система] С {target} снят мут.",
            "ts": time.time(),
        }

        def after_unmute(_):
            self.target_input.text = ""
            self.screen.set_status(f"Размучен: {target}")
            self.screen.fb.request("POST", "messages", sys_msg, on_done=lambda _: self.screen.sync_now())

        self.screen.fb.request(
            "DELETE",
            f"mutes/{key}",
            on_done=after_unmute,
            on_error=lambda e: self.screen.set_status(f"Ошибка сети: {e}"),
        )
