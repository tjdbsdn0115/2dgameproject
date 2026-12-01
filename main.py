"""MBTI Dungeon. Run with Python 3 and pico2d."""
import argparse
import ctypes
import math
import os
import time
from pathlib import Path

from game_model import ABILITIES, MAP, PAIRS, ROOT, Game
from logo_mode import LogoMode
from title_mode import TitleMode
from puzzle_mode import PuzzleMode
from result_mode import ResultMode
from selection_mode import SelectionMode
from message_overlay import MessageOverlay
from player_guide import PlayerGuide, PauseMenu, MODE_LABELS, HOW_TO
from records_store import RecordsStore, stamp_result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--capture', action='store_true', help='Export actual rendered demo screens')
    args = parser.parse_args()
    if args.capture:
        os.environ['SDL_VIDEODRIVER'] = 'dummy'
        os.environ['SDL_RENDER_DRIVER'] = 'software'
        os.environ['SDL_AUDIODRIVER'] = 'dummy'
    import pico2d.pico2d as p
    p.open_canvas(1280, 800)
    p.hide_lattice()
    view = View(p)
    try:
        if args.capture:
            view.capture_all()
            return
        p.SDL_MaximizeWindow(p.window)
        previous = time.perf_counter()
        pressed = set()
        held_keys = set()
        running = True
        while running:
            now = time.perf_counter()
            dt, previous = min(now - previous, 0.1), now
            for event in p.get_events():
                if event.type == p.SDL_QUIT:
                    running = False
                elif event.type == p.SDL_KEYUP:
                    pressed.discard(event.key)
                    held_keys.discard(event.key)
                elif event.type == p.SDL_KEYDOWN:
                    if event.key in held_keys:
                        continue
                    held_keys.add(event.key)
                    pressed.add(event.key)
                    previous_mode = view.mode
                    running = view.handle_key(event.key)
                    if view.mode != previous_mode:
                        pressed.clear()
                elif event.type == p.SDL_MOUSEMOTION:
                    view.hover(event.x, event.y)
                elif event.type == p.SDL_MOUSEBUTTONDOWN and event.button == p.SDL_BUTTON_LEFT:
                    previous_mode = view.mode
                    running = view.click(event.x, event.y)
                    if view.mode != previous_mode:
                        pressed.clear()
                if not running:
                    break
            if not running:
                break
            if not p.SDL_GetWindowFlags(p.window) & p.SDL_WINDOW_INPUT_FOCUS:
                pressed.clear()
                held_keys.clear()
                view.pause()
            if not p.SDL_GetMouseFocus():
                view.hovered_ability = None
            dx = int(p.SDLK_d in pressed or p.SDLK_RIGHT in pressed) - int(p.SDLK_a in pressed or p.SDLK_LEFT in pressed)
            dy = int(p.SDLK_s in pressed or p.SDLK_DOWN in pressed) - int(p.SDLK_w in pressed or p.SDLK_UP in pressed)
            view.update(dt, dx, dy)
            view.draw()
            p.update_canvas()
            p.delay(0.008)
    finally:
        p.close_canvas()


