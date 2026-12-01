import os
from kivy.app import App
from kivy.clock import Clock
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.label import Label
from kivy.uix.textinput import TextInput
from kivy.uix.image import Image
from kivy.graphics import Color, Rectangle

from config import BG_IMAGE_FILE, POLL_INTERVAL
from firebase_api import FirebaseClient
from ui_chat import ChatModule
from ui_admin import AdminModule
from ui_support import SupportModule


class MainScreen(BoxLayout):
    def __init__(self, **kwargs):
        super().__init__(orientation="vertical", padding=12, spacing=8, **kwargs)

        with self.canvas.before:
            Color(0.08, 0.10, 0.16, 0.92)
            self.bg_rect = Rectangle(pos=self.pos, size=self.size)
        self.bind(pos=self._update_bg_rect, size=self._update_bg_rect)

        self.fb = FirebaseClient()
        self.chat = ChatModule(self)
        self.admin = AdminModule(self)
        self.support = SupportModule(self)

        mode_hint = "FIREBASE" if self.fb.enabled else "OFFLINE"
        self.header = Label(
            text=f"Чат игроков [{mode_hint}]",
            font_size="18sp",
            size_hint_y=None,
            height="34dp",
            color=(1, 1, 1, 1),
        )

        top_bar = BoxLayout(orientation="horizontal", spacing=6, size_hint_y=None, height="42dp")
        self.nick_input = TextInput(
            hint_text="Твой ник...",
            multiline=False,
            write_tab=False,
            font_size="15sp",
            background_color=(0.16, 0.19, 0.28, 0.95),
            foreground_color=(1, 1, 1, 1),
            hint_text_color=(0.65, 0.7, 0.8, 1),
        )
        top_bar.add_widget(self.nick_input)
        top_bar.add_widget(self.admin.pass_input)
        top_bar.add_widget(self.admin.toggle_btn)

        self.status_label = Label(
            text="Режим: Игрок",
            font_size="13sp",
            size_hint_y=None,
            height="24dp",
            color=(0.8, 0.88, 1, 1),
        )

        self.add_widget(self.header)
        self.add_widget(top_bar)
        self.add_widget(self.status_label)
        self.add_widget(self.chat.scroll)
        self.add_widget(self.chat.bottom_bar)

        if self.fb.enabled:
            self.sync_now()
            Clock.schedule_interval(lambda dt: self.sync_now(), POLL_INTERVAL)

    def get_nick(self) -> str:
        return self.nick_input.text.strip() or "Player"

    def set_status(self, text: str):
        self.status_label.text = text

    def refresh_default_status(self):
        self.set_status("Режим: Администратор" if self.admin.is_admin else "Режим: Игрок")

    def unfocus_all(self):
        self.nick_input.focus = False
        self.admin.pass_input.focus = False
        self.admin.target_input.focus = False
        self.chat.msg_input.focus = False

    def _update_bg_rect(self, instance, value):
        self.bg_rect.pos = instance.pos
        self.bg_rect.size = instance.size

    def set_admin_panels_visible(self, visible: bool):
        boxes = (self.support.box, self.admin.players_box, self.admin.panel)
        if visible:
            idx = self.children.index(self.status_label) + 1
            for offset, box in enumerate(boxes):
                if box.parent is None:
                    self.add_widget(box, index=idx + offset)
        else:
            for box in boxes:
                if box.parent is not None:
                    self.remove_widget(box)

    def sync_now(self):
        self.fb.fetch_root(
            on_success=self._apply_root_state,
            on_error=lambda err: self.set_status(f"Нет связи с базой: {err}"),
        )

    def _apply_root_state(self, root_data: dict):
        self.admin.sync_state(root_data.get("players") or {}, root_data.get("mutes") or {})
        self.support.sync_tickets(root_data.get("tickets") or {})
        self.chat.render_messages(root_data.get("messages") or {})


class ModeratedChatApp(App):
    def build(self):
        root = FloatLayout()

        if os.path.exists(BG_IMAGE_FILE):
            bg_img = Image(
                source=BG_IMAGE_FILE,
                allow_stretch=True,
                keep_ratio=False,
                size_hint=(1, 1),
                pos_hint={"x": 0, "y": 0},
            )
            root.add_widget(bg_img)

        root.add_widget(MainScreen())
        return root


if __name__ == "__main__":
    ModeratedChatApp().run()
