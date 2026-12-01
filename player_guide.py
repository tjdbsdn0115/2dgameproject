"""In-game teaching, contextual ability instructions and a paused field guide."""
from itertools import product

from game_model import PAIRS
from stone_puzzles import TITLES


MODE_LABELS = {'trial': '봉인 도전', 'explore': '자유 탐험'}
HOW_TO = {
    'E': '기록관 가까이 가서 1번을 누르세요. 추가 단서와 첫 봉인을 얻습니다.',
    'I': '시작 방 오른쪽 메아리 곁에서 1번을 누르세요. 첫 봉인을 찾고 주변 함정도 감지합니다.',
    'S': '2번을 누르면 숨은 열쇠와 함정이 드러납니다. 열쇠는 발견한 뒤 계속 보입니다.',
    'N': '2번을 누르고 목표 방향을 따라가세요. 동쪽 방의 열쇠 근처에서 다시 쓰면 열쇠를 찾습니다.',
    'T': '석판 곁에서 3번을 누른 뒤 Space로 조사하세요. 퍼즐 안에서 H로 도움을 한 번 받습니다.',
    'F': '출발 전 기록관 곁에서 3번을 누르세요. 치료 보상으로 퍼즐 도움과 회복 지원을 얻습니다.',
    'J': '열쇠를 얻은 뒤 마지막 가시 앞에서 4번을 누르고 건너세요. 함정이 3초간 멈춥니다.',
    'P': '열쇠를 얻은 뒤 마지막 가시가 내려갈 때 4번을 누르고 건너세요. 빨라지지만 무적은 아닙니다.',
}
PUZZLE_LESSONS = {
    'order': ('문양의 서약', '문양을 한 번씩 사용해 다섯 조건을 모두 맞추세요.',
              '고정된 위치 → 바로 옆 관계 → 앞뒤 관계 순으로 풀어보세요.',
              '1~6 / 클릭 입력 · Backspace 취소 · Enter 제출', 'H: 네 번째 문양을 알려줍니다.'),
    'path': ('룬을 잇는 길', '시작 → 룬1 → 룬2 → 끝 순서로 모든 16칸을 한 번씩 이으세요.',
             '상하좌우로만 연결합니다. 막히면 마지막 칸부터 되돌리세요.',
             '클릭 / 방향키+Space · Backspace 취소 · R 처음부터 · Enter 제출', 'H: 끝까지 연결 가능한 다음 칸을 알려줍니다.'),
    'memory': ('메아리의 기억', '차례로 보이는 여덟 문양을 기억하고 재생이 끝나면 입력하세요.',
               '같은 문양이 다시 나옵니다. 앞뒤 네 개씩 나누어 기억해 보세요.',
               '1~5 / 클릭 입력 · R 다시 보기 · Backspace 취소 · Enter 제출', 'H: 첫 두 문양을 기록하고 한 번 느리게 재생합니다.'),
}



