"""Week-five integration: basic routes, pause/help, restart and persistent history."""
import copy
import itertools
import json
import math
import os
from pathlib import Path

from game_model import Game, MAP, PAIRS, ROOT
from records_store import RecordsStore, clean_record, stamp_result
from stone_puzzles import path_solution
from verify_gameplay import walk_to, complete_run


def explore_run(mbti, kind):
    dungeon = copy.deepcopy(MAP)
    dungeon['puzzle']['forced_type'] = kind
    game = Game(mbti, dungeon, expedition='explore')
    walk_to(game, game.map['npc'])
    game.interact()
    walk_to(game, game.map['tablet'])
    game.interact()
    assert game.puzzle_ready and not game.puzzle_help()
    if kind == 'path':
        for cell in path_solution(game.puzzle):
            assert game.connect_rune(cell)
    else:
        game.update(game.memory_remaining+0.01)
        for symbol in game.puzzle['sequence']:
            assert game.submit_symbol(symbol)
    assert game.check_puzzle()
    walk_to(game, game.map['key'])
    game.interact()
    walk_to(game, game.map['exit'])
    game.interact()
    assert game.cleared and game.hp == 100 and game.hits == 0
    assert all(value == 0 for value in game.ability_uses.values())
    return game


def verify_storage(result):
    path = ROOT/'.build/release_records.json'
    store = RecordsStore(path)
    record = stamp_result(result)
    store.save([record])
    assert RecordsStore(path).load() == [record]
    for bad_time in (-1, math.inf, math.nan, True):
        assert clean_record(dict(record, time=bad_time)) is None
    path.write_text('{broken', encoding='utf-8')
    assert store.load() == []
    store.save([record, {'mbti': 'AAAA'}])
    assert store.load() == [record]
    return path


def verify_ui(record_path):
    os.environ['SDL_VIDEODRIVER'] = 'dummy'
    os.environ['SDL_RENDER_DRIVER'] = 'software'
    os.environ['SDL_AUDIODRIVER'] = 'dummy'
    import pico2d.pico2d as p
    from main import View
    p.open_canvas(1280, 800)
    p.hide_lattice()
    try:
        view = View(p, records_path=record_path)
        assert len(view.records) == 1
        view.change_mode('selection')
        for letter in 'INFP':
            view.handle_key(ord(letter.lower()))
            view.update(0.2)
        view.handle_key(p.SDLK_TAB)
        assert view.expedition == 'explore'
        view.handle_key(p.SDLK_RETURN)
        assert view.mode == 'play' and not view.game.balanced
        view.handle_key(p.SDLK_4)
        view.update(10)  # Dismiss the ability message without spending its effect.
        view.handle_key(p.SDLK_F1)
        assert view.mode == 'guide'
        snapshot = copy.deepcopy(view.game.__dict__)
        for page in range(len(view.guide.tabs)):
            view.guide.page = page
            view.draw()
            view.update(2, 1, 1)
            assert view.game.__dict__ == snapshot
        view.handle_key(p.SDLK_ESCAPE)
        assert view.mode == 'play'
        view.handle_key(p.SDLK_ESCAPE)
        assert view.mode == 'pause'
        snapshot = copy.deepcopy(view.game.__dict__)
        view.update(10, 1, 0)
        view.draw()
        assert view.game.__dict__ == snapshot
        view.handle_key(p.SDLK_F1)
        assert view.mode == 'guide'
        view.handle_key(p.SDLK_F1)
        assert view.mode == 'pause'
        view.handle_key(p.SDLK_p)
        assert view.mode == 'play'
        view.update(0.01, 1, 0)
        assert view.game.elapsed > snapshot['elapsed']

        # Opening guides or pausing during a memory preview must preserve it.
        dungeon = copy.deepcopy(MAP)
        dungeon['puzzle']['forced_type'] = 'memory'
        view.game = Game('INTJ', dungeon, expedition='explore')
        view.change_mode('play')
        view.game.x, view.game.y = view.game.position('tablet')
        view.handle_key(p.SDLK_SPACE)
        assert view.mode == 'puzzle' and view.game.memory_remaining > 0
        view.handle_key(p.SDLK_F1)
        snapshot = copy.deepcopy(view.game.__dict__)
        view.update(8)
        view.handle_key(p.SDLK_F1)
        assert view.mode == 'puzzle' and view.game.__dict__ == snapshot
        view.handle_key(p.SDLK_p)
        view.update(8)
        view.handle_key(p.SDLK_p)
        assert view.mode == 'puzzle' and view.game.__dict__ == snapshot
        view.handle_key(p.SDLK_ESCAPE)

        # One result per run, persistent reload, and clean same-mode retry.
        view.game.take_damage(100)
        view.update(0)
        assert view.mode == 'result' and len(view.records) == 2
        view.update(2)
        assert len(view.records) == 2
        view.draw()
        assert len(RecordsStore(record_path).load()) == 2
        view.handle_key(p.SDLK_RETURN)
        assert view.mode == 'play' and view.game.expedition == 'explore'
        assert view.game.hp == 100 and not view.game.has_key and not view.game.finished
        assert all(value == 0 for value in view.game.effects.values())

        # An unwritable store cannot interrupt gameplay or result navigation.
        view.record_store = RecordsStore(ROOT/'.build')  # A directory, not a save file.
        view.game.take_damage(100)
        view.update(0)
        assert view.mode == 'result' and view.save_error
        view.draw()
        print('PASS real UI: both expedition modes, all guide pages, pause/resume, preview pause, save/reload and retry')
    finally:
        p.close_canvas()


def verify():
    runs = []
    last = None
    for kind in MAP['puzzle']['types']:
        for letters in itertools.product(*PAIRS):
            last = explore_run(''.join(letters), kind)
            runs.append(last.result)
        print(f'PASS original basic route: {kind}, all 16 types without abilities', flush=True)
    record_path = verify_storage(last.result)
    verify_ui(record_path)
    report = {'scope': '5주차 완성 검증: 자유 탐험 기본 경로와 안내·중지·저장·재도전',
              'explore_runs_without_abilities': runs,
              'trial_report': 'output/gameplay_verification.json',
              'passed': ['자유 탐험 3퍼즐 × 16유형 무능력·무피해 탈출', '안내서·일시정지 시간 보존',
                         '기억 재생 중 안내서·중지와 복귀', '기록 파일 재로딩·잘못된 파일·쓰기 실패',
                         '결과 중복 저장 방지·같은 방식 재도전 상태 초기화'],
              'limits': ['자동 조작과 소프트웨어 렌더러 검증이며 다양한 실제 PC와 사람의 플레이 평가는 별도']}
    (ROOT/'output/release_verification.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')


if __name__ == '__main__':
    verify()
