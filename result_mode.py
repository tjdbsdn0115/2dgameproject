"""Run results, same-type retry and session record comparisons."""
from player_guide import MODE_LABELS


class ResultMode:
    def handle_key(self, view, key):
        p = view.p
        if key == p.SDLK_RETURN:
            view.retry()
        elif key == p.SDLK_r:
            view.game = None
            view.change_mode('selection')
        elif key == p.SDLK_ESCAPE:
            view.game = None
            view.change_mode('title')
        return True

    def click(self, view, x, y):
        if 285 <= x <= 620 and 600 <= y <= 662:
            view.retry()
        elif 660 <= x <= 995 and 600 <= y <= 662:
            view.game = None
            view.change_mode('selection')
        return True

    def draw(self, view):
        game = view.game
        result = game.result
        view.rect(0, 0, 1280, 800, (2, 6, 14), 215)
        view.stone_panel(210, 110, 860, 600, True)
        title = '던전 탈출 성공' if game.cleared else '탐험 실패'
        color = (239, 214, 160) if game.cleared else (236, 142, 151)
        view.center_text(title, 640, 151, 42, color, font='engraved')
        view.center_text(f"{result['mbti']}    {result['time']:.2f}초", 640, 231, 30)
        view.center_text(MODE_LABELS[game.expedition]+' · '+result['puzzle_title'], 640, 274, 16, (119, 228, 211))
        view.center_text(f"피격 {result['hits']}회", 490, 306, 24)
        view.center_text(f"누적 피해 {result['damage']}", 790, 306, 24)
        if game.balanced:
            used = sum(count > 0 for count in result['ability_uses'].values())
            view.center_text(f'활용한 능력 {used}/4  ·  깨어난 봉인 {sum(result["attuned"])}/4',
                             640, 337, 16, (119, 228, 211))
        clears = [record for record in view.records if record['cleared'] and
                  record['expedition'] == game.expedition and record['puzzle_kind'] == game.puzzle['kind']]
        matching = [record['time'] for record in clears if record['mbti'] == game.mbti]
        best = f'{min(matching):.2f}초' if matching else '첫 탈출에 도전하세요'
        view.center_text(f'{game.mbti} 최고 기록  {best}', 640, 365, 21, (117, 225, 211))
        view.center_text('같은 방식·퍼즐의 최근 탈출 기록', 640, 414, 18, (220, 200, 159))
        if clears:
            for index, record in enumerate(reversed(clears[-3:])):
                line = f"{record['mbti']}    {record['time']:.2f}초    피격 {record['hits']}회    피해 {record['damage']}"
                view.center_text(line, 640, 449+index*32, 18, (201, 207, 217))
        else:
            view.center_text('가시가 내려간 틈을 기다리거나 기록관에게 회복을 받으세요.',
                             640, 459, 18, (201, 207, 217))
        view.center_text('이번 기록은 실행 중에만 보관됩니다.' if view.save_error else '탐험 기록을 보관했습니다. F1 → 기록 비교에서 확인하세요.',
                         640, 558, 16, (169, 180, 197))
        view.stone_panel(285, 600, 335, 62, True)
        view.stone_panel(660, 600, 335, 62)
        view.center_text('같은 유형 재도전', 452, 619, 21, (239, 214, 160), font='heading')
        view.center_text('능력 다시 선택', 827, 619, 21, font='heading')
        view.center_text('Enter 재도전    R 유형 선택    Esc 타이틀', 640, 675, 16, (169, 180, 197))