class View:
    def __init__(self, p, records_path=None):
        self.p = p
        p.SDL_SetWindowResizable(p.window, p.SDL_TRUE)
        # SDL also maps mouse events into these logical game coordinates.
        if p.SDL_RenderSetLogicalSize(p.renderer, 1280, 800) != 0:
            raise RuntimeError(p.SDL_GetError().decode('utf-8', errors='replace'))
        font_dir = ROOT / 'assets/fonts'
        self.fonts = {
            'body': {size: p.load_font(str(font_dir / 'NanumMyeongjo-Regular.ttf'), size)
                     for size in (16, 18, 21, 24, 30, 42, 64)},
            'heading': {size: p.load_font(str(font_dir / 'NanumMyeongjo-Bold.ttf'), size)
                        for size in (21, 24, 30, 42)},
            'display': {size: p.load_font(str(font_dir / 'Cinzel.ttf'), size)
                        for size in (30, 42, 64)},
            'sigil': {size: p.load_font(str(font_dir / 'CinzelDecorative-Bold.ttf'), size)
                      for size in (30, 42)},
            'engraved': {size: p.load_font(str(font_dir / 'NanumMyeongjo-ExtraBold.ttf'), size)
                         for size in (24, 30, 42)},
        }
        self.atlas = p.load_image(str(ROOT / 'assets/dungeon_atlas.png'))
        self.title_background = p.load_image(str(ROOT / 'assets/title_background.png'))
        self.wordmark = p.load_image(str(ROOT / 'assets/mbti_dungeon_wordmark.png'))
        self.ability_tablet = p.load_image(str(ROOT / 'assets/ability_tablet.png'))
        self.npc_guide = p.load_image(str(ROOT / 'assets/sprites/npc_guide.png'))
        self.terrain_atlas = p.load_image(str(ROOT / 'assets/dungeon_terrain.png'))
        self.terrain_cell = self.terrain_atlas.w // 2
        self.props = p.load_image(str(ROOT / 'assets/dungeon_props.png'))
        self.prop_cell = self.props.w // 2
        self.cell = self.atlas.w // 4
        self.selected = [None] * 4
        self.selection_elapsed = 0.0
        self.selection = SelectionMode()
        self.hovered_ability = None
        self.game = None
        self.mode = 'logo'
        self.logo = LogoMode()
        self.title = TitleMode()
        self.puzzle = PuzzleMode()
        self.result_screen = ResultMode()
        self.record_store = None if records_path is False else RecordsStore(records_path)
        self.records = self.record_store.load() if self.record_store else []
        self.save_error = False
        self.expedition = 'trial'
        self.guide = PlayerGuide()
        self.pause_menu = PauseMenu()
        self.guide_return = 'title'
        self.pause_return = 'play'
        self.notice = MessageOverlay()
        self.notice_game = None
        self.notice_revision = None

    def rect(self, x, y, w, h, color, alpha=255):
        p = self.p
        p.SDL_SetRenderDrawBlendMode(p.renderer, p.SDL_BLENDMODE_BLEND)
        p.SDL_SetRenderDrawColor(p.renderer, *color, alpha)
        rect = p.SDL_Rect(int(x), int(y), int(w), int(h))
        p.SDL_RenderFillRect(p.renderer, ctypes.byref(rect))

    def text(self, text, x, y, size=21, color=(227, 232, 245), font='body'):
        self.fonts[font][size].draw(x, 800 - y - size, text, color)

    def center_text(self, text, center_x, y, size=21, color=(227, 232, 245), font='body'):
        width, height = ctypes.c_int(), ctypes.c_int()
        self.p.TTF_SizeUTF8(self.fonts[font][size].font, text.encode('utf-8'), ctypes.byref(width), ctypes.byref(height))
        self.text(text, center_x-width.value/2, y, size, color, font)

    def draw_brand(self, x, y, width, height):
        scale = min(width/self.wordmark.w, height/self.wordmark.h)
        self.wordmark.draw(x+width/2, 800-y-height/2,
                           self.wordmark.w*scale, self.wordmark.h*scale)

    def stone_panel(self, x, y, w, h, active=False):
        border = (169, 134, 76) if active else (83, 77, 79)
        self.rect(x, y, w, h, (8, 12, 21), 240)
        self.rect(x, y, w, 1, border)
        self.rect(x, y+h-1, w, 1, border)
        self.rect(x, y, 1, h, border)
        self.rect(x+w-1, y, 1, h, border)
        self.rect(x+4, y+4, w-8, 1, (57, 65, 68))
        if active:
            self.rect(x+1, y+1, 3, h-2, (98, 205, 194))

    def change_mode(self, mode):
        self.mode = mode
        self.notice.close()
        self.hovered_ability = None
        if mode == 'title':
            self.title = TitleMode()
        elif mode == 'selection':
            self.selection_elapsed = 0.0
            self.selected = [None]*4
            self.selection = SelectionMode()
        elif mode == 'puzzle':
            self.puzzle = PuzzleMode(game=self.game)
        elif mode == 'play':
            self.present_message()

    def present_message(self, title=None):
        game = self.game
        if self.mode != 'play' or game is None or game.finished:
            return
        if self.notice_game is game and self.notice_revision == game.message_revision:
            return
        self.notice_game, self.notice_revision = game, game.message_revision
        if game.message_location == 'footer':
            self.notice.close()
            return
        if title is None:
            title = '기록관의 이야기' if game.message.startswith('기록관') else '던전의 전언'
        self.notice.show(game.message, title)
        game.walking = False

    def open_guide(self, page=0):
        if self.notice.visible or (self.mode == 'play' and self.game is not None and self.game.finished):
            return
        self.guide_return = self.mode
        self.guide.page = page
        self.guide.record_mode = self.game.expedition if self.game else self.expedition
        self.guide.record_kind = self.game.puzzle['kind'] if self.game else 'order'
        if self.game:
            self.game.walking = False
        self.change_mode('guide')

    def close_guide(self):
        self.change_mode(self.guide_return)

    def pause(self):
        if self.mode not in ('play', 'puzzle') or self.notice.visible or self.game.finished:
            return
        self.pause_return = self.mode
        self.pause_menu = PauseMenu()
        self.game.walking = False
        self.change_mode('pause')

    def resume(self):
        self.change_mode(self.pause_return)

    def update(self, dt, dx=0, dy=0):
        if self.mode == 'logo':
            self.logo.update(self, dt)
        elif self.mode == 'title':
            self.title.update(self, dt)
        elif self.mode == 'play':
            if not self.game.finished:
                self.present_message()
                if self.notice.visible:
                    self.notice.update(dt)
                    return
            self.game.update(dt, dx, dy)
            if self.game.finished:
                self.records.append(stamp_result(self.game.result))
                self.records = self.records[-500:]
                if self.record_store:
                    try:
                        self.record_store.save(self.records)
                        self.save_error = False
                    except OSError:
                        self.save_error = True
                self.change_mode('result')
            else:
                self.present_message()
        elif self.mode == 'puzzle':
            self.game.update(dt)
        elif self.mode == 'selection':
            self.selection_elapsed += dt
            self.selection.update(dt)

    def handle_key(self, key):
        p = self.p
        if key == p.SDLK_F11 or (key == p.SDLK_RETURN and p.SDL_GetModState() & p.KMOD_ALT):
            self.toggle_fullscreen()
            return True
        if self.mode == 'guide':
            return self.guide.handle_key(self, key)
        if self.mode == 'pause':
            if key == p.SDLK_F1:
                self.open_guide(0)
                return True
            return self.pause_menu.handle_key(self, key)
        if key == p.SDLK_F1 and self.mode in ('play', 'puzzle', 'title', 'result', 'selection'):
            self.open_guide(0)
            return True
        if key == p.SDLK_p and self.mode in ('play', 'puzzle'):
            self.pause()
            return True
        if self.mode == 'logo':
            return self.logo.handle_key(self, key)
        if self.mode == 'title':
            return self.title.handle_key(self, key)
        if self.mode == 'puzzle':
            return self.puzzle.handle_key(self, key)
        if self.mode == 'result':
            return self.result_screen.handle_key(self, key)
        if self.mode == 'selection':
            return self.selection.handle_key(self, key)
        if self.mode == 'play' and self.notice.visible:
            if key in (p.SDLK_RETURN, p.SDLK_ESCAPE):
                self.notice.dismiss()
            return True
        if key == p.SDLK_ESCAPE:
            self.pause()
            return True
        if self.mode == 'play':
            if key == p.SDLK_r:
                self.game = None
                self.change_mode('selection')
            elif key in (p.SDLK_1, p.SDLK_2, p.SDLK_3, p.SDLK_4):
                self.game.use(key-p.SDLK_1)
                self.present_message(f"능력 · {self.game.slots[key-p.SDLK_1][1]['name']}")
            elif key == p.SDLK_SPACE:
                self.game.interact()
                if self.game.puzzle_open:
                    self.change_mode('puzzle')
                else:
                    self.present_message()
        return True

    def toggle_fullscreen(self):
        p = self.p
        self.hovered_ability = None
        fullscreen = p.SDL_GetWindowFlags(p.window) & p.SDL_WINDOW_FULLSCREEN
        target = 0 if fullscreen else p.SDL_WINDOW_FULLSCREEN_DESKTOP
        if p.SDL_SetWindowFullscreen(p.window, target) != 0:
            print('전체화면 전환 실패:', p.SDL_GetError().decode('utf-8', errors='replace'))
            return False
        if fullscreen:
            p.SDL_MaximizeWindow(p.window)
        return True

    def sprite(self, row, col, x, y, w, h, flip=False):
        c = self.cell
        # Skip cell borders and preserve equal atlas grid coordinates.
        inset = 18 if row == 0 and col < 2 else 8
        self.atlas.clip_composite_draw(col*c+inset, self.atlas.h-(row+1)*c+inset, c-2*inset, c-2*inset,
                                       0, 'h' if flip else '', x+w/2, 800-y-h/2, w, h)

    def start(self):
        if self.mode == 'selection' and self.selection.step == 4 and all(self.selected):
            self.game = Game(''.join(self.selected), expedition=self.expedition)
            self.change_mode('play')

    def retry(self):
        self.game = Game(self.game.mbti, expedition=self.game.expedition)
        self.change_mode('play')

    def click(self, x, y):
        if self.mode == 'guide':
            return self.guide.click(self, x, y)
        if self.mode == 'pause':
            return self.pause_menu.click(self, x, y)
        if self.mode == 'logo':
            self.change_mode('title')
            return True
        if self.mode == 'title':
            return self.title.click(self, x, y)
        if self.mode == 'puzzle':
            return self.puzzle.click(self, x, y)
        if self.mode == 'result':
            return self.result_screen.click(self, x, y)
        if self.mode == 'play' and self.notice.visible:
            self.notice.click(x, y)
            return True
        if self.mode != 'selection':
            return True
        return self.selection.click(self, x, y)

    def hover(self, x, y):
        self.hovered_ability = None
        if self.mode == 'title' and not self.title.help_open:
            self.title.hover(x, y)
        elif self.mode == 'puzzle':
            self.puzzle.hover(x, y)
        elif self.mode == 'selection':
            self.selection.hover(self, x, y)

    def draw(self):
        # Clear the complete output, including letterbox bars outside the game.
        self.p.SDL_SetRenderDrawColor(self.p.renderer, 0, 0, 0, 255)
        self.p.SDL_RenderClear(self.p.renderer)
        self.rect(0, 0, 1280, 800, (12, 16, 30))
        if self.mode == 'logo':
            self.logo.draw(self)
        elif self.mode == 'title':
            self.title.draw(self)
        elif self.mode in ('guide', 'pause'):
            if self.game:
                self.draw_dungeon()
            else:
                self.title_background.draw(640, 400, 1280, 800)
            if self.mode == 'guide':
                self.guide.draw(self)
            else:
                self.pause_menu.draw(self)
        elif self.mode in ('play', 'puzzle', 'result'):
            self.draw_dungeon()
            if self.mode == 'puzzle':
                self.puzzle.draw(self)
            elif self.mode == 'result':
                self.result_screen.draw(self)
            elif self.notice.visible:
                self.notice.draw(self)
        else:
            self.draw_selection()

    def draw_selection(self):
        self.selection.draw(self)

    def wrap_text(self, text, max_width, size=18):
        lines, line = [], ''
        width, height = ctypes.c_int(), ctypes.c_int()
        for character in text:
            candidate = line+character
            self.p.TTF_SizeUTF8(self.fonts['body'][size].font, candidate.encode('utf-8'),
                                ctypes.byref(width), ctypes.byref(height))
            if width.value > max_width and line:
                lines.append(line.rstrip())
                line = character.lstrip()
            else:
                line = candidate
        if line:
            lines.append(line.rstrip())
        return lines

    def draw_ability_tooltip(self):
        index, letter, left, top = self.hovered_ability
        ability = ABILITIES[letter]
        lines = self.wrap_text(ability['details'], 372)
        condition = ability['condition']
        conditions = self.wrap_text(condition, 372)
        height = 160+(len(lines)+len(conditions))*25
        x, y = min(left+16, 844), min(top+138, 784-height)
        self.rect(x+5, y+6, 420, height, (0, 0, 0), 160)
        self.rect(x, y, 420, height, (8, 12, 24))
        self.stone_panel(x, y, 420, height, True)
        self.text(f"{letter}  {ability['name']}", x+24, y+15, 24,
                  (245, 217, 159), font='engraved')
        cursor_y = y+62
        for line in lines:
            self.text(line, x+24, cursor_y, 18, (229, 226, 218))
            cursor_y += 25
        self.rect(x+24, cursor_y+8, 372, 1, (100, 88, 64))
        cursor_y += 22
        for line in conditions:
            self.text(line, x+24, cursor_y, 18, (127, 212, 203))
            cursor_y += 25
        effect = f"효과 {ability['duration']}초"
        if letter in 'ET':
            effect = '즉시 힌트 제공'
        elif letter == 'F':
            effect = f"체력 {ability['heal']} 회복"
        elif letter == 'P':
            effect += f" · 속도 {ability['speed_multiplier']}배"
        self.text(effect, x+24, cursor_y+8, 18, (222, 205, 164))
        self.text(f"재사용 {ability['cooldown']}초 · 입장 후 {index+1}번 키", x+24,
                  cursor_y+35, 18, (188, 189, 199))

    def draw_ability_tablet(self, letter, x, y, active):
        self.ability_tablet.opacify(1.0 if active else 0.80)
        self.ability_tablet.draw(x+136, 800-y-65, 272, 130)
        self.ability_tablet.opacify(1.0)
        if active:
            pulse = int(35*math.sin(self.selection_elapsed*2.5))
            self.rect(x+27, y+10, 218, 1, (104, 241, 222), 150+pulse)
            self.rect(x+27, y+120, 218, 1, (104, 241, 222), 150+pulse)
            self.rect(x+9, y+30, 1, 70, (104, 241, 222), 120+pulse)
            self.rect(x+262, y+30, 1, 70, (104, 241, 222), 120+pulse)
        self.center_text(letter, x+44, y+20, 42,
                         (136, 248, 232) if active else (187, 181, 170), font='sigil')
        self.rect(x+77, y+30, 1, 45, (119, 106, 78))
        name = ' '.join(ABILITIES[letter]['name'])
        self.text(name, x+96, y+27, 30, (0, 0, 0), font='engraved')
        self.text(name, x+94, y+25, 30,
                  (247, 222, 165) if active else (216, 202, 174), font='engraved')
        self.text(ABILITIES[letter]['description'], x+20, y+76, 16,
                  (196, 226, 221) if active else (166, 169, 176))

    def draw_dungeon(self):
        g = self.game
        self.text('MBTI DUNGEON', 40, 24, 30, font='display')
        self.text(MAP['name']+' · '+MODE_LABELS[g.expedition], 40, 73, 18, (94, 225, 218))
        self.text(g.objective, 405, 75, 18, (224, 203, 159))
        ox, oy, tile = 40, 128, g.tile
        self.draw_dungeon_terrain(ox, oy, tile)
        for index, (tx, ty) in enumerate(MAP['traps']):
            x, y = ox+tx*tile, oy+ty*tile
            state = g.trap_state(index)
            if state in ('active', 'warning'):
                self.rect(x-20, y-20, 40, 40,
                          (210, 69, 77) if state == 'active' else (226, 169, 67), 65)
            if g.trap_profile(index).get('kind') == 'fire':
                self.draw_fire_trap(x, y, state, g.trap_clock)
            else:
                self.prop(0 if state == 'active' else 1, x-24, y-24, 48, 48)
            if state == 'paused':
                self.rect(x-17, y-18, 34, 2, (103, 232, 219))
                self.rect(x-17, y+16, 34, 2, (103, 232, 219))
            if g.active('S') or (g.active('I') and math.hypot(tx*tile-g.x, ty*tile-g.y) < ABILITIES['I']['range']):
                color = (239, 140, 138) if state == 'active' else (111, 234, 216)
                self.text('!', x-4, y-31, 18, color)
        if 'door' in MAP:
            door_x, door_y = g.position('door')
            if not g.door_open:
                self.prop(2, ox+door_x-26, oy+door_y-38, 52, 62)
            else:
                self.rect(ox+door_x-23, oy+door_y-24, 4, 48, (111, 139, 151))
                self.rect(ox+door_x+19, oy+door_y-24, 4, 48, (111, 139, 151))
        nx, ny = g.position('npc')
        if g.balanced and not g.attuned[0] and g.mbti[0] == 'I':
            rx, ry = g.position('echo')
            self.prop(3, ox+rx-18, oy+ry-20, 36, 40)
            self.center_text('메아리 · 1번 집중', ox+rx, oy+ry-43, 16, (119, 228, 211))
        npc_scale = min(48/self.npc_guide.w, 64/self.npc_guide.h)
        self.npc_guide.draw(ox+nx, 800-(oy+ny-8),
                            self.npc_guide.w*npc_scale, self.npc_guide.h*npc_scale)
        self.text('기록관', ox+nx-26, oy+ny-69, 16)
        self.rect(ox+nx-24, oy+ny+26, 48, 5, (49, 46, 70))
        self.rect(ox+nx-24, oy+ny+26, 48*g.npc_hp/100, 5, (94, 225, 168))
        px, py = g.position('tablet')
        self.prop(3, ox+px-24, oy+py-32, 48, 52)
        self.text('석판', ox+px-15, oy+py-60, 16, (240, 197, 114))
        kx, ky = g.position('key')
        if not g.has_key and g.key_revealed:
            self.sprite(0, 2, ox+kx-22, oy+ky-25, 44, 50)
            if g.active('S'):
                self.text('열쇠', ox+kx-18, oy+ky-55, 18, (240, 197, 114))
        ex, ey = g.position('exit')
        self.sprite(0, 3, ox+ex-30, oy+ey-45, 60, 72)
        row, col = g.sprite_index()
        recoil = math.sin(g.bump*70)*3 if g.bump else 0
        self.atlas.opacify(0.45 if g.invulnerable > 0 and int(g.elapsed*12) % 2 else 1.0)
        self.sprite(row, col, ox+g.x-25+recoil, oy+g.y-40, 50, 64, g.facing == 'left')
        self.atlas.opacify(1.0)
        if g.active('N'):
            tx, ty = g.objective_position()
            angle = math.atan2(ty-g.y, tx-g.x)
            ax, ay = ox+g.x+math.cos(angle)*50, oy+g.y+math.sin(angle)*50
            self.text('목표', ax-16, ay-15, 18, (240, 197, 114))
            self.p.draw_line(ox+g.x, 800-oy-g.y, ax, 800-ay, 94, 225, 218)
        prompt = g.interaction_prompt
        if prompt and self.mode == 'play':
            self.center_text(prompt, max(180, min(850, ox+g.x)), min(670, oy+g.y+32),
                             16, (245, 220, 163))
        self.draw_hud()

    def draw_fire_trap(self, x, y, state, clock):
        self.rect(x-20, y-20, 40, 40, (56, 39, 43))
        self.rect(x-17, y-17, 34, 34, (20, 22, 30))
        color = {'active': (255, 113, 44), 'warning': (235, 178, 76),
                 'paused': (103, 232, 219), 'safe': (112, 79, 68)}[state]
        for offset in (-11, 0, 11):
            self.rect(x+offset-3, y-11, 6, 23, color)
        if state == 'active':
            for index, offset in enumerate((-11, 0, 11)):
                height = 19+7*math.sin(clock*15+index*2)
                self.rect(x+offset-5, y-height, 10, height+9, (224, 65, 35), 210)
                self.rect(x+offset-3, y-height+6, 6, height, (255, 172, 52))
                self.rect(x+offset-1, y-6, 2, 13, (255, 231, 144))
        elif state == 'warning':
            self.rect(x-17, y+14, 34, 3, color)

    def prop(self, index, x, y, width, height):
        cell = self.prop_cell
        row, col = divmod(index, 2)
        self.props.clip_draw(col*cell, self.props.h-(row+1)*cell, cell, cell,
                             x+width/2, 800-y-height/2, width, height)

    def terrain_tile(self, index, x, y, width, height):
        cell = self.terrain_cell
        row, col = divmod(index, 2)
        self.terrain_atlas.clip_draw(col*cell+4, self.terrain_atlas.h-(row+1)*cell+4,
                                     cell-8, cell-8, x+width/2, 800-y-height/2, width, height)

    def draw_dungeon_terrain(self, ox, oy, tile):
        rows = MAP['rows']
        for row, line in enumerate(rows):
            for col, cell in enumerate(line):
                if cell != '#':
                    x, y = ox+col*tile, oy+row*tile
                    variant = int((row*7+col*11) % 5 == 0)
                    self.terrain_tile(variant, x, y, tile, tile)
                    if row > 0 and rows[row-1][col] == '#':
                        self.rect(x, y, tile, 8, (2, 5, 12), 130)
                        self.rect(x, y+8, tile, 4, (2, 5, 12), 55)
                    if col > 0 and line[col-1] == '#':
                        self.rect(x, y, 5, tile, (2, 5, 12), 90)
        for row, line in enumerate(rows):
            for col, cell in enumerate(line):
                if cell == '#':
                    x, y = ox+col*tile, oy+row*tile
                    self.terrain_tile(2, x, y, tile, tile)
                    # Exposed lower edges show the wall's vertical stone face.
                    if row+1 < len(rows) and rows[row+1][col] != '#':
                        self.terrain_tile(3, x, y+18, tile, tile-18)
                        self.rect(x, y+18, tile, 1, (167, 181, 194), 170)
                        self.rect(x, y+tile-2, tile, 2, (12, 18, 29))
                    if row > 0 and rows[row-1][col] != '#':
                        self.rect(x, y, tile, 2, (173, 188, 199), 145)
                    if col > 0 and line[col-1] != '#':
                        self.rect(x, y, 2, tile, (13, 20, 33), 180)
                    if col+1 < len(line) and line[col+1] != '#':
                        self.rect(x+tile-2, y, 2, tile, (13, 20, 33), 180)

    def draw_hud(self):
        g = self.game
        self.text(g.mbti, 1030, 132, 42, (240, 197, 114), font='display')
        self.text(f'생명력 {g.hp}/{g.rules["max_hp"]}', 1032, 200, 18)
        self.rect(1032, 234, 204, 12, (54, 37, 54))
        self.rect(1032, 234, 204*g.hp/g.rules['max_hp'], 12, (114, 212, 170))
        self.text('장착 능력  1~4', 1032, 255, 16, (166, 183, 201))
        for i, (letter, a) in enumerate(g.slots):
            y = 284+i*73
            seal = (' ◆' if g.attuned[i] else ' ◇') if g.balanced else ''
            self.text(f"{i+1}  {letter} {a['name']}{seal}", 1032, y, 21)
            remaining = g.cooldowns[letter]
            status = f'대기 {remaining:.1f}초' if remaining > 0 else '사용 가능'
            if g.active(letter):
                status = f'효과 {g.effects[letter]:.1f}초 / {remaining:.1f}초'
            self.text(status, 1032, y+32, 16, (94, 225, 218))
        self.text('열쇠 획득' if g.has_key else '열쇠 미획득', 1032, 581, 18, (240, 197, 114))
        self.text(f'능력 봉인 {sum(g.attuned)} / 4' if g.balanced else
                  ('봉인 해제' if g.door_open else '봉인된 문'), 1032, 618, 16)
        self.text(f'{g.elapsed:05.1f}초', 1032, 653, 21)
        self.text(f'피격 {g.hits}회 / 피해 {g.damage_taken}', 1032, 694, 16)
        if self.mode == 'play' and g.message_location == 'footer':
            for index, line in enumerate(self.wrap_text(g.message, 1200)[:2]):
                self.text(line, 40, 715+index*23, 18)
        self.text('WASD 이동  Space 상호작용  1~4 능력  F1 능력 안내  P/Esc 일시정지  F11 전체화면',
                  40, 773, 16, (158, 170, 197))

    def screenshot(self, path):
        from PIL import Image
        p = self.p
        buffer = (ctypes.c_uint8 * (1280*800*4))()
        if p.SDL_RenderReadPixels(p.renderer, None, p.SDL_PIXELFORMAT_ABGR8888, buffer, 1280*4) != 0:
            raise RuntimeError(p.SDL_GetError())
        Image.frombytes('RGBA', (1280, 800), bytes(buffer)).save(path)

    def capture_all(self):
        out = ROOT / 'output/screens'
        out.mkdir(parents=True, exist_ok=True)
        self.logo.elapsed = 1.2
        self.draw()
        self.screenshot(out / '00_logo.png')
        self.change_mode('title')
        self.title.elapsed = 1.0
        self.draw()
        self.screenshot(out / '00_title.png')
        self.open_guide(2)
        self.draw()
        self.screenshot(out / '00_controls.png')
        self.close_guide()
        self.change_mode('selection')
        for index, letter in enumerate('INTJ'):
            self.handle_key(ord(letter.lower()))
            self.update(0.2)
        self.hovered_ability = None
        self.draw()
        self.screenshot(out / '01_mbti_selection.png')
        self.start()
        self.notice.close()
        self.draw()
        self.screenshot(out / '02_dungeon.png')
        self.game.x, self.game.y = 6*48-14, 3.5*48
        self.game.update(0.03, 1, 0)
        self.draw()
        self.screenshot(out / '03_wall_collision.png')
        self.game.use(3)
        self.game.use(1)
        self.draw()
        self.screenshot(out / '04_abilities.png')
        frames = []
        from PIL import Image
        for i in range(36):
            self.game.update(1/12, 1 if i < 24 else -1, 0)
            self.draw()
            path = out / '_frame.png'
            self.screenshot(path)
            with Image.open(path) as frame:
                frames.append(frame.convert('RGB').resize((960, 600)))
        frames[0].save(ROOT / 'output/movement_collision.gif', save_all=True,
                       append_images=frames[1:], duration=83, loop=0)
        (out / '_frame.png').unlink()
        print('Captured logo, title, controls, 4 game screens and movement_collision.gif')


if __name__ == '__main__':
    main()
