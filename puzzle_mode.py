"""The shared moon/star/sun puzzle, available to every MBTI combination."""


class PuzzleMode:
    left = 360
    top = 330
    width = 160
    height = 90
    gap = 190

    def __init__(self):
        self.selected = 0

    def close(self, view):
        view.game.puzzle_open = False
        view.change_mode('play')

    def submit(self, view, index):
        self.selected = index
        view.game.submit_symbol(view.game.puzzle['symbols'][index])
        if not view.game.puzzle_open:
            view.change_mode('play')

    def hover(self, x, y):
        for index in range(3):
            left = self.left+index*self.gap
            if left <= x <= left+self.width and self.top <= y <= self.top+self.height:
                self.selected = index
                return index
        return None

    def handle_key(self, view, key):
        p = view.p
        if key == p.SDLK_ESCAPE:
            self.close(view)
        elif key == p.SDLK_BACKSPACE:
            view.game.puzzle_input.clear()
            view.game.puzzle_message = '입력을 초기화했습니다. 첫 문양부터 선택하세요.'
        elif key in (p.SDLK_LEFT, p.SDLK_a):
            self.selected = (self.selected-1) % 3
        elif key in (p.SDLK_RIGHT, p.SDLK_d):
            self.selected = (self.selected+1) % 3
        elif key in (p.SDLK_1, p.SDLK_2, p.SDLK_3):
            self.submit(view, key-p.SDLK_1)
        elif key in (p.SDLK_RETURN, p.SDLK_SPACE):
            self.submit(view, self.selected)
        return True

    def click(self, view, x, y):
        index = self.hover(x, y)
        if index is not None:
            self.submit(view, index)
        elif 500 <= x <= 780 and 618 <= y <= 670:
            self.close(view)
        return True

    def draw(self, view):
        game = view.game
        view.rect(0, 0, 1280, 800, (2, 6, 14), 205)
        view.stone_panel(210, 110, 860, 590, True)
        view.center_text('봉인의 석판', 640, 151, 30, (237, 211, 157), font='engraved')
        for index, line in enumerate(view.wrap_text(game.puzzle['clue'], 740, 21)):
            view.center_text(line, 640, 218+index*30, 21)
        if game.puzzle_hint:
            answer = ' · '.join(game.puzzle['sequence'])
            view.center_text(f'논리의 단서  {answer}', 640, 285, 18, (118, 231, 216))
        for index, symbol in enumerate(game.puzzle['symbols']):
            x = self.left+index*self.gap
            view.stone_panel(x, self.top, self.width, self.height, self.selected == index)
            view.center_text(f'{index+1}  {symbol}', x+self.width/2, self.top+23, 30,
                             (239, 214, 160), font='engraved')
        progress = ' · '.join(game.puzzle_input) or '문양을 선택하세요'
        view.center_text(progress, 640, 451, 24, (119, 228, 211), font='heading')
        for index, line in enumerate(view.wrap_text(game.puzzle_message, 740)):
            view.center_text(line, 640, 505+index*25, 18, (212, 206, 193))
        view.center_text('1~3 또는 마우스 선택    ← → / Enter 확인    Backspace 초기화',
                         640, 571, 16, (164, 177, 194))
        view.stone_panel(500, 618, 280, 52)
        view.center_text('닫기  Esc', 640, 632, 18)
