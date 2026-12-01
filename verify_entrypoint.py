"""Drive the actual application loop, including held keys and lost focus."""
import os

os.environ['SDL_VIDEODRIVER'] = 'dummy'
os.environ['SDL_RENDER_DRIVER'] = 'software'
os.environ['SDL_AUDIODRIVER'] = 'dummy'

import pico2d.pico2d as p
import main


def event(kind, key=None):
    value = p.Event(kind)
    value.key = key
    return value


def tap(key):
    return [event(p.SDL_KEYDOWN, key), event(p.SDL_KEYUP, key)]


def verify():
    frames = [tap(p.SDLK_SPACE), tap(p.SDLK_RETURN),
              [event(p.SDL_KEYDOWN, p.SDLK_RETURN)],
              [event(p.SDL_KEYDOWN, p.SDLK_RETURN)],
              [event(p.SDL_KEYDOWN, p.SDLK_RETURN)],
              [event(p.SDL_KEYUP, p.SDLK_RETURN)],
              tap(p.SDLK_n), [], tap(p.SDLK_t), [], tap(p.SDLK_j), [], tap(p.SDLK_RETURN),
              tap(p.SDLK_F1), tap(p.SDLK_RIGHT), tap(p.SDLK_RETURN),
              None, tap(p.SDLK_RETURN), tap(p.SDLK_r), tap(p.SDLK_ESCAPE),
              tap(p.SDLK_DOWN)+tap(p.SDLK_DOWN)+tap(p.SDLK_DOWN)+tap(p.SDLK_RETURN)]
    states = []
    focused = True
    ticks = 0.0
    original_view, original_events = main.View, p.get_events
    original_flags, original_clock = p.SDL_GetWindowFlags, main.time.perf_counter

    class ProbeView(original_view):
        def __init__(self, renderer):
            super().__init__(renderer, records_path=False)

        def draw(self):
            states.append((self.mode, self.selection.step, ''.join(s or '-' for s in self.selected),
                           self.game.mbti if self.game else None))
            super().draw()

    def events():
        nonlocal focused
        frame = frames.pop(0)
        focused = frame is not None
        return [] if frame is None else frame

    def now():
        nonlocal ticks
        ticks += 0.1
        return ticks

    main.View = ProbeView
    p.get_events = events
    p.SDL_GetWindowFlags = lambda window: p.SDL_WINDOW_INPUT_FOCUS if focused else 0
    main.time.perf_counter = now
    try:
        main.main()
        assert not frames
        assert all(states[i][1] == 1 for i in (2, 3, 4, 5)), states
        assert states[12][0] == 'play' and states[12][3] == 'ENTJ', states
        assert states[13][0] == states[14][0] == 'guide', states
        assert states[15][0] == 'play' and states[16][0] == 'pause' and states[17][0] == 'play', states
        assert states[18][0] == 'selection' and states[19][0] == 'title', states
        print('PASS real entrypoint: logo/title, four choices, held-key guard, guide, lost-focus pause, resume, reset and quit')
    finally:
        main.View, p.get_events = original_view, original_events
        p.SDL_GetWindowFlags, main.time.perf_counter = original_flags, original_clock


if __name__ == '__main__':
    verify()
