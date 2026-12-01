"""Exercise the real selection view and all 16 sequential loadouts."""
import itertools
import os

os.environ['SDL_VIDEODRIVER'] = 'dummy'
os.environ['SDL_RENDER_DRIVER'] = 'software'
os.environ['SDL_AUDIODRIVER'] = 'dummy'

import pico2d.pico2d as p
from game_model import PAIRS
from main import View


def verify():
    p.open_canvas(1280, 800)
    p.hide_lattice()
    try:
        view = View(p, records_path=False)
        for letters in itertools.product(*PAIRS):
            view.change_mode('selection')
            assert view.selected == [None]*4 and view.selection.step == 0
            view.start()
            assert view.mode == 'selection'
            for index, letter in enumerate(letters):
                assert view.selection.step == index
                view.handle_key(ord(letter.lower()))
                assert view.selected[index] == letter and view.selection.step == index+1
                assert view.mode == 'selection'
                # Repeated input from the previous screen cannot select the next.
                view.handle_key(p.SDLK_RETURN)
                assert view.selection.step == index+1
                view.update(0.2)
                view.draw()
            assert view.game is None or view.game.mbti != ''.join(letters)
            view.handle_key(p.SDLK_RETURN)
            assert view.mode == 'play' and view.game.mbti == ''.join(letters)
            assert ''.join(letter for letter, _ in view.game.slots) == ''.join(letters)
        view.change_mode('selection')
        for index, option in enumerate((1, 1, 0, 0)):
            view.hover((280, 728)[option]+130, 365)
            assert view.hovered_ability[0] == index
            view.click((280, 728)[option]+130, 365)
            assert view.hovered_ability is None
            view.update(0.2)
        assert view.selected == list('INTJ') and view.selection.step == 4
        view.hover(150, 400)
        assert view.hovered_ability[1] == 'I'
        view.draw()
        view.handle_key(p.SDLK_BACKSPACE)
        assert view.selection.step == 3 and view.selected == ['I', 'N', 'T', None]
        view.update(0.2)
        view.handle_key(p.SDLK_RIGHT)
        view.handle_key(p.SDLK_SPACE)
        view.update(0.2)
        assert view.selected == list('INTP')
        view.click(1074, 690)
        assert view.mode == 'play' and view.game.mbti == 'INTP'
        view.handle_key(p.SDLK_r)
        assert view.selection.step == 0 and view.selected == [None]*4
        view.handle_key(p.SDLK_ESCAPE)
        assert view.mode == 'title'
        print('PASS all 16 sequential loadouts, summary guard, keyboard, mouse, tooltip, back, reset and entry')
    finally:
        p.close_canvas()


if __name__ == '__main__':
    verify()
