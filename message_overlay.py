"""Timed central messages. The view pauses gameplay while this panel is visible."""


class MessageOverlay:
    def __init__(self):
        self.remaining = 0.0
        self.duration = 0.0
        self.message = ''
        self.title = ''

    @property
    def visible(self):
        return self.remaining > 0

    def show(self, message, title='던전의 전언'):
        self.message = message
        self.title = title
        self.duration = max(4.0, min(6.0, len(message)/18))
        self.remaining = self.duration

    def close(self):
        self.remaining = 0.0

    def update(self, dt):
        self.remaining = max(0.0, self.remaining-dt)

    def dismiss(self):
        # Ignore the repeated input that opened the message.
        if self.duration-self.remaining >= 0.35:
            self.close()

    def click(self, x, y):
        if 495 <= x <= 785 and 522 <= y <= 564:
            self.dismiss()

    def draw(self, view):
        view.rect(0, 0, 1280, 800, (2, 5, 13), 185)
        view.stone_panel(200, 218, 880, 370, True)
        view.center_text(self.title, 640, 248, 30, (239, 214, 160), font='engraved')
        view.center_text('잠시 쉬어가세요 · 탐험 시간이 멈춰 있습니다', 640, 303, 18, (119, 228, 211))
        # Prefer word boundaries so a short Korean ending is not left alone.
        lines, line = [], ''
        for word in self.message.split():
            candidate = f'{line} {word}' if line else word
            if line and len(view.wrap_text(candidate, 760, 21)) > 1:
                lines.extend(view.wrap_text(line, 760, 21))
                line = word
            else:
                line = candidate
        if line:
            lines.extend(view.wrap_text(line, 760, 21))
        top = 385-(len(lines)-1)*16
        for index, line in enumerate(lines):
            view.center_text(line, 640, top+index*32, 21)
        view.center_text(f'{self.remaining:.1f}초', 1010, 541, 18, (184, 190, 201))
        view.stone_panel(495, 522, 290, 42)
        view.center_text('계속하기  Enter / Esc', 640, 531, 18)
