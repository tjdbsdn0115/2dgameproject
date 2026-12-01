"""Four consecutive MBTI choices followed by a loadout confirmation screen."""
from game_model import ABILITIES, PAIRS
from player_guide import MODE_LABELS, HOW_TO


class SelectionMode:
    labels = ('에너지 방향', '정보 수집', '판단 방식', '생활 방식')
    card_x = (280, 728)
    card_y = 310

    def __init__(self):
        self.step = 0
        self.focus = 0
        self.input_delay = 0

    def update(self, dt):
        self.input_delay = max(0, self.input_delay-dt)

    def choose(self, view, option):
        if self.step >= 4 or self.input_delay > 0:
            return
        view.selected[self.step] = PAIRS[self.step][option]
        self.step += 1
        self.focus = 0
        self.input_delay = 0.18
        view.selection_elapsed = 0
        view.hovered_ability = None

    def back(self, view):
        if self.input_delay > 0:
            return
        if self.step == 0:
            view.change_mode('title')
            return
        self.step -= 1
        self.focus = PAIRS[self.step].index(view.selected[self.step])
        # Later choices must be made again after changing an earlier choice.
        view.selected[self.step:] = [None]*(4-self.step)
        self.input_delay = 0.18
        view.selection_elapsed = 0
        view.hovered_ability = None

    def handle_key(self, view, key):
        p = view.p
        if key in (p.SDLK_ESCAPE, p.SDLK_BACKSPACE):
            self.back(view)
        elif self.input_delay > 0:
            return True
        elif self.step == 4:
            if key == p.SDLK_TAB:
                view.expedition = 'explore' if view.expedition == 'trial' else 'trial'
            elif key in (p.SDLK_RETURN, p.SDLK_SPACE):
                view.start()
        elif key in (p.SDLK_LEFT, p.SDLK_RIGHT, p.SDLK_UP, p.SDLK_DOWN):
            self.focus = 1-self.focus
        elif key in (p.SDLK_RETURN, p.SDLK_SPACE):
            self.choose(view, self.focus)
        elif key in (p.SDLK_1, p.SDLK_2):
            self.choose(view, key-p.SDLK_1)
        elif key in tuple(ord(letter.lower()) for letter in PAIRS[self.step]):
            self.choose(view, PAIRS[self.step].index(chr(key).upper()))
        return True

    def hover(self, view, x, y):
        view.hovered_ability = None
        if self.step == 4:
            cards = [(index, letter, 64+index*292, 350)
                     for index, letter in enumerate(view.selected)]
        else:
            cards = [(self.step, letter, self.card_x[option], self.card_y)
                     for option, letter in enumerate(PAIRS[self.step])]
        for index, letter, left, top in cards:
            if left <= x <= left+272 and top <= y <= top+130:
                view.hovered_ability = (index, letter, left, top)
                if self.step < 4:
                    self.focus = PAIRS[self.step].index(letter)
                break

    def click(self, view, x, y):
        if self.input_delay > 0:
            return True
        if 64 <= x <= 336 and 690 <= y <= 750:
            self.back(view)
        elif self.step == 4:
            if 938 <= x <= 1210 and 655 <= y <= 724:
                view.start()
            elif 365 <= x <= 900 and 655 <= y <= 724:
                view.expedition = 'explore' if view.expedition == 'trial' else 'trial'
        else:
            self.hover(view, x, y)
            if view.hovered_ability:
                self.choose(view, self.focus)
        return True

    def draw(self, view):
        view.title_background.draw(640, 400, 1280, 800)
        view.rect(0, 0, 1280, 800, (7, 9, 22), 218)
        view.draw_brand(50, 8, 420, 178)
        title = '능력 선택 완성' if self.step == 4 else '능력 선택'
        view.center_text(title, 800, 68, 42, (222, 202, 153), font='engraved')
        subtitle = '네 가지 힘이 하나의 탐험가를 완성했습니다.' if self.step == 4 else f'{self.step+1} / 4  ·  {self.labels[self.step]}'
        view.center_text(subtitle, 800, 137, 21, (123, 213, 206))
        for index, pair in enumerate(PAIRS):
            x = 260+index*195
            active = index == self.step or self.step == 4
            view.stone_panel(x, 210, 175, 43, active)
            label = view.selected[index] or ' / '.join(pair)
            view.center_text(f'{index+1}  {label}', x+87, 220, 18,
                             (137, 230, 215) if view.selected[index] else (199, 189, 169))
        if self.step == 4:
            view.center_text(''.join(view.selected), 640, 276, 42, (239, 214, 160), font='sigil')
            for index, letter in enumerate(view.selected):
                x = 64+index*292
                view.draw_ability_tablet(letter, x, 350, True)
                view.center_text(f'능력 {index+1}번', x+136, 500, 18, (123, 213, 206))
                for line_index, line in enumerate(view.wrap_text(ABILITIES[letter]['description'], 250, 18)):
                    view.center_text(line, x+136, 536+line_index*25, 18)
            view.center_text('봉인 도전: 네 능력 활용 필수  /  자유 탐험: 직접 풀거나 능력으로 도움받기',
                             640, 606, 18)
            view.stone_panel(365, 655, 535, 69)
            view.center_text(f'탐험 방식: {MODE_LABELS[view.expedition]}  ·  Tab 전환', 632, 677, 21)
            view.stone_panel(938, 655, 272, 69, True)
            view.center_text('던전 입장  Enter', 1074, 675, 24, (239, 218, 172), font='engraved')
        else:
            for option, letter in enumerate(PAIRS[self.step]):
                x = self.card_x[option]
                view.draw_ability_tablet(letter, x, self.card_y, self.focus == option)
                view.center_text(f'{option+1}번 또는 {letter} 키로 선택', x+136, 462, 18, (123, 213, 206))
                for line_index, line in enumerate(view.wrap_text(ABILITIES[letter]['condition'], 275, 18)):
                    view.center_text(line, x+136, 507+line_index*25, 18)
                for line_index, line in enumerate(view.wrap_text(HOW_TO[letter], 310, 16)):
                    view.center_text(line, x+136, 553+line_index*21, 16, (203, 212, 225))
            view.center_text(''.join(letter or '·' for letter in view.selected), 640, 629,
                             30, (239, 214, 160), font='display')
        view.stone_panel(64, 690, 272, 60)
        view.center_text('타이틀로  Esc' if self.step == 0 else '이전 선택  Esc', 200, 708, 18)
        view.center_text('← → 선택 · Enter 확정 · 마우스 클릭 · F1 능력 안내 · F11 전체화면', 650, 751, 16, (158, 170, 197))
        if view.hovered_ability:
            view.draw_ability_tooltip()
        fade = max(0, 1-view.selection_elapsed/0.18)
        if fade:
            view.rect(0, 185, 1280, 485, (4, 7, 16), int(fade*160))
