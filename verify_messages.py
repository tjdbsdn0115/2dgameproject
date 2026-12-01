"""Verify modal messages pause the actual simulation and completion time."""
import copy
import os

os.environ['SDL_VIDEODRIVER'] = 'dummy'
os.environ['SDL_RENDER_DRIVER'] = 'software'
os.environ['SDL_AUDIODRIVER'] = 'dummy'

import pico2d.pico2d as p
from game_model import Game, MAP
from main import View


def assert_paused(view):
    snapshot = copy.deepcopy(view.game.__dict__)
    view.update(1.0, 1, 1)
    assert view.notice.visible and view.game.__dict__ == snapshot
    for key in (p.SDLK_SPACE, p.SDLK_1, p.SDLK_r):
        view.handle_key(key)
        assert view.mode == 'play' and view.game.__dict__ == snapshot
    view.draw()
    view.update(view.notice.remaining+0.2, 1, 0)
    assert not view.notice.visible and view.game.__dict__ == snapshot


def verify():
    p.open_canvas(1280, 800)
    p.hide_lattice()
    try:
        view = View(p, records_path=False)
        view.game = Game('INTJ')
        view.change_mode('play')
        assert not view.notice.visible and view.game.message_location == 'footer'
        view.draw()
        before = view.game.elapsed
        view.update(0.01, 1, 0)
        assert view.game.elapsed > before

        view.game.x, view.game.y = view.game.position('npc')
        for _ in range(2):
            view.handle_key(p.SDLK_SPACE)
            assert view.notice.visible and view.notice.title == '기록관의 이야기'
            view.handle_key(p.SDLK_RETURN)
            assert view.notice.visible  # Ignore the input that opened the panel.
            assert_paused(view)  # Repeated identical dialogue also opens a panel.

        for mbti in ('ESTJ', 'INFP'):
            for slot in range(4):
                view.game = Game(mbti)
                view.change_mode('play')
                view.update(10)
                letter = mbti[slot]
                target = {'E': 'npc', 'F': 'npc', 'T': 'tablet'}.get(letter, 'spawn')
                view.game.x, view.game.y = view.game.position(target)
                view.handle_key(p.SDLK_1+slot)
                assert view.notice.visible and view.notice.title.startswith('능력')
                assert view.game.cooldowns[letter] > 0
                assert_paused(view)
                view.handle_key(p.SDLK_1+slot)
                assert view.notice.visible and '대기' in view.notice.message
                view.update(1)
                view.click(640, 540)
                assert not view.notice.visible

        dungeon = copy.deepcopy(MAP)
        dungeon['puzzle']['forced_type'] = 'order'
        view.game = Game(dungeon=dungeon)
        view.change_mode('play')
        view.update(10)
        view.game.x, view.game.y = view.game.position('tablet')
        view.game.attuned[0] = view.game.attuned[2] = True
        view.handle_key(p.SDLK_SPACE)
        assert view.mode == 'puzzle' and not view.notice.visible
        for symbol in view.game.puzzle['sequence']:
            view.game.submit_symbol(symbol)
        view.handle_key(p.SDLK_RETURN)
        assert view.mode == 'play' and view.notice.visible and view.game.door_open
        assert_paused(view)

        # Spike and fire hits remain in the footer and never pause the run.
        for index in (0, 30):
            view.game.x, view.game.y = (value*48 for value in view.game.map['traps'][index])
            view.game.invulnerable = 0
            view.game.trap_clock = 0.7
            view.update(0.01)
            assert not view.notice.visible and view.game.message_location == 'footer'
            before = (view.game.elapsed, view.game.trap_clock, view.game.invulnerable, view.game.x)
            view.update(0.01, 1, 0)
            assert view.game.elapsed > before[0] and view.game.trap_clock > before[1]
            assert view.game.invulnerable < before[2] and view.game.x > before[3]
            view.draw()
        assert view.game.hits == 2
        view.game.take_damage(100)
        view.game.invulnerable = 0
        view.game.take_damage(100)
        view.update(0)
        assert view.mode == 'result' and not view.notice.visible
        print('PASS NPC, all 8 abilities, errors, puzzle unlock, trap damage, pause/resume, dismissal and result')
    finally:
        p.close_canvas()


if __name__ == '__main__':
    verify()
