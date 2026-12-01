"""Random stone challenges with solvable rune paths."""
import random
from functools import lru_cache


TITLES = {'order': '문양의 서약', 'path': '룬을 잇는 길', 'memory': '메아리의 기억'}


def neighbors(index):
    row, col = divmod(index, 4)
    result = []
    for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        r, c = row+dr, col+dc
        if 0 <= r < 4 and 0 <= c < 4:
            result.append(r*4+c)
    return result


@lru_cache(maxsize=1)
def rune_paths():
    paths = []
    def visit(path, used):
        if len(path) == 16:
            paths.append(tuple(path))
            return
        for cell in neighbors(path[-1]):
            if cell not in used:
                visit(path+[cell], used | {cell})
    for start in (0, 3, 12, 15):
        visit([start], {start})
    return tuple(paths)


def path_solution(puzzle, prefix=()):
    prefix = tuple(prefix)
    for path in rune_paths():
        if path[0] != puzzle['start'] or path[-1] != puzzle['end'] or path[:len(prefix)] != prefix:
            continue
        first, second = puzzle['waypoints']
        if path.index(first) < path.index(second):
            return path
    return None


def valid_path(puzzle, path):
    if len(path) != 16 or len(set(path)) != 16 or any(not 0 <= cell < 16 for cell in path):
        return False
    return (path[0] == puzzle['start'] and path[-1] == puzzle['end'] and
            all(b in neighbors(a) for a, b in zip(path, path[1:])) and
            path.index(puzzle['waypoints'][0]) < path.index(puzzle['waypoints'][1]))


def make_puzzle(config):
    puzzle = dict(config)
    if not config.get('types'):
        if config.get('variants'):
            puzzle.update(random.choice(config['variants']))
        puzzle['kind'] = 'order'
        return puzzle
    kind = config.get('forced_type') or random.choice(config['types'])
    puzzle['kind'] = kind
    puzzle['conditions'] = []
    symbols = ['달', '별', '태양', '불꽃', '왕관', '검']
    if kind == 'order':
        order = random.sample(symbols, 6)
        puzzle.update(symbols=symbols, sequence=order, conditions=[
            {'kind': 'at', 'symbol': order[2], 'position': 3},
            {'kind': 'gap', 'left': order[0], 'right': order[2], 'distance': 2},
            {'kind': 'next', 'left': order[0], 'right': order[1]},
            {'kind': 'next', 'left': order[3], 'right': order[4]},
            {'kind': 'before', 'left': order[4], 'right': order[5]},
        ], logic_hint=f'첫 두 문양은 {order[0]}, {order[1]}입니다.',
            extra_clue=f'{order[5]} 문양은 마지막 칸에 놓입니다.')
    elif kind == 'path':
        route = random.choice(rune_paths())
        puzzle.update(start=route[0], end=route[-1], waypoints=[route[5], route[10]],
                      logic_hint='시작부터 룬1, 룬2를 순서대로 지나 끝까지 모든 칸을 연결하세요.',
                      extra_clue='대각선으로는 갈 수 없습니다. 막히면 Backspace로 한 칸 되돌릴 수 있습니다.')
    elif kind == 'memory':
        sequence = []
        while len(set(sequence)) < 4:
            sequence = []
            for _ in range(8):
                sequence.append(random.choice([s for s in symbols[:5] if not sequence or s != sequence[-1]]))
        puzzle.update(symbols=symbols[:5], sequence=sequence,
                      logic_hint='여덟 문양을 앞뒤 네 개씩 나누어 기억해 보세요.',
                      extra_clue='같은 문양이 다시 나올 수 있습니다. R로 다시 볼 수 있지만 그 시간도 기록에 포함됩니다.')
    else:
        raise ValueError(f'Unknown puzzle kind: {kind}')
    return puzzle
