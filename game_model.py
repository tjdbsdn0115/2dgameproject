"""Dungeon rules and state. Coordinates are pixels with a top-left origin."""
import json
import math
from stone_puzzles import TITLES, neighbors, path_solution, valid_path, make_puzzle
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

    def __init__(self, mbti='INTJ', dungeon=None, expedition=None):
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
        self.expedition = expedition or ('trial' if self.rules.get('attunement_required') else 'explore')
        if self.expedition not in ('trial', 'explore'):
            raise ValueError('Unknown expedition mode')
        self.rules['attunement_required'] = self.expedition == 'trial'
        self.puzzle = make_puzzle(self.map.get('puzzle', {
            'symbols': ['달', '별', '태양'], 'sequence': ['달', '별', '태양'],
            'clue': '밤을 여는 달, 그 뒤를 따르는 별, 마지막으로 아침을 여는 태양.',
        }))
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
        self.attuned = [False]*4
        self.ability_uses = {letter: 0 for letter in mbti}
        self.key_revealed = not self.rules.get('attunement_required', False)
        self.door_open = 'door' not in self.map
        self.puzzle_open = False
        self.puzzle_input = []
        self.puzzle_hint = False
        self.puzzle_mistakes = 0
        self.puzzle_lock = 0.0
        self.rune_path = []
        self.memory_remaining = 0.0
        self.memory_interval = 0.9
        self.memory_started = False
        self.puzzle_assists = 1
        self.puzzle_assist_text = ''
        self.puzzle_message = '규칙을 확인하고 풀어 보세요. Enter로 봉인 해제를 시도합니다.'
        self.cleared = False
        self.failed = False
        self.result = None
        self.message = '기록관에게 Space로 말을 걸어 단서를 확인하세요. 내 능력의 사용법은 F1로 언제든 볼 수 있습니다.'
        self.message_location = 'footer'

    @property
    def message(self):
        return self._message

    @message.setter
    def message(self, value):
        self._message = value
        self.message_location = 'center'
        # Identical messages from separate actions still need to be shown again.
        self.message_revision = getattr(self, 'message_revision', 0)+1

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

    def trap_profile(self, index):
        profile = self.map.get('trap_profiles', {}).get(str(index), {})
        if not self.balanced and index in (20, 21):
            return dict(profile, active=1.85)
        return profile

    def trap_state(self, index):
        if self.active('J'):
            return 'paused'
        offsets = self.map.get('trap_offsets', [])
        offset = offsets[index] if index < len(offsets) else 0
        profile = self.trap_profile(index)
        period = profile.get('period', self.rules['trap_period'])
        warning = profile.get('warning', self.rules['trap_warning'])
        active = profile.get('active', self.rules['trap_active'])
        phase = (self.trap_clock+offset) % period
        if phase < warning:
            return 'warning'
        if phase < warning+active:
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
            self.puzzle_lock = max(0, self.puzzle_lock-dt)
            self.memory_remaining = max(0, self.memory_remaining-dt)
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
            self.puzzle_lock = max(0, self.puzzle_lock-step)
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
                    profile = self.trap_profile(index)
                    source = '화염' if profile.get('kind') == 'fire' else '가시'
                    self.take_damage(profile.get('damage', self.rules['trap_damage']), source)
            for letter in self.mbti:
                self.cooldowns[letter] = max(0, self.cooldowns[letter]-step)
                self.effects[letter] = max(0, self.effects[letter]-step)
            self.update_attunement()
            remaining -= step

    def take_damage(self, amount, source='가시'):
        if self.finished or self.invulnerable > 0:
            return
        damage = min(self.hp, max(0, amount))
        if not damage:
            return
        self.hp -= damage
        self.hits += 1
        self.damage_taken += damage
        self.invulnerable = self.rules['invulnerability']
        self.message = f'{source} 함정! 체력 {damage} 감소. 함정이 멈춘 뒤 건너세요.'
        self.message_location = 'footer'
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
                       'hits': self.hits, 'damage': self.damage_taken,
                       'ability_uses': dict(self.ability_uses), 'attuned': list(self.attuned)}
        self.result['puzzle_kind'] = self.puzzle['kind']
        self.result['expedition'] = self.expedition
        self.result['puzzle_title'] = TITLES[self.puzzle['kind']]
        self.result['puzzle_mistakes'] = self.puzzle_mistakes

    def collide(self):
        self.bump = 0.18

    @property
    def balanced(self):
        return self.rules.get('attunement_required', False)

    @property
    def trial_hint(self):
        if not self.attuned[0]:
            return ('기록관 곁에서 1번 소통으로 봉인의 이야기를 들으세요.' if self.mbti[0] == 'E'
                    else '시작 방의 메아리 곁에서 1번 집중을 사용하세요.')
        if not self.attuned[2]:
            return ('중앙 석판 곁에서 3번 논리로 단서를 해석하세요.' if self.mbti[2] == 'T'
                    else '기록관 곁에서 3번 공감으로 치료하고 단서를 받으세요.')
        if not self.door_open:
            return '중앙 석판의 시험을 풀어 문을 여세요.'
        if not self.attuned[1]:
            return ('2번 관찰로 숨겨진 열쇠를 드러내세요.' if self.mbti[1] == 'S'
                    else '2번 직관의 방향을 따라 동쪽 열쇠 가까이로 가세요.')
        if not self.has_key:
            return '드러난 황금 열쇠 가까이에서 Space를 누르세요.'
        if not self.attuned[3]:
            return '4번 능력을 쓰고 출구 아래의 가시 구간을 건너세요.'
        return '네 봉인을 풀었습니다. 열쇠를 가지고 포털로 가세요.'

    def update_attunement(self):
        if not self.balanced:
            return
        if self.active('N') and self.near('key', 140):
            if not self.key_revealed:
                self.key_revealed = self.attuned[1] = True
                self.message = '직관이 숨겨진 열쇠를 찾아냈습니다! 가까이에서 Space로 획득하세요.'
        # The final trial only counts when returning with the key, while the
        # movement skill is actually being used inside the spike passage.
        if self.has_key and (self.active('J') or self.active('P')):
            for tx, ty in self.map.get('escape_trial', []):
                if abs(self.x-tx*self.tile) < 18 and abs(self.y-ty*self.tile) < 18:
                    if not self.attuned[3]:
                        self.attuned[3] = True
                        self.message = '마지막 통과의 봉인이 풀렸습니다. 북쪽 포털로 향하세요!'

    @property
    def objective(self):
        if self.balanced:
            return self.trial_hint
        if not self.door_open:
            return '중앙 석판의 시험을 풀어 문을 여세요.'
        if not self.has_key:
            return '동쪽 방에서 황금 열쇠를 찾으세요.'
        return '열쇠를 가지고 북동쪽 포털로 이동하세요.'

    def objective_position(self):
        if self.balanced and not self.attuned[0]:
            name = 'npc' if self.mbti[0] == 'E' else 'echo'
        elif self.balanced and not self.attuned[2] and self.mbti[2] == 'F':
            name = 'npc'
        else:
            name = 'exit' if self.has_key else ('key' if self.door_open else 'tablet')
        return self.position(name)

    def use(self, slot):
        if self.finished or self.puzzle_open or not 0 <= slot < len(self.slots):
            return False
        letter, ability = self.slots[slot]
        if self.cooldowns[letter] > 0:
            self.message = f"{ability['name']} 재사용 대기 중 · {self.cooldowns[letter]:.1f}초 뒤 다시 사용할 수 있습니다."
            return False
        target = {'E': 'npc', 'F': 'npc', 'T': 'tablet'}.get(letter)
        in_range = not target or self.near(target, ability['range'])
        if letter == 'T':
            in_range = in_range or self.near('door', ability['range'])
        if not in_range:
            target_name = '석판 또는 잠긴 문' if letter == 'T' else '기록관'
            self.message = f"{ability['name']}은 {target_name} 가까이에서 사용하세요. 대기시간은 소모하지 않습니다."
            return False
        if letter == 'F' and self.npc_hp >= 100:
            self.message = '기록관의 체력이 가득 찼습니다.'
            return False
        self.cooldowns[letter] = ability['cooldown']
        self.effects[letter] = ability['duration']
        self.ability_uses[letter] += 1
        self.message = f"{letter} {ability['name']} · {ability['description']}"
        if letter == 'E':
            hint = self.puzzle.get('extra_clue', f"첫 문양은 {self.puzzle['sequence'][0]}입니다.")
            self.message = f'기록관의 추가 단서 · {hint}'
            self.attuned[0] = True
            if self.balanced:
                self.message += ' 소통의 봉인이 깨어났습니다.'
        elif letter == 'I' and self.balanced:
            if self.near('echo', 110):
                self.attuned[0] = True
                self.message = '메아리 속에서 봉인의 흔적을 찾아냈습니다. 집중의 봉인이 깨어났습니다.'
            else:
                self.message = '주변 함정을 감지합니다. 시작 방의 메아리 곁에서 집중하면 봉인의 흔적을 찾을 수 있습니다.'
        elif letter == 'S' and self.balanced:
            self.key_revealed = self.attuned[1] = True
            self.message = '관찰로 함정과 숨겨진 황금 열쇠의 위치를 드러냈습니다. 탐색의 봉인이 풀렸습니다.'
        elif letter == 'T':
            self.puzzle_hint = True
            self.attuned[2] = True
            self.message = f'논리 · {self.puzzle_logic_hint} 석판에서 H로 전용 단서를 한 번 더 활용할 수 있습니다.'
        elif letter == 'F':
            self.npc_hp = min(100, self.npc_hp+ability['heal'])
            self.message = f'공감 · 기록관 체력 {self.npc_hp}/100'
            if self.npc_hp == 100 and not self.npc_rewarded:
                self.npc_aid += 1
                self.npc_rewarded = True
                self.attuned[2] = True
                self.message = '기록관 회복 완료! 감사의 표시로 회복 지원 1회를 더 받았습니다.'
                if self.balanced:
                    self.message += ' 석판의 규칙을 해석했습니다. H로 퍼즐 전용 단서를 한 번 활용할 수 있습니다.'
        self.update_attunement()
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
        labels = {'npc': '기록관과 대화 / 회복', 'tablet': '석판 시험 조사',
                  'key': '열쇠 획득', 'door': '잠긴 문 조사', 'exit': '포털 열기'}
        target = self.interaction_target()
        if target == 'npc':
            tips = []
            if self.mbti[0] == 'E' and not self.attuned[0]:
                tips.append('1번 소통')
            if self.mbti[2] == 'F' and self.npc_hp < 100:
                tips.append('3번 공감')
            return 'Space · 기록관 대화'+(' / '+' · '.join(tips) if tips else ' / 회복')
        if target in ('tablet', 'door') and self.mbti[2] == 'T' and not self.attuned[2]:
            return '3번 논리 · 해석 준비 / Space · 석판 조사'
        return f'Space · {labels[target]}' if target else ''

    def interact(self):
        if self.finished or self.puzzle_open:
            return
        target = self.interaction_target()
        if target == 'key':
            if self.balanced and (not self.door_open or not self.key_revealed):
                self.message = '열쇠가 봉인에 가려져 있습니다. 문을 열고 관찰이나 직관으로 찾아내세요.'
                return
            self.has_key = True
            self.message = '황금 열쇠 획득! 북동쪽 포털에서 Space를 누르세요.'
        elif target == 'exit':
            if self.has_key:
                if self.balanced and not all(self.attuned):
                    self.message = self.trial_hint
                else:
                    self.finish(True)
            else:
                self.message = '포털을 열려면 동쪽 방의 황금 열쇠가 필요합니다.'
        elif target in ('tablet', 'door'):
            if self.door_open:
                self.message = '문양의 봉인이 풀렸습니다. 동쪽에서 열쇠를 찾으세요.'
            else:
                self.puzzle_open = True
                if self.puzzle['kind'] == 'memory' and not self.memory_started:
                    self.replay_memory()
                if not self.puzzle_input and self.puzzle_lock == 0 and self.memory_remaining == 0:
                    self.puzzle_message = '규칙에 맞게 풀고 Enter로 제출하세요. H는 능력 단서입니다.'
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
                self.message = ('기록관 · '+self.trial_hint if self.balanced else
                                '기록관 · 가시는 구간마다 타이밍이 달라요. 중앙 석판의 규칙을 읽고 시험을 해결하세요.')
        else:
            self.message = '대상 가까이에서 Space를 누르면 상호작용할 수 있습니다.'

    @property
    def puzzle_ready(self):
        return not self.balanced or (self.attuned[0] and self.attuned[2])

    @property
    def memory_symbol(self):
        if self.memory_remaining <= 0:
            return None
        elapsed = len(self.puzzle['sequence'])*self.memory_interval-self.memory_remaining
        index = min(len(self.puzzle['sequence'])-1, int(elapsed/self.memory_interval))
        if elapsed % self.memory_interval > self.memory_interval*0.75:
            return None
        return self.puzzle['sequence'][index]

    def replay_memory(self, slow=False):
        if (self.puzzle['kind'] != 'memory' or not self.puzzle_open or
                not self.puzzle_ready or self.puzzle_lock > 0 or self.memory_remaining > 0):
            return False
        self.memory_started = True
        self.memory_interval = 1.25 if slow else 0.9
        self.memory_remaining = len(self.puzzle['sequence'])*self.memory_interval
        self.puzzle_input.clear()
        self.puzzle_message = '문양을 차례로 기억하세요. 모두 사라지면 순서대로 입력하세요.'
        return True

    def connect_rune(self, index):
        if (self.puzzle['kind'] != 'path' or not self.puzzle_open or self.finished or
                not self.puzzle_ready or self.puzzle_lock > 0 or not 0 <= index < 16):
            return False
        if not self.rune_path and index != self.puzzle['start']:
            self.puzzle_message = '시작이라고 적힌 칸부터 연결하세요.'
            return False
        if index in self.rune_path:
            self.puzzle_message = '한 칸은 한 번만 지납니다. Backspace로 마지막 칸을 취소하세요.'
            return False
        if self.rune_path and index not in neighbors(self.rune_path[-1]):
            self.puzzle_message = '현재 칸의 바로 위·아래·왼쪽·오른쪽으로만 연결할 수 있습니다.'
            return False
        first, second = self.puzzle['waypoints']
        if index == second and first not in self.rune_path:
            self.puzzle_message = '룬1을 지난 뒤 룬2로 가세요.'
            return False
        if index == self.puzzle['end'] and len(self.rune_path) != 15:
            self.puzzle_message = '끝 칸은 모든 칸을 지난 뒤 마지막으로 연결하세요.'
            return False
        self.rune_path.append(index)
        self.puzzle_assist_text = ''
        self.puzzle_message = '모든 칸을 연결한 뒤 Enter로 제출하세요. 막히면 Backspace로 되돌리세요.'
        return True

    def puzzle_help(self):
        if (not self.puzzle_open or self.finished or not self.puzzle_ready or
                not self.attuned[2] or
                self.puzzle_assists <= 0 or self.puzzle_lock > 0 or self.memory_remaining > 0):
            return False
        kind = self.puzzle['kind']
        if kind == 'path':
            if not self.rune_path:
                self.puzzle_message = '시작 칸을 먼저 선택한 뒤 H로 다음 칸의 단서를 받으세요.'
                return False
            route = path_solution(self.puzzle, self.rune_path)
            if route is None:
                self.puzzle_message = '이 경로는 끝까지 연결되지 않습니다. Backspace로 경로를 되돌린 뒤 다시 시도하세요.'
                return False
            if len(self.rune_path) == 16:
                return False
            self.puzzle_assist_text = f'다음은 {route[len(self.rune_path)]+1}번 칸으로 연결해 보세요.'
        elif kind == 'memory':
            self.puzzle_assist_text = '첫 두 문양: '+' · '.join(self.puzzle['sequence'][:2])
            self.replay_memory(slow=True)
        else:
            self.puzzle_assist_text = f"해석한 단서: 네 번째 칸은 {self.puzzle['sequence'][3]}입니다."
        self.puzzle_assists -= 1
        return True

    def submit_symbol(self, symbol):
        if not self.puzzle_open or self.finished:
            return False
        if self.puzzle['kind'] == 'path' or self.memory_remaining > 0:
            return False
        if self.puzzle_lock > 0:
            self.puzzle_message = '봉인이 잠겨 있습니다. 잠시 기다린 뒤 다시 시도하세요.'
            return False
        if symbol not in self.puzzle['symbols']:
            return False
        if len(self.puzzle_input) >= len(self.puzzle['sequence']):
            self.puzzle_message = '배치를 모두 입력했습니다. Enter로 정답을 확인하세요.'
            return False
        if self.puzzle.get('conditions') and symbol in self.puzzle_input:
            self.puzzle_message = '각 문양은 한 번씩 사용합니다. Backspace로 마지막 입력을 지울 수 있습니다.'
            return False
        self.puzzle_input.append(symbol)
        self.puzzle_message = '아직 봉인은 반응하지 않습니다. 모두 배치하고 Enter로 제출하세요.'
        return True

    @property
    def puzzle_logic_hint(self):
        return self.puzzle.get('logic_hint', f"첫 문양은 {self.puzzle['sequence'][0]}입니다.")

    @property
    def puzzle_clues(self):
        if not self.puzzle.get('conditions'):
            return [self.puzzle['clue']]
        clues = []
        for condition in self.puzzle['conditions']:
            kind = condition['kind']
            if kind == 'at':
                clues.append(f"{condition['symbol']} 문양은 {condition['position']}번째 칸에 놓인다.")
            elif kind == 'next':
                clues.append(f"{condition['left']} 문양의 바로 오른쪽은 {condition['right']}이다.")
            elif kind == 'gap':
                clues.append(f"{condition['left']} 문양은 {condition['right']}보다 {condition['distance']}칸 왼쪽이다.")
            else:
                clues.append(f"{condition['left']} 문양은 {condition['right']}보다 왼쪽에 놓인다.")
        if self.balanced and not self.attuned[2]:
            clues[-1] = ('마지막 단서: 석판 근처에서 3번 논리로 해석하세요.' if self.mbti[2] == 'T'
                         else '마지막 단서: 3번 공감으로 기록관을 치료하세요.')
        return clues

    def check_puzzle(self):
        if not self.puzzle_open or self.finished or self.puzzle_lock > 0:
            return False
        if self.memory_remaining > 0:
            self.puzzle_message = '문양이 모두 나타난 뒤 기억한 순서를 입력하세요.'
            return False
        if self.balanced and (not self.attuned[0] or not self.attuned[2]):
            self.puzzle_message = self.trial_hint
            return False
        if self.puzzle['kind'] == 'path' and len(self.rune_path) != 16:
            self.puzzle_message = f'아직 {16-len(self.rune_path)}칸이 남았습니다. 모든 칸을 잇고 끝 칸에서 마치세요.'
            return False
        if self.puzzle['kind'] != 'path' and len(self.puzzle_input) != len(self.puzzle['sequence']):
            self.puzzle_message = '문양을 모두 배치한 뒤 제출하세요.'
            return False
        correct = valid_path(self.puzzle, self.rune_path) if self.puzzle['kind'] == 'path' else self.puzzle_input == self.puzzle['sequence']
        if not correct:
            self.puzzle_input.clear()
            self.puzzle_mistakes += 1
            if self.puzzle['kind'] == 'path':
                self.rune_path.clear()
                self.puzzle_assist_text = ''
            self.puzzle_lock = min(6.0, self.puzzle.get('mistake_delay', 3.0)+0.5*(self.puzzle_mistakes-1))
            self.puzzle_message = '봉인이 응답하지 않습니다. 규칙과 단서를 다시 확인하세요.'
            return False
        self.door_open = True
        self.puzzle_open = False
        self.message = '봉인 해제! 동쪽 방의 황금 열쇠를 찾으세요.'
        return True

    def sprite_index(self):
        row = {'down': 1, 'up': 2, 'left': 3, 'right': 3}[self.facing]
        frame = 3 if self.bump else (1+int(self.elapsed*8) % 2 if self.walking else 0)
        return row, frame
