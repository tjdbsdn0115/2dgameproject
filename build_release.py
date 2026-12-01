"""Package the runnable source game, without private builds, slides or user saves."""
import hashlib
import json
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RUNTIME = ('main.py', 'game_model.py', 'logo_mode.py', 'title_mode.py', 'selection_mode.py',
           'puzzle_mode.py', 'stone_puzzles.py', 'result_mode.py', 'message_overlay.py',
           'player_guide.py', 'records_store.py', 'run_game.bat', 'install_game.bat',
           'requirements.txt', 'README_GAME.txt')


def build():
    files = [ROOT/name for name in RUNTIME]
    files += sorted(path for folder in ('assets', 'data') for path in (ROOT/folder).rglob('*') if path.is_file())
    manifest = {'version': '1.0', 'date': '2026-11-30', 'runtime': 'Windows · Python 3 · pico2d',
                'files': {path.relative_to(ROOT).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
                          for path in files}}
    out = ROOT/'output/MBTI_Dungeon_Complete.zip'
    out.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(out, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
        for path in files:
            archive.write(path, 'MBTI_Dungeon/'+path.relative_to(ROOT).as_posix())
        archive.writestr('MBTI_Dungeon/release_manifest.json', json.dumps(manifest, ensure_ascii=False, indent=2))
    with zipfile.ZipFile(out) as archive:
        assert archive.testzip() is None
        assert not any('/saves/' in name or '/.git/' in name or '/.build/' in name for name in archive.namelist())
    (out.with_suffix('.sha256')).write_text(hashlib.sha256(out.read_bytes()).hexdigest()+'  '+out.name+'\n', encoding='utf-8')
    print(f'Packaged {len(files)} runtime files: {out} ({out.stat().st_size/1024/1024:.1f} MB)')
    return out


if __name__ == '__main__':
    build()
