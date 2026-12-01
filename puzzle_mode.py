"""Mouse and keyboard UI for three different stone challenges."""
from stone_puzzles import TITLES


class PuzzleMode:
    def __init__(self, symbol_count=6, game=None):
        self.selected = 0
        self.kind = game.puzzle['kind'] if game else 'order'
        self.count = 16 if self.kind == 'path' else (len(game.puzzle['symbols']) if game else symbol_count)
        self.width = 62 if self.kind == 'path' else 135
        self.height = 62 if self.kind == 'path' else 64
        self.gap = 68 if self.kind == 'path' else 145
        self.left = 507 if self.kind == 'path' else (1280-(self.count*self.gap-10))/2
        self.top = 205 if self.kind == 'path' else 415
        if self.kind == 'path':
            self.selected = game.puzzle['start']

    def cell_position(self, index):
        if self.kind == 'path':
            row, col = divmod(index, 4)
            return self.left+col*self.gap, self.top+row*self.gap
        return self.left+index*self.gap, self.top

    def close(self, view):
        view.game.puzzle_open = False
        view.change_mode('play')

    def submit(self, view, index):
        self.selected = index
        if self.kind == 'path':
            view.game.connect_rune(index)
        else:
            view.game.submit_symbol(view.game.puzzle['symbols'][index])

    def confirm(self, view):
        if view.game.check_puzzle():
            view.change_mode('play')

    def hover(self, x, y):
        for index in range(self.count):
            left, top = self.cell_position(index)
            if left <= x <= left+self.width and top <= y <= top+self.height:
                self.selected = index
                return index
        return None

    def handle_key(self, view, key):
        p, game = view.p, view.game
        if key == p.SDLK_ESCAPE:
            self.close(view)
        elif key == p.SDLK_h:
            game.puzzle_help()
        elif key == p.SDLK_r:
            if self.kind == 'path' and game.puzzle_lock == 0:
                game.rune_path.clear()
                self.selected = game.puzzle['start']
                game.puzzle_assist_text = ''
                game.puzzle_message = '시작 칸부터 다시 연결하세요.'
            else:
                game.replay_memory()
        elif key == p.SDLK_BACKSPACE and game.puzzle_lock == 0 and game.memory_remaining == 0:
            if self.kind == 'path':
                if game.rune_path:
                    game.rune_path.pop()
                game.puzzle_assist_text = ''
            elif game.puzzle_input:
                game.puzzle_input.pop()
            game.puzzle_message = '입력을 되돌렸습니다. 규칙에 맞게 다시 조합하세요.'
        elif key in (p.SDLK_LEFT, p.SDLK_a):
            self.selected = (self.selected-1) % self.count
        elif key in (p.SDLK_RIGHT, p.SDLK_d):
            self.selected = (self.selected+1) % self.count
        elif self.kind == 'path' and key in (p.SDLK_UP, p.SDLK_DOWN):
            self.selected = (self.selected+(-4 if key == p.SDLK_UP else 4)) % 16
        elif self.kind != 'path' and p.SDLK_1 <= key < p.SDLK_1+self.count:
            self.submit(view, key-p.SDLK_1)
        elif key == p.SDLK_SPACE:
            self.submit(view, self.selected)
        elif key == p.SDLK_RETURN:
            self.confirm(view)
        return True

    def click(self, view, x, y):
        index = self.hover(x, y)
        if index is not None:
            self.submit(view, index)
        elif 655 <= y <= 707:
            if 170 <= x <= 430:
                view.game.puzzle_help()
            elif 510 <= x <= 770:
                self.confirm(view)
            elif 850 <= x <= 1110:
                self.close(view)
        elif 850 <= x <= 1060 and 250 <= y <= 302:
            if self.kind == 'memory':
                view.game.replay_memory()
            elif self.kind == 'path':
                self.handle_key(view, view.p.SDLK_r)
        return True

    def draw(self, view):
        game = view.game
        view.rect(0, 0, 1280, 800, (2, 6, 14), 205)
        view.stone_panel(140, 68, 1000, 668, True)
        view.center_text(TITLES[self.kind], 640, 98, 30, (237, 211, 157), font='engraved')
        instructions = {
            'order': '여섯 문양을 한 번씩 사용하여 다섯 조건을 모두 만족하는 순서를 찾으세요.',
            'path': '시작부터 끝까지 모든 칸을 한 번씩 연결하세요. 룬1 → 룬2 순서로 지나야 합니다.',
            'memory': '차례로 나타나는 여덟 문양을 기억한 뒤 같은 순서로 입력하세요. 문양은 반복됩니다.',
        }
        view.center_text(instructions[self.kind], 640, 154, 18)
        if self.kind == 'path':
            view.center_text('상하좌우로만 이동 · 막히면 한 칸 되돌리기 · 잘못 눌러도 초기화되지 않습니다',
                             640, 182, 16, (180, 190, 205))
            view.stone_panel(850, 250, 210, 52)
            view.center_text('처음부터  R', 955, 265, 18)
            for a, b in zip(game.rune_path, game.rune_path[1:]):
                ax, ay = self.cell_position(a)
                bx, by = self.cell_position(b)
                if ay == by:
                    view.rect(min(ax, bx)+31, ay+29, abs(ax-bx), 5, (104, 225, 206))
                else:
                    view.rect(ax+29, min(ay, by)+31, 5, abs(ay-by), (104, 225, 206))
        if self.kind == 'order':
            for index, line in enumerate(game.puzzle_clues):
                view.center_text(f'{index+1}. {line}', 640, 194+index*27, 18)
            if game.attuned[2]:
                view.center_text(game.puzzle_logic_hint, 640, 345, 18, (118, 231, 216))
        elif self.kind == 'memory':
            view.stone_panel(360, 225, 440, 130, True)
            symbol = game.memory_symbol
            label = symbol or ('·' if game.memory_remaining > 0 else '순서를 입력하세요')
            view.center_text(label, 580, 265, 42 if symbol else 24,
                             (239, 214, 160), font='engraved')
            view.stone_panel(850, 250, 210, 52)
            view.center_text('다시 보기  R', 955, 265, 18)
            view.center_text('다시 보는 시간도 탐험 기록에 포함됩니다.', 640, 370, 16, (180, 190, 205))
        for index in range(self.count):
            x, y = self.cell_position(index)
            view.stone_panel(x, y, self.width, self.height, self.selected == index)
            if self.kind == 'path':
                used = index in game.rune_path
                current = bool(game.rune_path) and index == game.rune_path[-1]
                color = (36, 115, 104) if used else (22, 31, 45)
                if current:
                    color = (153, 112, 49)
                view.rect(x+5, y+5, 52, 52, color)
                view.center_text(str(index+1), x+31, y+6, 18, (235, 224, 197))
                roles = {game.puzzle['start']: '시작', game.puzzle['end']: '끝',
                         game.puzzle['waypoints'][0]: '룬1', game.puzzle['waypoints'][1]: '룬2'}
                label = roles.get(index, '●' if used else '·')
                view.center_text(label, x+31, y+33, 16, (119, 228, 211))
            else:
                symbol = game.puzzle['symbols'][index]
                used = self.kind == 'order' and symbol in game.puzzle_input
                view.center_text(f'{index+1} {symbol}', x+self.width/2, y+17, 24,
                                 (139, 151, 164) if used else (239, 214, 160), font='engraved')
        if self.kind == 'path':
            progress = f'연결한 칸 {len(game.rune_path)} / 16  ·  시작 → 룬1 → 룬2 → 끝'
        else:
            progress = ' · '.join(game.puzzle_input) or '아직 입력한 문양이 없습니다'
        view.center_text(progress, 640, 490, 21, (119, 228, 211))
        message = game.trial_hint if not game.puzzle_ready else game.puzzle_message
        for index, line in enumerate(view.wrap_text(message, 880, 18)[:2]):
            view.center_text(line, 640, 530+index*24, 18, (212, 206, 193))
        if game.puzzle_assist_text:
            view.center_text(game.puzzle_assist_text, 640, 582, 18, (118, 231, 216))
        status = (f'재시도까지 {game.puzzle_lock:.1f}초' if game.puzzle_lock > 0 else
                  f'실패한 제출 {game.puzzle_mistakes}회  ·  능력 단서 {game.puzzle_assists}회 남음')
        view.center_text(status, 640, 610, 16, (222, 167, 124))
        controls = ('클릭 연결   방향키 + Space 선택   Backspace 한 칸 취소   R 다시 시작   Enter 제출'
                    if self.kind == 'path' else
                    f'1~{self.count} / 클릭 입력   방향키 + Space 선택   Backspace 취소   Enter 제출')
        view.center_text(controls,
                         640, 633, 16, (164, 177, 194))
        for x, label in ((170, '능력 단서  H'), (510, '봉인 해제 시도  Enter'), (850, '돌아가기  Esc')):
            view.stone_panel(x, 655, 260, 52, x == 510 and game.puzzle_lock == 0)
            view.center_text(label, x+130, 670, 18)