class PlayerGuide:
    tabs = ('여정 안내', '석판 공략', '조작 방법', '기록 비교')

    def __init__(self):
        self.page = 0
        self.record_kind = 'order'
        self.record_mode = 'trial'

    def handle_key(self, view, key):
        p = view.p
        if key in (p.SDLK_ESCAPE, p.SDLK_F1, p.SDLK_RETURN):
            view.close_guide()
        elif self.page == 3 and key == p.SDLK_m:
            self.record_mode = 'explore' if self.record_mode == 'trial' else 'trial'
        elif self.page == 3 and p.SDLK_1 <= key <= p.SDLK_3:
            self.record_kind = ('order', 'path', 'memory')[key-p.SDLK_1]
        elif key in (p.SDLK_RIGHT, p.SDLK_TAB):
            self.page = (self.page+1) % len(self.tabs)
        elif key == p.SDLK_LEFT:
            self.page = (self.page-1) % len(self.tabs)
        return True

    def click(self, view, x, y):
        if self.page == 3 and 210 <= y <= 244:
            for index, kind in enumerate(('order', 'path', 'memory')):
                if 165+index*260 <= x <= 405+index*260:
                    self.record_kind = kind
        elif self.page == 3 and 850 <= x <= 1115 and 166 <= y <= 202:
            self.record_mode = 'explore' if self.record_mode == 'trial' else 'trial'
        elif 105 <= y <= 145:
            for index in range(len(self.tabs)):
                if 120+index*260 <= x <= 370+index*260:
                    self.page = index
        elif 495 <= x <= 785 and 696 <= y <= 742:
            view.close_guide()
        return True

    def paragraph(self, view, text, y, color=(223, 225, 229), width=920, size=18):
        for line in view.wrap_text(text, width, size):
            view.text(line, 165, y, size, color)
            y += 27
        return y

    def draw(self, view):
        view.rect(0, 0, 1280, 800, (3, 7, 16), 225)
        view.stone_panel(100, 35, 1080, 730, True)
        view.center_text('탐험가의 안내서', 640, 52, 30, (237, 211, 157), font='engraved')
        for index, label in enumerate(self.tabs):
            x = 120+index*260
            view.stone_panel(x, 105, 250, 40, self.page == index)
            view.center_text(label, x+125, 115, 18)
        game = view.game
        letters = game.mbti if game is not None else (''.join(view.selected) if all(view.selected) else 'INTJ')
        if self.page == 0:
            mode = game.expedition if game else view.expedition
            view.text(MODE_LABELS[mode]+' · '+('내 네 능력으로 네 봉인 깨우기' if mode == 'trial' else '직접 풀거나 능력으로 더 안전하게 탐험하기'),
                      165, 178, 24, (119, 228, 211))
            steps = [HOW_TO[letters[0]], HOW_TO[letters[2]],
                     '중앙 석판에서 무작위 시험 하나를 풀어 동쪽 문을 여세요.',
                     HOW_TO[letters[1]], '열쇠 곁에서 Space로 획득합니다. '+HOW_TO[letters[3]],
                     '북동쪽 포털 곁에서 Space를 누르면 탈출합니다. 체력이 0이면 실패합니다.']
            if mode == 'explore':
                steps = ['기록관 가까이에서 Space로 기본 단서를 듣습니다.',
                         '가시와 화염이 멈춘 틈에 건넙니다. 원하는 능력으로 탐색과 통과를 도와도 됩니다.',
                         '중앙 석판에서 시험을 직접 풉니다. T/F를 쓰면 H 도움도 받을 수 있습니다.',
                         '동쪽 방 남쪽에서 열쇠를 찾고 Space로 획득합니다.',
                         '출구 앞 가시의 안전한 틈을 기다려 건너거나 J/P로 더 쉽게 통과합니다.',
                         '열쇠를 가진 채 북동쪽 포털에서 Space로 탈출합니다. 네 봉인은 필수가 아닙니다.']
            y = 228
            for index, text in enumerate(steps):
                y = self.paragraph(view, f'{index+1}. {text}', y)+14
            note = ('자유 탐험에서는 봉인 준비가 필요 없습니다. 열쇠와 퍼즐을 직접 찾아 해결할 수 있습니다.'
                    if mode == 'explore' else '◆는 완료한 봉인, ◇는 아직 남은 봉인입니다. 상단에 다음 목표가 표시됩니다.')
            self.paragraph(view, note, 600, (236, 202, 139))
        elif self.page == 1:
            y = 165
            for kind, lesson in PUZZLE_LESSONS.items():
                current = game is not None and game.puzzle['kind'] == kind
                view.stone_panel(145, y, 990, 148, current)
                view.text(lesson[0]+(' · 이번 시험' if current else ''), 165, y+10, 24, (239, 214, 160), font='engraved')
                for index, line in enumerate(lesson[1:]):
                    view.text(line, 165, y+47+index*23, 16)
                y += 161
            view.text('H 도움은 T/F 준비 후 시험당 한 번입니다. 창을 닫아도 입력·재생·도움 횟수는 유지됩니다.',
                      165, 653, 16, (119, 228, 211))
        elif self.page == 2:
            rows = [('WASD / 방향키', '이동 · 벽과 닫힌 문은 통과할 수 없습니다.'),
                    ('Space', '기록관 대화·회복 / 석판 조사 / 열쇠 획득 / 포털 열기'),
                    ('1 · 2 · 3 · 4', '내 능력 사용. 가까이 가야 하는 능력은 위치부터 확인하세요.'),
                    ('F1', '지금 보는 안내서. 읽는 동안 모든 시간이 멈춥니다.'),
                    ('P / Esc', '탐험 일시정지. 퍼즐에서 Esc는 퍼즐을 닫습니다.'),
                    ('Enter / Esc', '중앙 메시지 닫기. 오른쪽 아래 초가 끝나면 자동으로 닫힙니다.'),
                    ('F11 / Alt+Enter', '전체화면 전환. 창 모드로 돌아오면 화면을 최대화합니다.'),
                    ('R', '탐험에서 유형 재선택. 퍼즐에서는 다시 보기 또는 경로 재시작.')]
            for index, (key, text) in enumerate(rows):
                y = 183+index*56
                view.text(key, 165, y, 18, (119, 228, 211))
                view.text(text, 385, y, 16)
            self.paragraph(view, 'NPC·능력 알림과 일시정지·안내서에서는 기록 시간이 멈춥니다. 퍼즐 풀이와 기억 재생 시간은 기록에 포함됩니다.',
                           647, (236, 202, 139), size=16)
        else:
            mode = self.record_mode
            view.text(MODE_LABELS[mode]+' · 유형별 최고 탈출 기록', 165, 169, 24, (119, 228, 211))
            view.stone_panel(850, 166, 265, 36)
            view.center_text('탐험 방식 전환  M', 982, 175, 16)
            for index, kind in enumerate(('order', 'path', 'memory')):
                x = 165+index*260
                view.stone_panel(x, 210, 240, 34, kind == self.record_kind)
                view.center_text(f'{index+1}  {TITLES[kind]}', x+120, 218, 16)
            for index, letters_tuple in enumerate(product(*PAIRS)):
                mbti = ''.join(letters_tuple)
                col, row = divmod(index, 8)
                x, y = 165+col*490, 259+row*43
                matching = [r for r in view.records if r['cleared'] and r['mbti'] == mbti and
                            r['expedition'] == mode and r['puzzle_kind'] == self.record_kind]
                best = min(matching, key=lambda r: r['time']) if matching else None
                line = f"{mbti}    {best['time']:.2f}초 · 피격 {best['hits']}회" if best else f'{mbti}    아직 기록이 없습니다'
                view.text(line, x, y, 18)
            view.text(f'보관 중인 탐험 {len(view.records)}회 · 최근 500회까지 저장', 165, 624, 16, (169, 190, 209))
            view.text('퍼즐별 비교 기준과 최근 기록은 탐험 결과 화면에서도 확인할 수 있습니다.', 165, 650, 16)
        view.stone_panel(495, 696, 290, 46, True)
        view.center_text('돌아가기  F1 / Enter / Esc', 640, 708, 18)


