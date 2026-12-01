"""Exercise complete runs through normal movement and interaction for all 16 types."""
import copy
import itertools
import json
import math
from collections import deque

from game_model import ABILITIES, MAP, PAIRS, ROOT, Game
from stone_puzzles import path_solution


def path_to(game, destination):
    start = (int(game.x//game.tile), int(game.y//game.tile))
    goal = tuple(int(value) for value in destination)
    parents = {start: None}
    queue = deque([start])
    while queue:
        node = queue.popleft()
        if node == goal:
            path = []
            while parents[node] is not None:
                path.append(node)
                node = parents[node]
            return list(reversed(path))
        col, row = node
        for dc, dr in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            neighbor = (col+dc, row+dr)
            if neighbor not in parents and not game.solid_cell(*neighbor):
                parents[neighbor] = node
                queue.append(neighbor)
    raise AssertionError(f'No route to {goal}')


def walk_segment(game, nodes):
    for col, row in nodes:
        tx, ty = (col+0.5)*game.tile, (row+0.5)*game.tile
        for _ in range(200):
            dx, dy = tx-game.x, ty-game.y
            distance = math.hypot(dx, dy)
            if distance < 0.01:
                break
            previous = (game.x, game.y)
            game.update(min(1/60, distance/game.speed), dx/distance, dy/distance)
            assert not game.finished and previous != (game.x, game.y), 'Movement got stuck'
        else:
            raise AssertionError('Movement did not reach a tile center')


def walk_to(game, destination):
    nodes = path_to(game, destination)
    trap_tiles = {(int(x), int(y)) for x, y in game.map['traps']}
    while nodes:
        count = 1
        # Cross a trap and reach the following safe tile during one safe window.
        while count <= len(nodes) and nodes[count-1] in trap_tiles:
            count += 1
        segment = nodes[:count]
        for _ in range(150):
            preview = copy.deepcopy(game)
            walk_segment(preview, segment)
            if preview.hits == game.hits:
                break
            game.update(0.04)
            assert not game.finished
        else:
            raise AssertionError('No safe crossing window')
        walk_segment(game, segment)
        del nodes[:count]


def complete_run(mbti, dungeon=None):
    game = Game(mbti, dungeon)
    assert game.blocked(*game.position('door'))
    walk_to(game, game.map['npc'])
    game.interact()
    assert '기록관' in game.message
    if mbti[0] == 'I':
        walk_to(game, game.map['echo'])
    assert game.use(0) and game.attuned[0]
    if mbti[2] == 'F':
        walk_to(game, game.map['npc'])
        assert game.use(2) and game.attuned[2]
    walk_to(game, game.map['tablet'])
    if mbti[2] == 'T':
        assert game.use(2) and game.attuned[2]
    game.interact()
    assert game.puzzle_open
    clock, elapsed = game.trap_clock, game.elapsed
    game.update(0.3, 1, 0)
    assert game.trap_clock == clock and game.elapsed > elapsed
    if game.puzzle['kind'] == 'path':
        assert not game.check_puzzle() and game.puzzle_mistakes == 0
        route = path_solution(game.puzzle)
        assert game.connect_rune(route[0])
        assert not game.connect_rune(route[0])
        game.puzzle_open = False
        game.interact()
        assert game.rune_path == [route[0]]
        assert game.puzzle_help() and game.puzzle_assists == 0
        assert not game.puzzle_help()
        for index in route[1:]:
            assert game.connect_rune(index)
    else:
        if game.puzzle['kind'] == 'memory':
            game.update(game.memory_remaining+0.01)
        for symbol in reversed(game.puzzle['sequence']):
            assert game.submit_symbol(symbol)
        assert not game.door_open and not game.check_puzzle()
        assert not game.puzzle_input and game.puzzle_lock == 3
        hp = game.hp
        assert not game.puzzle_help()
        game.puzzle_open = False
        game.interact()
        assert game.puzzle_lock == 3 and game.puzzle_open
        game.update(3.01)
        assert game.puzzle_lock == 0 and game.hp == hp
        assert game.puzzle_help() and game.puzzle_assists == 0
        if game.puzzle['kind'] == 'memory':
            game.update(game.memory_remaining+0.01)
        assert not game.puzzle_help()
        for symbol in game.puzzle['sequence']:
            assert game.submit_symbol(symbol)
    assert not game.door_open and game.check_puzzle()
    assert game.door_open and not game.blocked(*game.position('door'))
    walk_to(game, game.map['key'])
    assert game.use(1) and game.key_revealed and game.attuned[1]
    game.interact()
    assert game.has_key
    walk_to(game, (17, 6))
    # Wait on safe ground before casting P so its effect covers the tight lane.
    if mbti[3] == 'P':
        for _ in range(150):
            preview = copy.deepcopy(game)
            assert preview.use(3)
            walk_segment(preview, [(17, 5), (17, 4)])
            if preview.hits == game.hits and preview.attuned[3]:
                break
            game.update(0.04)
        else:
            raise AssertionError('No safe dash window')
    assert game.use(3)
    walk_to(game, game.map['exit'])
    game.interact()
    assert game.cleared and not game.failed and game.hits == 0
    assert game.result['mbti'] == mbti and game.result['damage'] == 0
    assert all(game.attuned) and all(count >= 1 for count in game.ability_uses.values())
    snapshot = (game.x, game.y, game.elapsed, dict(game.result))
    game.update(10, -1, -1)
    game.interact()
    assert not game.use(0)
    assert snapshot == (game.x, game.y, game.elapsed, game.result)
    return game


def verify_rules():
    game = Game()
    game.x, game.y = game.position('exit')
    game.interact()
    assert not game.finished and not game.has_key
    # Interactions cannot pass through the closed gate or stone walls.
    game.x, game.y = 12.5*48, 6.5*48
    assert not game.near('key', 1000)
    assert game.near('door')
    for direction in (-1, 1):
        game.x = (12.5 if direction == 1 else 14.5)*48
        game.y = 6.5*48
        game.update(0.5, direction, 0)
        assert not game.blocked(game.x, game.y)
        assert int(game.x//48) != 13
    # Standing still on an active trap must deal damage and eventually fail.
    game = Game()
    game.x, game.y = (value*48 for value in game.map['traps'][0])
    game.trap_clock = game.rules['trap_warning']+0.05
    game.update(0.02)
    assert game.hp == 70 and game.hits == 1
    game.update(0.5)
    assert game.hp == 70 and game.hits == 1
    game.update(40)
    assert game.failed and game.hp == 0 and game.damage_taken == 100
    frozen = game.elapsed
    game.update(10)
    assert game.elapsed == frozen
    fresh = Game(game.mbti)
    assert fresh.hp == 100 and fresh.hits == 0 and not fresh.has_key
    assert not fresh.door_open and not fresh.puzzle_open
    assert fresh.npc_aid == 1 and all(value == 0 for value in fresh.effects.values())
    # Basic NPC healing is available to both E and I, and has limited supplies.
    for mbti in ('ISTJ', 'ESTJ'):
        game = Game(mbti)
        game.x, game.y = game.position('npc')
        game.hp = 10
        game.interact()
        game.interact()
        assert game.hp == 35 and game.npc_aid == 0
        game.interact()
        assert game.hp == 35
    # J pauses the actual trap clock and prevents damage, including while still.
    game = Game('INTJ')
    game.x, game.y = (value*48 for value in game.map['traps'][0])
    game.trap_clock = 0.75
    assert game.use(3)
    clock = game.trap_clock
    game.update(2.5)
    assert game.trap_clock == clock and game.hp == 100
    assert all(game.trap_state(i) == 'paused' for i in range(len(game.map['traps'])))
    game.x, game.y = game.position('spawn')
    game.update(1)
    assert not game.active('J') and game.trap_clock > clock
    # Invalid targets do not consume cooldowns; F's additional support is awarded once.
    game = Game('ENFP')
    game.x, game.y = game.position('key')
    assert not game.use(0) and game.cooldowns['E'] == 0
    assert not game.use(2) and game.cooldowns['F'] == 0
    game.x, game.y = game.position('npc')
    assert game.use(2) and game.npc_hp == 100 and game.npc_aid == 2
    game.update(ABILITIES['F']['cooldown']+0.1)
    assert not game.use(2) and game.npc_aid == 2 and game.cooldowns['F'] == 0
    # P returns to the base speed and T supplies the shared puzzle's hint.
    game = Game('ENTP')
    assert game.use(3) and game.speed == 240
    game.update(3.1)
    assert game.speed == 150
    game.x, game.y = game.position('tablet')
    assert game.use(2) and game.puzzle_hint
    assert game.puzzle_logic_hint == game.puzzle['logic_hint']
    game = Game('ESTJ')
    game.x, game.y = game.position('npc')
    assert game.use(0) and game.puzzle['extra_clue'] in game.message


def verify_added_traps():
    game = Game()
    assert len(game.map['traps']) == 34
    assert len(set(map(tuple, game.map['traps']))) == 34
    protected = {tuple(game.map[name]) for name in ('spawn', 'npc', 'tablet', 'key', 'exit', 'door')}
    for index, (tx, ty) in enumerate(game.map['traps']):
        assert not game.solid_cell(int(tx), int(ty)) and (tx, ty) not in protected
        profile = game.trap_profile(index)
        assert profile.get('period', game.rules['trap_period']) > (
            profile.get('warning', game.rules['trap_warning'])+
            profile.get('active', game.rules['trap_active']))
    fire_indices = [i for i in range(34) if game.trap_profile(i).get('kind') == 'fire']
    assert len(fire_indices) == 4
    for index in fire_indices:
        game = Game()
        game.x, game.y = (value*game.tile for value in game.map['traps'][index])
        profile = game.trap_profile(index)
        game.trap_clock = (profile['warning']+0.1-game.map['trap_offsets'][index]) % profile['period']
        game.update(0.01)
        assert game.hp == 76 and game.hits == 1 and '화염' in game.message
        game = Game('INTJ')
        game.x, game.y = (value*game.tile for value in game.map['traps'][index])
        assert game.use(3)
        game.update(2.5)
        assert game.hp == 100 and game.trap_state(index) == 'paused'


def verify_puzzle_penalties():
    dungeon = copy.deepcopy(MAP)
    dungeon['puzzle'].pop('types')
    game = Game(dungeon=dungeon)
    game.x, game.y = game.position('tablet')
    game.attuned[0] = game.attuned[2] = True
    game.interact()
    assert not game.check_puzzle() and game.puzzle_mistakes == 0
    first = game.puzzle['sequence'][0]
    assert game.submit_symbol(first) and not game.submit_symbol(first)
    assert game.puzzle_input == [first]
    game.puzzle_input.clear()
    for attempt in range(8):
        for symbol in reversed(game.puzzle['sequence']):
            assert game.submit_symbol(symbol)
        assert not game.check_puzzle()
        assert game.puzzle_lock == min(6, 3+attempt*0.5)
        assert not game.check_puzzle()
        game.puzzle_open = False
        game.update(0.25)
        remaining = game.puzzle_lock
        game.interact()
        assert game.puzzle_lock == remaining
        game.update(remaining+0.01)
    assert game.puzzle_mistakes == 8 and game.hp == 100
    # Different rows/columns and the exit lane use distinct trap timings.
    game = Game()
    assert game.trap_state(0) != game.trap_state(10)
    game.trap_clock = 2.0
    assert game.trap_state(0) == 'safe' and game.trap_state(20) == 'active'
    game.trap_clock = 2.8
    assert game.trap_state(0) == 'warning' and game.trap_state(20) == 'warning'
    # Each obstacle is mandatory: no route can bypass the two central lanes
    # or the final lane, even after the gate has opened.
    for lane in (range(10), range(10, 20), range(20, 22)):
        dungeon = copy.deepcopy(MAP)
        rows = [list(row) for row in dungeon['rows']]
        for index in lane:
            col, row = (int(value) for value in dungeon['traps'][index])
            rows[row][col] = '#'
        dungeon['rows'] = [''.join(row) for row in rows]
        blocked_game = Game(dungeon=dungeon)
        blocked_game.door_open = True
        try:
            path_to(blocked_game, dungeon['exit'])
        except AssertionError:
            pass
        else:
            raise AssertionError('A mandatory trap lane can be bypassed')


def verify_attunement_requirements():
    for letters in itertools.product(*PAIRS):
        game = Game(''.join(letters))
        game.x, game.y = game.position('tablet')
        game.interact()
        for symbol in game.puzzle['sequence']:
            game.submit_symbol(symbol)
        assert not game.check_puzzle() and not game.door_open
        game.puzzle_open = False
        game.x, game.y = game.position('key')
        game.interact()
        assert not game.has_key and not game.key_revealed
        for omitted in range(4):
            game.attuned = [True]*4
            game.attuned[omitted] = False
            game.has_key = True
            game.x, game.y = game.position('exit')
            game.interact()
            assert not game.finished, 'An uncompleted trial was bypassed'
        game = Game(''.join(letters))
        assert game.use(3) and not game.attuned[3]
        game.has_key = True
        game.update(0.05)
        assert not game.attuned[3], 'Casting away from the passage must not count'
    game = Game('INFP')
    assert game.use(0) and not game.attuned[0]
    assert game.use(1) and not game.key_revealed
    game.x, game.y = game.position('key')
    game.effects['N'] = 0
    game.update(0.01)
    assert not game.key_revealed, 'Expired intuition must not find the key'
    game = Game('ISTJ')
    game.x, game.y = 6.5*48, 4.5*48
    assert game.use(0) and not game.attuned[0], 'Echo cannot be sensed through a wall'


def verify():
    verify_rules()
    verify_added_traps()
    verify_attunement_requirements()
    runs = []
    original = copy.deepcopy(MAP)
    for variant_index, kind in enumerate(MAP['puzzle']['types']):
        dungeon = copy.deepcopy(MAP)
        dungeon['puzzle']['forced_type'] = kind
        for letters in itertools.product(*PAIRS):
            game = complete_run(''.join(letters), dungeon)
            runs.append(dict(game.result, puzzle_variant=variant_index+1))
        print(f"PASS {kind}: all 16 types clear using all four abilities")
    assert MAP == original
    verify_puzzle_penalties()
    report = {
        'scope': '고정 던전의 규칙·기본 이동·상호작용 자동 검증',
        'method': '타일 경로를 따라 실제 이동하고 안전 주기를 기다린 뒤 퍼즐·열쇠·출구와 상호작용',
        'runs_with_all_four_abilities': runs,
        'passed': ['퍼즐 3종 × 16개 유형의 네 능력 활용·무피해 클리어', '함정 피해·무적 시간·실패·재시작',
                   '잠긴 문 양방향 충돌·벽 너머 상호작용 차단', '퍼즐 해의 유일성·중복 차단·전체 제출·재시도 잠금',
                   'NPC 기본 회복·지원 횟수·공감 보상', '계획의 함정 정지·적응 종료·능력 거리 제한',
                   '함정 34개 배치·화염 4개의 피해·계획으로 화염 정지',
                   '능력 미사용·봉인 누락·잘못된 위치의 능력 사용으로 탈출 우회 불가'],
        'limits': ['자동 경로 검증이며 사람의 난이도·밸런스 평가는 별도'],
    }
    (ROOT/'output/gameplay_verification.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print('PASS complete dungeon rules and all 16 combinations')


if __name__ == '__main__':
    verify()
