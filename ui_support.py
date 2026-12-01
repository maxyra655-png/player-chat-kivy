import time
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.scrollview import ScrollView
from kivy.uix.label import Label
from kivy.uix.button import Button


class SupportModule:
    def __init__(self, screen):
        self.screen = screen
        self.tickets = []
        self.selected_ticket_id = None

        self.box = BoxLayout(orientation="vertical", spacing=4, size_hint_y=None, height="106dp")
        self.title = Label(
            text="Тикеты поддержки (нажми на тикет, введи ответ внизу):",
            font_size="13sp",
            halign="left",
            size_hint_y=None,
            height="18dp",
            color=(0.55, 0.90, 1, 1),
        )
        self.title.bind(size=self.title.setter("text_size"))

        self.tickets_scroll = ScrollView(size_hint_y=None, height="44dp", do_scroll_y=False)
        self.tickets_list_layout = BoxLayout(
            orientation="horizontal",
            spacing=6,
            size_hint_x=None,
            size_hint_y=1,
        )
        self.tickets_list_layout.bind(minimum_width=self.tickets_list_layout.setter("width"))
        self.tickets_scroll.add_widget(self.tickets_list_layout)

        actions = BoxLayout(orientation="horizontal", spacing=6, size_hint_y=None, height="36dp")
        self.reply_btn = Button(
            text="Ответить на тикет",
            font_size="13sp",
            background_color=(0.20, 0.58, 0.85, 1),
        )
        self.reply_btn.bind(on_press=self.reply_ticket)

        self.close_btn = Button(
            text="Закрыть тикет",
            size_hint_x=0.42,
            font_size="13sp",
            background_color=(0.55, 0.25, 0.35, 1),
        )
        self.close_btn.bind(on_press=self.close_ticket)

        actions.add_widget(self.reply_btn)
        actions.add_widget(self.close_btn)

        self.box.add_widget(self.title)
        self.box.add_widget(self.tickets_scroll)
        self.box.add_widget(actions)

    def sync_tickets(self, raw_tickets: dict):
        parsed = []
        if isinstance(raw_tickets, dict):
            for fb_key, val in raw_tickets.items():
                if isinstance(val, dict):
                    item = dict(val)
                    item["_fb_key"] = str(fb_key)
                    parsed.append(item)
        parsed.sort(key=lambda x: x.get("id", 0))
        self.tickets = parsed
        if self.screen.admin.is_admin:
            self.refresh_tickets_list()

    def refresh_tickets_list(self):
        self.tickets_list_layout.clear_widgets()
        for t in self.tickets:
            if t.get("status") == "CLOSED":
                continue
            tid = t.get("id")
            is_selected = tid == self.selected_ticket_id
            btn_color = (0.25, 0.72, 0.55, 1) if is_selected else (0.35, 0.25, 0.55, 1)
            btn = Button(
                text=f"#{tid} {t.get('nick', 'Player')}",
                size_hint_x=None,
                width="120dp",
                font_size="13sp",
                background_color=btn_color,
            )
            btn.bind(on_press=lambda inst, chosen_id=tid: self.select_ticket(chosen_id))
            self.tickets_list_layout.add_widget(btn)

    def select_ticket(self, ticket_id):
        self.screen.unfocus_all()
        self.selected_ticket_id = ticket_id
        for t in self.tickets:
            if t.get("id") == ticket_id:
                self.screen.set_status(f"Тикет #{t.get('id')} от {t.get('nick')}: {t.get('text')}")
                break
        self.refresh_tickets_list()

    def create_ticket(self):
        self.screen.unfocus_all()
        nick = self.screen.get_nick()
        question = self.screen.chat.msg_input.text.strip()
        if not question:
            self.screen.set_status("Напиши вопрос в поле и нажми «Саппорт»")
            return

        rem = self.screen.admin.get_remaining_mute(nick)
        if rem > 0:
            self.screen.set_status(f"В муте нельзя слать тикеты ({rem} сек.)")
            return

        self.screen.admin.register_player_remote(nick)
        next_id = max((int(t.get("id", 0)) for t in self.tickets), default=0) + 1
        now = time.time()

        ticket_payload = {
            "id": next_id,
            "nick": nick,
            "text": question,
            "status": "OPEN",
            "reply": None,
            "ts": now,
        }
        msg_payload = {
            "type": "ticket",
            "ticket_id": next_id,
            "nick": nick,
            "text": question,
            "ts": now,
        }

        def after_create(_):
            self.screen.chat.msg_input.text = ""
            self.selected_ticket_id = next_id
            self.screen.set_status(f"Тикет #{next_id} отправлен в поддержку")
            self.screen.fb.request("POST", "messages", msg_payload, on_done=lambda _: self.screen.sync_now())

        self.screen.fb.request(
            "POST",
            "tickets",
            ticket_payload,
            on_done=after_create,
            on_error=lambda e: self.screen.set_status(f"Ошибка сети: {e}"),
        )

    def reply_ticket(self, instance):
        self.screen.unfocus_all()
        if not self.screen.admin.is_admin:
            self.screen.set_status("Нужен режим админа")
            return
        reply_text = self.screen.chat.msg_input.text.strip()
        if not reply_text:
            self.screen.set_status("Введи текст ответа в нижнем поле")
            return

        target = next(
            (t for t in self.tickets if t.get("id") == self.selected_ticket_id and t.get("status") != "CLOSED"),
            None,
        )
        if not target or not target.get("_fb_key"):
            self.screen.set_status("Выбери активный тикет")
            return

        admin_nick = self.screen.get_nick() if self.screen.nick_input.text.strip() else "Support"
        fb_key = target["_fb_key"]
        tid = target.get("id")
        target_nick = target.get("nick", "Player")

        reply_msg = {
            "type": "ticket_reply",
            "ticket_id": tid,
            "target_nick": target_nick,
            "nick": admin_nick,
            "text": reply_text,
            "ts": time.time(),
        }

        def after_patch(_):
            self.screen.chat.msg_input.text = ""
            self.screen.set_status(f"Ответ отправлен по тикету #{tid}")
            self.screen.fb.request("POST", "messages", reply_msg, on_done=lambda _: self.screen.sync_now())

        self.screen.fb.request(
            "PATCH",
            f"tickets/{fb_key}",
            {"reply": reply_text, "status": "ANSWERED"},
            on_done=after_patch,
            on_error=lambda e: self.screen.set_status(f"Ошибка сети: {e}"),
        )

    def close_ticket(self, instance):
        self.screen.unfocus_all()
        if not self.screen.admin.is_admin:
            self.screen.set_status("Нужен режим админа")
            return

        target = next(
            (t for t in self.tickets if t.get("id") == self.selected_ticket_id and t.get("status") != "CLOSED"),
            None,
        )
        if not target or not target.get("_fb_key"):
            self.screen.set_status("Нет выбранного активного тикета")
            return

        fb_key = target["_fb_key"]
        tid = target.get("id")
        sys_msg = {
            "type": "system",
            "color": "bbbbbb",
            "text": f"[Система] Тикет #{tid} закрыт.",
            "ts": time.time(),
        }

        def after_close(_):
            self.screen.set_status(f"Тикет #{tid} закрыт")
            self.screen.fb.request("POST", "messages", sys_msg, on_done=lambda _: self.screen.sync_now())

        self.screen.fb.request(
            "PATCH",
            f"tickets/{fb_key}",
            {"status": "CLOSED"},
            on_done=after_close,
            on_error=lambda e: self.screen.set_status(f"Ошибка сети: {e}"),
        )
