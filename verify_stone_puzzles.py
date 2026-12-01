"""Check solvability, difficulty, replay persistence and help for all challenges."""
import copy
import itertools
import random
from collections import Counter

from game_model import Game, MAP
from stone_puzzles import neighbors, path_solution, valid_path


def fixture(kind):
    dungeon = copy.deepcopy(MAP)
    dungeon['puzzle']['forced_type'] = kind
    game = Game(dungeon=dungeon)
    game.attuned[0] = game.attuned[2] = True
    game.x, game.y = game.position('tablet')
    game.interact()
    return game


def verify():
    saved = random.getstate()
    original = copy.deepcopy(MAP)
    try:
        for seed in range(20):
            random.seed(seed)
            game = fixture('order')
            solutions = []
            for order in itertools.permutations(game.puzzle['symbols']):
                def holds(condition):
                    kind = condition['kind']
                    if kind == 'at':
                        return order.index(condition['symbol']) == condition['position']-1
                    left, right = order.index(condition['left']), order.index(condition['right'])
                    if kind == 'next':
                        return right-left == 1
                    if kind == 'gap':
                        return right-left == condition['distance']
                    return left < right
                if all(holds(c) for c in game.puzzle['conditions']):
                    solutions.append(list(order))
            assert solutions == [game.puzzle['sequence']]
            assert len(game.puzzle['sequence']) == 6

            game = fixture('path')
            route = path_solution(game.puzzle)
            assert route is not None and valid_path(game.puzzle, route)
            assert not game.puzzle_help() and game.puzzle_assists == 1
            assert not game.connect_rune((game.puzzle['start']+5)%16)
            assert game.connect_rune(route[0])
            assert not game.connect_rune(route[0])
            assert not game.connect_rune(next(i for i in range(16) if i != route[0] and i not in neighbors(route[0])))
            assert game.puzzle_help() and game.puzzle_assists == 0
            assert not game.puzzle_help()
            game.puzzle_open = False
            game.interact()
            assert game.rune_path == [route[0]] and game.puzzle_assists == 0
            assert not game.check_puzzle() and game.puzzle_mistakes == 0
            for index in route[1:]:
                assert game.connect_rune(index)
            assert game.check_puzzle()

            game = fixture('memory')
            assert len(game.puzzle['sequence']) == 8 and len(set(game.puzzle['sequence'])) >= 4
            assert not game.submit_symbol(game.puzzle['sequence'][0])
            assert not game.check_puzzle() and not game.puzzle_help()
            remaining, elapsed, clock = game.memory_remaining, game.elapsed, game.trap_clock
            game.update(0.4)
            assert game.memory_remaining < remaining and game.elapsed > elapsed and game.trap_clock == clock
            remaining = game.memory_remaining
            game.puzzle_open = False
            game.update(0.2)
            game.interact()
            assert game.memory_remaining == remaining  # Closing cannot reroll or restart the preview.
            game.update(remaining+0.01)
            assert game.puzzle_help() and game.memory_interval == 1.25
            game.update(game.memory_remaining+0.01)
            assert game.replay_memory() and game.memory_interval == 0.9
            game.update(game.memory_remaining+0.01)
            assert not game.puzzle_help()
            for symbol in game.puzzle['sequence']:
                assert game.submit_symbol(symbol)
            assert game.check_puzzle()

        random.seed(12345)
        game = fixture('path')
        stack = [[game.puzzle['start']]]
        bad_prefix = None
        while stack and bad_prefix is None:
            prefix = stack.pop()
            for cell in neighbors(prefix[-1]):
                if cell in prefix or (cell == game.puzzle['end'] and len(prefix) != 15):
                    continue
                if cell == game.puzzle['waypoints'][1] and game.puzzle['waypoints'][0] not in prefix:
                    continue
                candidate = prefix+[cell]
                if path_solution(game.puzzle, candidate) is None:
                    bad_prefix = candidate
                    break
                stack.append(candidate)
        assert bad_prefix is not None
        for cell in bad_prefix:
            assert game.connect_rune(cell)
        assert not game.puzzle_help() and game.puzzle_assists == 1
        game.rune_path.pop()
        assert game.puzzle_help() and game.puzzle_assists == 0
        for kind in ('order', 'path', 'memory'):
            game = fixture(kind)
            game.attuned[2] = False
            assert not game.puzzle_help()
            assert not game.check_puzzle()
            assert not game.connect_rune(0)
        kinds = Counter(Game().puzzle['kind'] for _ in range(180))
        assert set(kinds) == {'order', 'path', 'memory'} and min(kinds.values()) > 35
        assert MAP == original
        print('PASS 20 seeds per game: unique rune order, solvable rune paths, memory timing, one-use help and random selection')
    finally:
        random.setstate(saved)


if __name__ == '__main__':
    verify()
