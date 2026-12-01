"""Dungeon rules and state. Coordinates are pixels with a top-left origin."""
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ABILITIES = json.loads((ROOT / 'data/abilities.json').read_text(encoding='utf-8'))
MAP = json.loads((ROOT / 'data/dungeon.json').read_text(encoding='utf-8'))
PAIRS = ('EI', 'SN', 'TF', 'JP')


def loadout(mbti):
    if len(mbti) != 4 or any(letter not in pair for letter, pair in zip(mbti, PAIRS)):
        raise ValueError('MBTI must contain one letter from each of EI, SN, TF, JP')
    return [(letter, ABILITIES[letter]) for letter in mbti]


class Game:
    radius = 13
    base_speed = 150

    def __init__(self, mbti='INTJ', dungeon=None):
        self.mbti = mbti
        self.slots = loadout(mbti)
        self.map = MAP if dungeon is None else dungeon
        self.tile = self.map['tile_size']
        self.rules = {
            'max_hp': 100, 'trap_damage': 20, 'trap_period': 3.2,
            'trap_warning': 0.5, 'trap_active': 0.9, 'invulnerability': 0.95,
            'npc_aid_count': 2, 'npc_heal': 35,
        }
        self.rules.update(self.map.get('rules', {}))
        self.puzzle = self.map.get('puzzle', {
            'symbols': ['달', '별', '태양'], 'sequence': ['달', '별', '태양'],
            'clue': '밤을 여는 달, 그 뒤를 따르는 별, 마지막으로 아침을 여는 태양.',
        })
        self.x, self.y = self.position('spawn')
        self.cooldowns = {letter: 0.0 for letter in mbti}
        self.effects = {letter: 0.0 for letter in mbti}
        self.elapsed = 0.0
        self.trap_clock = 0.0
        self.bump = 0.0
        self.invulnerable = 0.0
        self.facing = 'down'
        self.walking = False
        self.hp = self.rules['max_hp']
        self.hits = 0
        self.damage_taken = 0
        self.npc_hp = 50
        self.npc_aid = self.rules['npc_aid_count']
        self.npc_rewarded = False
        self.has_key = False
        self.door_open = 'door' not in self.map
        self.puzzle_open = False
        self.puzzle_input = []
        self.puzzle_hint = False
        self.puzzle_message = '석판의 문장을 읽고 세 문양을 순서대로 누르세요.'
        self.cleared = False
        self.failed = False
        self.result = None
        self.message = '기록관에게 Space로 말을 걸어 던전의 단서를 확인하세요.'

    @property
    def finished(self):
        return self.cleared or self.failed

    def position(self, name):
        return tuple(value*self.tile for value in self.map[name])

    def solid_cell(self, col, row, ignore_door=False):
        rows = self.map['rows']
        if not (0 <= row < len(rows) and 0 <= col < len(rows[0])):
            return True
        if rows[row][col] == '#':
            return True
        if not self.door_open and not ignore_door:
            door_col, door_row = self.map['door']
            return (col, row) == (int(door_col), int(door_row))
        return False

    def near(self, name, distance=85):
        if name not in self.map:
            return False
        px, py = self.position(name)
        length = math.hypot(self.x-px, self.y-py)
        if length > distance:
            return False
        steps = max(1, math.ceil(length/8))
        for step in range(1, steps):
            x = self.x+(px-self.x)*step/steps
            y = self.y+(py-self.y)*step/steps
            if self.solid_cell(int(x//self.tile), int(y//self.tile), name == 'door'):
                return False
        return True

    def active(self, letter):
        return not self.finished and self.effects.get(letter, 0) > 0

    @property
    def speed(self):
        return self.base_speed*(ABILITIES['P']['speed_multiplier'] if self.active('P') else 1)

    def trap_state(self, index):
        if self.active('J'):
            return 'paused'
        offsets = self.map.get('trap_offsets', [])
        offset = offsets[index] if index < len(offsets) else 0
        phase = (self.trap_clock+offset) % self.rules['trap_period']
        if phase < self.rules['trap_warning']:
            return 'warning'
        if phase < self.rules['trap_warning']+self.rules['trap_active']:
            return 'active'
        return 'safe'

    @property
    def trap_on(self):
        return any(self.trap_state(i) == 'active' for i in range(len(self.map['traps'])))

    def blocked(self, x, y):
        for cx in (x-self.radius, x+self.radius):
            for cy in (y-self.radius, y+self.radius):
                if self.solid_cell(int(cx//self.tile), int(cy//self.tile)):
                    return True
        return False

    def update(self, dt, dx=0, dy=0):
        if not math.isfinite(dt) or dt < 0:
            raise ValueError('Frame time must be finite and nonnegative')
        if self.finished:
            return
        if self.puzzle_open:
            self.elapsed += dt
            self.walking = False
            return
        length = math.hypot(dx, dy)
        self.walking = length > 0
        if dx:
            self.facing = 'right' if dx > 0 else 'left'
        elif dy:
            self.facing = 'down' if dy > 0 else 'up'
        if length:
            dx, dy = dx/length, dy/length
        # Small time steps prevent both wall tunneling and skipped trap damage.
        remaining = dt
        while remaining > 1e-9 and not self.finished:
            step = min(remaining, 1/60)
            self.elapsed += step
            self.bump = max(0, self.bump-step)
            self.invulnerable = max(0, self.invulnerable-step)
            if not self.active('J'):
                self.trap_clock += step
            distance = self.speed*step
            if self.blocked(self.x+dx*distance, self.y):
                if dx:
                    self.collide()
            else:
                self.x += dx*distance
            if self.blocked(self.x, self.y+dy*distance):
                if dy:
                    self.collide()
            else:
                self.y += dy*distance
            for index, (tx, ty) in enumerate(self.map['traps']):
                if (self.trap_state(index) == 'active'
                        and abs(self.x-tx*self.tile) < self.radius+16
                        and abs(self.y-ty*self.tile) < self.radius+16):
                    self.take_damage(self.rules['trap_damage'])
            for letter in self.mbti:
                self.cooldowns[letter] = max(0, self.cooldowns[letter]-step)
                self.effects[letter] = max(0, self.effects[letter]-step)
            remaining -= step

    def take_damage(self, amount):
        if self.finished or self.invulnerable > 0:
            return
        damage = min(self.hp, max(0, amount))
        if not damage:
            return
        self.hp -= damage
        self.hits += 1
        self.damage_taken += damage
        self.invulnerable = self.rules['invulnerability']
        self.message = f'가시 함정! 체력 {damage} 감소. 붉은 가시가 내려간 뒤 건너세요.'
        if self.hp == 0:
            self.finish(False)

    def finish(self, cleared):
        if self.finished:
            return
        self.cleared, self.failed = cleared, not cleared
        self.walking = False
        self.puzzle_open = False
        self.effects = dict.fromkeys(self.effects, 0.0)
        self.message = '성격의 시험장 탈출 성공!' if cleared else '체력을 모두 잃었습니다. 다시 도전해 보세요.'
        self.result = {'mbti': self.mbti, 'cleared': cleared, 'time': self.elapsed,
                       'hits': self.hits, 'damage': self.damage_taken}

    def collide(self):
        self.bump = 0.18

    @property
    def objective(self):
        if not self.door_open:
            return '중앙 석판의 문양 퍼즐을 풀어 문을 여세요.'
        if not self.has_key:
            return '동쪽 방에서 황금 열쇠를 찾으세요.'
        return '열쇠를 가지고 북동쪽 포털로 이동하세요.'

    def objective_position(self):
        name = 'exit' if self.has_key else ('key' if self.door_open else 'tablet')
        return self.position(name)

    def use(self, slot):
        if self.finished or self.puzzle_open or not 0 <= slot < len(self.slots):
            return False
        letter, ability = self.slots[slot]
        if self.cooldowns[letter] > 0:
            self.message = f"{ability['name']} 재사용 대기 중"
            return False
        target = {'E': 'npc', 'F': 'npc', 'T': 'tablet'}.get(letter)
        in_range = not target or self.near(target, ability['range'])
        if letter == 'T':
            in_range = in_range or self.near('door', ability['range'])
        if not in_range:
            self.message = '대상에게 가까이 이동하세요. 대기시간은 소모하지 않습니다.'
            return False
        if letter == 'F' and self.npc_hp >= 100:
            self.message = '기록관의 체력이 가득 찼습니다.'
            return False
        self.cooldowns[letter] = ability['cooldown']
        self.effects[letter] = ability['duration']
        self.message = f"{letter} {ability['name']} · {ability['description']}"
        answer = ' · '.join(self.puzzle['sequence'])
        if letter == 'E':
            self.message = f'추가 단서 · 문양은 {answer} 순서. 열쇠는 동쪽 방의 남쪽에 있어요.'
        elif letter == 'T':
            self.puzzle_hint = True
            self.message = f'논리 · 석판의 정답은 {answer} 순서입니다.'
        elif letter == 'F':
            self.npc_hp = min(100, self.npc_hp+ability['heal'])
            self.message = f'공감 · 기록관 체력 {self.npc_hp}/100'
            if self.npc_hp == 100 and not self.npc_rewarded:
                self.npc_aid += 1
                self.npc_rewarded = True
                self.message = '기록관 회복 완료! 감사의 표시로 회복 지원 1회를 더 받았습니다.'
        return True

    def interaction_target(self):
        candidates = []
        for name in ('npc', 'tablet', 'key', 'door', 'exit'):
            if (name == 'key' and self.has_key) or (name == 'door' and self.door_open):
                continue
            distance = 65 if name in ('key', 'exit') else 80
            if self.near(name, distance):
                px, py = self.position(name)
                candidates.append((math.hypot(self.x-px, self.y-py), name))
        return min(candidates)[1] if candidates else None

    @property
    def interaction_prompt(self):
        labels = {'npc': '기록관과 대화 / 회복', 'tablet': '문양 퍼즐 조사',
                  'key': '열쇠 획득', 'door': '잠긴 문 조사', 'exit': '포털 열기'}
        target = self.interaction_target()
        return f'Space · {labels[target]}' if target else ''

    def interact(self):
        if self.finished or self.puzzle_open:
            return
        target = self.interaction_target()
        if target == 'key':
            self.has_key = True
            self.message = '황금 열쇠 획득! 북동쪽 포털에서 Space를 누르세요.'
        elif target == 'exit':
            if self.has_key:
                self.finish(True)
            else:
                self.message = '포털을 열려면 동쪽 방의 황금 열쇠가 필요합니다.'
        elif target in ('tablet', 'door'):
            if self.door_open:
                self.message = '달, 별, 태양의 봉인이 풀렸습니다. 동쪽에서 열쇠를 찾으세요.'
            else:
                self.puzzle_open = True
                self.puzzle_input.clear()
                self.puzzle_message = '석판의 문장을 읽고 세 문양을 순서대로 누르세요.'
                self.walking = False
        elif target == 'npc':
            if self.hp < self.rules['max_hp'] and self.npc_aid > 0:
                healed = min(self.rules['npc_heal'], self.rules['max_hp']-self.hp)
                self.hp += healed
                self.npc_aid -= 1
                self.message = f'기록관이 체력을 {healed} 회복했습니다. 남은 지원 {self.npc_aid}회.'
            elif self.hp < self.rules['max_hp'] and self.npc_aid == 0:
                self.message = '기록관 · 회복 지원을 모두 사용했습니다. 가시가 내려간 틈을 기다려 건너세요.'
            else:
                self.message = '기록관 · 붉은 가시가 내려갈 때 건너세요. 중앙 석판의 문장에 문의 답이 있어요.'
        else:
            self.message = '대상 가까이에서 Space를 누르면 상호작용할 수 있습니다.'

    def submit_symbol(self, symbol):
        if not self.puzzle_open or self.finished:
            return False
        puzzle = self.puzzle
        if symbol not in puzzle['symbols']:
            return False
        self.puzzle_input.append(symbol)
        expected = puzzle['sequence'][:len(self.puzzle_input)]
        if self.puzzle_input != expected:
            self.puzzle_input.clear()
            self.puzzle_message = '순서가 맞지 않습니다. 석판의 문장을 다시 읽어 보세요.'
            return False
        if len(self.puzzle_input) == len(puzzle['sequence']):
            self.door_open = True
            self.puzzle_open = False
            self.message = '봉인 해제! 동쪽 방의 황금 열쇠를 찾으세요.'
        else:
            self.puzzle_message = f'문양 {len(self.puzzle_input)}/{len(puzzle["sequence"])}개가 반응했습니다.'
        return True

    def sprite_index(self):
        row = {'down': 1, 'up': 2, 'left': 3, 'right': 3}[self.facing]
        frame = 3 if self.bump else (1+int(self.elapsed*8) % 2 if self.walking else 0)
        return row, frame