class PauseMenu:
    labels = ('탐험 계속', '사용법 안내', '같은 유형 재도전', '타이틀로')

    def __init__(self):
        self.selected = 0

    def activate(self, view):
        if self.selected == 0:
            view.resume()
        elif self.selected == 1:
            view.open_guide(0)
        elif self.selected == 2:
            view.retry()
        else:
            view.game = None
            view.change_mode('title')

    def handle_key(self, view, key):
        p = view.p
        if key in (p.SDLK_ESCAPE, p.SDLK_p):
            view.resume()
        elif key in (p.SDLK_UP, p.SDLK_DOWN):
            self.selected = (self.selected+(-1 if key == p.SDLK_UP else 1)) % 4
        elif key in (p.SDLK_RETURN, p.SDLK_SPACE):
            self.activate(view)
        return True

    def click(self, view, x, y):
        for index in range(4):
            if 440 <= x <= 840 and 290+index*70 <= y <= 346+index*70:
                self.selected = index
                self.activate(view)
                break
        return True

    def draw(self, view):
        view.rect(0, 0, 1280, 800, (3, 7, 16), 215)
        view.stone_panel(340, 170, 600, 470, True)
        view.center_text('탐험 일시정지', 640, 205, 30, (239, 214, 160), font='engraved')
        view.center_text('이동·함정·능력·탐험 시간이 모두 멈춰 있습니다.', 640, 253, 18)
        for index, label in enumerate(self.labels):
            y = 290+index*70
            view.stone_panel(440, y, 400, 56, self.selected == index)
            view.center_text(label, 640, y+16, 21)
