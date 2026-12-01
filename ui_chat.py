import time
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.scrollview import ScrollView
from kivy.uix.label import Label
from kivy.uix.textinput import TextInput
from kivy.uix.button import Button

HEADER_LINE = "Чат запущен. Вопросы в поддержку — по кнопке «Саппорт».\n"


class ChatModule:
    def __init__(self, screen):
        self.screen = screen

        self.scroll = ScrollView(size_hint=(1, 1))
        self.messages_label = Label(
            text=HEADER_LINE,
            font_size="15sp",
            halign="left",
            valign="top",
            size_hint_y=None,
            markup=True,
            color=(0.95, 0.97, 1, 1),
        )
        self.messages_label.bind(
            width=lambda instance, value: setattr(instance, "text_size", (value, None)),
            texture_size=lambda instance, value: setattr(instance, "height", value[1] + 20),
        )
        self.scroll.add_widget(self.messages_label)

        self.bottom_bar = BoxLayout(orientation="horizontal", spacing=5, size_hint_y=None, height="46dp")
        self.msg_input = TextInput(
            hint_text="Сообщение или вопрос...",
            multiline=False,
            write_tab=False,
            font_size="14sp",
            background_color=(0.16, 0.19, 0.28, 0.95),
            foreground_color=(1, 1, 1, 1),
            hint_text_color=(0.65, 0.7, 0.8, 1),
        )
        self.send_btn = Button(
            text="Чат",
            size_hint_x=None,
            width="64dp",
            font_size="14sp",
            background_color=(0.22, 0.62, 0.92, 1),
        )
        self.send_btn.bind(on_press=self.send_message)

        self.support_btn = Button(
            text="Саппорт",
            size_hint_x=None,
            width="86dp",
            font_size="13sp",
            background_color=(0.68, 0.35, 0.85, 1),
        )
        self.support_btn.bind(on_press=lambda inst: self.screen.support.create_ticket())

        self.bottom_bar.add_widget(self.msg_input)
        self.bottom_bar.add_widget(self.send_btn)
        self.bottom_bar.add_widget(self.support_btn)

    def render_messages(self, raw_msgs: dict):
        lines = []
        if isinstance(raw_msgs, dict):
            sorted_msgs = sorted(
                (v for v in raw_msgs.values() if isinstance(v, dict)),
                key=lambda m: m.get("ts", 0),
            )
            for m in sorted_msgs:
                m_type = m.get("type", "chat")
                nick = m.get("nick", "Player")
                text = m.get("text", "")
                if m_type == "system":
                    color = m.get("color", "ffaa00")
                    lines.append(f"[color={color}]{text}[/color]\n")
                elif m_type == "ticket":
                    tid = m.get("ticket_id", "?")
                    lines.append(f"[color=cc88ff][Саппорт #{tid}] [b]{nick}:[/b] {text}[/color]\n")
                elif m_type == "ticket_reply":
                    tid = m.get("ticket_id", "?")
                    target_nick = m.get("target_nick", "Player")
                    lines.append(
                        f"[color=66e0ff][Ответ на #{tid} для {target_nick}] [b]{nick}:[/b] {text}[/color]\n"
                    )
                else:
                    prefix = "[ADM] " if m.get("is_admin") else ""
                    lines.append(f"[b]{prefix}{nick}:[/b] {text}\n")

        self.messages_label.text = HEADER_LINE + "".join(lines)

    def send_message(self, instance):
        self.screen.unfocus_all()
        nick = self.screen.get_nick()
        text = self.msg_input.text.strip()
        if not text:
            return

        rem = self.screen.admin.get_remaining_mute(nick)
        if rem > 0:
            self.screen.set_status(f"Ты в муте! Осталось {rem} сек.")
            return

        self.screen.admin.register_player_remote(nick)
        payload = {
            "type": "chat",
            "nick": nick,
            "text": text,
            "is_admin": self.screen.admin.is_admin,
            "ts": time.time(),
        }

        def after_send(_):
            self.msg_input.text = ""
            self.screen.refresh_default_status()
            self.screen.sync_now()

        self.screen.fb.request(
            "POST",
            "messages",
            payload,
            on_done=after_send,
            on_error=lambda e: self.screen.set_status(f"Ошибка сети: {e}"),
        )
