"""Exercise complete runs through normal movement and interaction for all 16 types."""
import copy
import itertools
import json
import math
from collections import deque

from game_model import ABILITIES, MAP, PAIRS, ROOT, Game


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


def complete_run(mbti):
    game = Game(mbti)
    assert game.blocked(*game.position('door'))
    walk_to(game, game.map['npc'])
    game.interact()
    assert '기록관' in game.message
    walk_to(game, game.map['tablet'])
    game.interact()
    assert game.puzzle_open
    clock, elapsed = game.trap_clock, game.elapsed
    game.update(0.3, 1, 0)
    assert game.trap_clock == clock and game.elapsed > elapsed
    assert not game.submit_symbol(game.puzzle['sequence'][-1])
    assert not game.puzzle_input and not game.door_open
    for symbol in game.puzzle['sequence']:
        assert game.submit_symbol(symbol)
    assert game.door_open and not game.blocked(*game.position('door'))
    walk_to(game, game.map['key'])
    game.interact()
    assert game.has_key
    walk_to(game, game.map['exit'])
    game.interact()
    assert game.cleared and not game.failed and game.hits == 0
    assert game.result['mbti'] == mbti and game.result['damage'] == 0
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
    assert game.hp == 80 and game.hits == 1
    game.update(0.5)
    assert game.hp == 80 and game.hits == 1
    game.update(40)
    assert game.failed and game.hp == 0 and game.damage_taken == 100
    frozen = game.elapsed
    game.update(10)
    assert game.elapsed == frozen
    fresh = Game(game.mbti)
    assert fresh.hp == 100 and fresh.hits == 0 and not fresh.has_key
    assert not fresh.door_open and not fresh.puzzle_open
    assert fresh.npc_aid == 2 and all(value == 0 for value in fresh.effects.values())
    # Basic NPC healing is available to both E and I, and has limited supplies.
    for mbti in ('ISTJ', 'ESTJ'):
        game = Game(mbti)
        game.x, game.y = game.position('npc')
        game.hp = 10
        game.interact()
        game.interact()
        assert game.hp == 80 and game.npc_aid == 0
        game.interact()
        assert game.hp == 80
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
    assert game.use(2) and game.npc_hp == 75
    game.update(ABILITIES['F']['cooldown']+0.1)
    assert game.use(2) and game.npc_hp == 100 and game.npc_aid == 3
    game.update(ABILITIES['F']['cooldown']+0.1)
    assert not game.use(2) and game.npc_aid == 3 and game.cooldowns['F'] == 0
    # P returns to the base speed and T supplies the shared puzzle's hint.
    game = Game('ENTP')
    assert game.use(3) and game.speed == 240
    game.update(3.1)
    assert game.speed == 150
    game.x, game.y = game.position('tablet')
    assert game.use(2) and game.puzzle_hint


def verify():
    verify_rules()
    runs = []
    for letters in itertools.product(*PAIRS):
        game = complete_run(''.join(letters))
        runs.append(game.result)
        print(f"PASS {game.mbti} clear without abilities: {game.elapsed:.2f}s, hits={game.hits}")
    report = {
        'scope': '고정 던전의 규칙·기본 이동·상호작용 자동 검증',
        'method': '타일 경로를 따라 실제 이동하고 안전 주기를 기다린 뒤 퍼즐·열쇠·출구와 상호작용',
        'runs_without_abilities': runs,
        'passed': ['16개 유형의 능력 없는 기본 경로 클리어', '함정 피해·무적 시간·실패·재시작',
                   '잠긴 문 양방향 충돌·벽 너머 상호작용 차단', '잘못된 퍼즐 입력·단서·봉인 해제',
                   'NPC 기본 회복·지원 횟수·공감 보상', '계획의 함정 정지·적응 종료·능력 거리 제한'],
        'limits': ['자동 경로 검증이며 사람의 난이도·밸런스 평가는 별도'],
    }
    (ROOT/'output/gameplay_verification.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print('PASS complete dungeon rules and all 16 combinations')


if __name__ == '__main__':
    verify()
