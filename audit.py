"""Local Git audit report for the third project presentation.

The course guide names audit.py but its original script was not supplied.
This implementation reads real commits from HEAD; it does not invent history.
Run: python audit.py  (or --no-open for automated generation).
"""
import argparse
from collections import Counter
from datetime import date, datetime, timedelta, timezone
import html
import json
from pathlib import Path
import subprocess
import webbrowser

ROOT = Path(subprocess.check_output(
    ['git', '-C', str(Path(__file__).resolve().parent), 'rev-parse', '--show-toplevel'],
    encoding='utf-8').strip())
KST = timezone(timedelta(hours=9))
COMMIT_DISPLAY_LIMIT = 50


def git(*args):
    return subprocess.check_output(['git', '-C', str(ROOT), *args], encoding='utf-8').strip()


def read_commits(ref, as_of):
    result = []
    for line in git('log', ref, '--format=%H%x1f%aI%x1f%an%x1f%s').splitlines():
        sha, timestamp, author, subject = line.split('\x1f', 3)
        day = datetime.fromisoformat(timestamp).astimezone(KST).date()
        if day <= as_of:
            result.append({'sha': sha, 'date': day.isoformat(), 'authored_at': timestamp,
                           'author': author, 'subject': subject})
    return result


def original_history(metadata, as_of):
    """Keep the archived original dates separate from reconstructed commits."""
    ref = metadata['original_head']
    try:
        git('cat-file', '-e', ref+'^{commit}')
        commits = read_commits(ref, as_of)
        source = '보관한 원본 Git 커밋 객체'
    except subprocess.CalledProcessError:
        export = json.loads((ROOT/'output/original_git_history.json').read_text(encoding='utf-8'))
        if export['head'] != ref:
            raise ValueError('원본 이력 스냅샷의 HEAD가 세분화 근거와 다릅니다.')
        commits = [c for c in export['commits'] if date.fromisoformat(c['date']) <= as_of]
        source = '원본 Git 객체에서 내보낸 보관 스냅샷'
    counts = Counter(c['date'] for c in commits)
    days = [(date(2026, 11, 23)+timedelta(days=i)).isoformat() for i in range(7)
            if date(2026, 11, 23)+timedelta(days=i) <= as_of]
    return {'head': ref, 'backup_branch': metadata['original_history_backup'],
            'source': source, 'total_commits': len(commits),
            'commits': commits,
            'requested_daily': [{'date': d, 'commits': counts[d]} for d in days],
            'requested_commits': [c for c in commits if c['date'] in days]}


def collect(as_of):
    commits = read_commits('HEAD', as_of)
    first = min(date.fromisoformat(c['date']) for c in commits)
    last = max(date.fromisoformat(c['date']) for c in commits)
    end = max(last, as_of)
    counts = Counter(c['date'] for c in commits)
    days = [(first+timedelta(days=i)).isoformat() for i in range((end-first).days+1)]
    try:
        remote = git('remote', 'get-url', 'origin')
    except subprocess.CalledProcessError:
        remote = ''
    history_path = ROOT/'output/commit_history_reorganization.json'
    history = None
    archived = None
    if history_path.exists():
        history = json.loads(history_path.read_text(encoding='utf-8'))
        archived = original_history(history, as_of)
        segment = set(git('rev-list', f"{history['base']}..HEAD").splitlines())
        original_ids = {c['sha'] for c in archived['commits']}
        restored_originals = segment & original_ids
        segment -= original_ids
        history = {key: history[key] for key in (
            'base', 'original_head', 'original_history_backup', 'working_files_backup',
            'reconstructed_at', 'historical_dates_fabricated', 'source_changes_reconstructed')}
        history['commits'] = [c for c in commits if c['sha'] in segment]
        history['count'] = len(history['commits'])
        history['restored_original_commit_count'] = len(restored_originals)
    return {'as_of': as_of.isoformat(), 'branch': git('branch', '--show-current'),
            'head': git('rev-parse', 'HEAD'), 'remote': remote,
            'generated_at': datetime.now(KST).isoformat(), 'history_reorganization': history,
            'original_history': archived,
            'original_history_in_main': bool(archived) and all(
                c['sha'] in {entry['sha'] for entry in commits} for c in archived['commits']),
            'start_date': first.isoformat(), 'last_commit_date': last.isoformat(),
            'development_days': (as_of-first).days+1, 'commit_span_days': (last-first).days+1,
            'total_commits': len(commits),
            'active_days': len(counts), 'daily': [{'date': d, 'commits': counts[d]} for d in days],
            'working_tree_dirty': bool(git('status', '--porcelain')),
            'definition': 'HEAD에서 도달 가능한 고유 커밋, 작성일을 한국 시간으로 변환. 보존한 원본 이력과 재구성 커밋을 모두 포함하므로 작업 건수와 다릅니다. 기간은 최초 커밋부터 보고서 기준일까지 양 끝날을 포함.',
            'source_note': '교수님 원본 audit.py가 제공되지 않아 작성한 로컬 집계 도구. 실제 Git 이력만 사용.',
            'commits': commits}


def svg_chart(data):
    rows = data['daily']
    width, height, left, top, bottom = 1120, 310, 52, 20, 55
    plot_h = height-top-bottom
    peak = max(r['commits'] for r in rows) or 1
    step = (width-left-20)/len(rows)
    pieces = [f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="일별 커밋 그래프">']
    for tick in sorted({0, (peak+1)//2, peak}):
        y = top+plot_h-plot_h*tick/peak
        pieces.append(f'<line x1="{left}" y1="{y}" x2="1100" y2="{y}" stroke="#d9e1e9"/><text x="39" y="{y+5}" text-anchor="end">{tick}</text>')
    label_every = max(1, len(rows)//10)
    for i, row in enumerate(rows):
        x = left+i*step+step*.15
        bar_h = plot_h*row['commits']/peak
        pieces.append(f'<rect x="{x:.2f}" y="{top+plot_h-bar_h:.2f}" width="{step*.7:.2f}" height="{bar_h:.2f}" rx="2" fill="#167e85"><title>{row["date"]}: {row["commits"]} commits</title></rect>')
        if i % label_every == 0 or i == len(rows)-1:
            pieces.append(f'<text x="{x+step*.35:.2f}" y="{height-23}" text-anchor="middle">{row["date"][5:]}</text>')
    pieces.append('</svg>')
    return ''.join(pieces)


def render(data, limit=COMMIT_DISPLAY_LIMIT):
    esc = html.escape
    cards = [('개발 시작일', data['start_date']), ('개발 기간', f"{data['development_days']}일"),
             ('총 커밋', str(data['total_commits'])), ('최근 커밋일', data['last_commit_date'])]
    metrics = ''.join(f'<section><span>{label}</span><strong>{value}</strong></section>' for label, value in cards)
    displayed_commits = data['commits'][:limit]
    rows = ''.join(f'<tr><td>{c["date"]}</td><td><code>{c["sha"][:7]}</code></td><td>{esc(c["subject"])}</td></tr>' for c in displayed_commits)
    commit_heading = f'커밋 목록 (최근 {len(displayed_commits)}개 / 전체 {data["total_commits"]}개)'
    history_section = ''
    original_section = ''
    archived = data.get('original_history')
    if archived:
        day_cards = ''.join(f'<section><span>{r["date"]}</span><strong>{r["commits"]}개</strong>'
                            f'<span>{"원본 커밋 확인" if r["commits"] else "커밋 기록 없음"}</span></section>'
                            for r in archived['requested_daily'])
        original_rows = ''.join(f'<tr><td>{c["date"]}</td><td><code>{c["sha"][:7]}</code></td><td>{esc(c["subject"])}</td></tr>'
                                for c in reversed(archived['requested_commits']))
        original_section = f'''<article id="original-history"><h2>원본에서 확인한 11월 23일~29일의 커밋</h2>
<p class="note">원본 전체 {archived['total_commits']}개 중 이 기간의 실제 커밋 {len(archived['requested_commits'])}개입니다. 아래 날짜는 세분화 전 Git 작성일(KST)이며 현재 HEAD의 새 커밋 날짜와 합산하지 않습니다.</p>
<div class="original-days">{day_cards}</div>
<table><thead><tr><th>원본 작성일</th><th>원본 커밋</th><th>확인한 변경 내용</th></tr></thead><tbody>{original_rows}</tbody></table>
<p class="note">근거: {esc(archived['source'])} · 원본 HEAD <code>{archived['head'][:7]}</code> · <code>{esc(archived['backup_branch'])}</code><br>
11월 27일과 29일에 실제 커밋이 없으면 0개로 표시합니다. 원본 내보내기: output/original_git_history.json</p></article>'''
    history = data.get('history_reorganization')
    if history:
        history_rows = ''.join(f'<tr><td>{c["date"]}</td><td><code>{c["sha"][:7]}</code></td><td>{esc(c["subject"])}</td></tr>' for c in reversed(history['commits']))
        history_section = f'''<article><h2>11월 17일 이후 변경 내용의 세분화 이력 · {history['count']}개</h2>
<p class="note">기존 변경을 기능·화면·검증·배포 단위로 나눴습니다. 새 커밋의 날짜는 실제 재구성 시점입니다. 원본 작성일과 참조는 커밋 본문에 보관했습니다.<br>
원래 이력 백업: <code>{esc(history['original_history_backup'])}</code><br>
작업 파일 백업: <code>{esc(history['working_files_backup'])}</code></p>
<table><thead><tr><th>작성일</th><th>커밋</th><th>한국어 제목 · 적용 순서</th></tr></thead><tbody>{history_rows}</tbody></table></article>'''
    return f'''<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>MBTI DUNGEON · Git 개발 통계</title><style>
*{{box-sizing:border-box}}body{{margin:0;background:#eef2f6;color:#152637;font:17px/1.6 "Malgun Gothic",sans-serif}}main{{max-width:1200px;margin:35px auto;padding:24px}}
.original-days{{display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:10px;margin:20px 0}}.original-days section{{background:#eef7f7;padding:14px}}.original-days strong{{font-size:26px}}.original-days span{{font-size:14px}}
h1{{font-size:34px;margin:0}}header p{{color:#556779}}.metrics{{display:grid;grid-template-columns:repeat(4,1fr);gap:20px;margin:28px 0}}section{{background:white;padding:22px;border-top:4px solid #167e85}}section span{{display:block;color:#556779}}strong{{font-size:32px;display:block}}
article{{background:white;padding:28px;margin-top:24px}}h2{{font-size:24px;margin:0 0 14px}}svg{{width:100%;font:15px "Malgun Gothic",sans-serif}}.note{{font-size:15px;color:#526576}}table{{width:100%;border-collapse:collapse}}th,td{{padding:10px;border-bottom:1px solid #dde4eb;text-align:left}}td:first-child{{white-space:nowrap}}code{{font-size:15px}}@media(max-width:750px){{.metrics{{grid-template-columns:1fr 1fr}}}}@media print{{body{{background:white}}main{{margin:0}}}}
</style><main><header><h1>MBTI DUNGEON · Git 개발 통계</h1><p>2023184019 서윤우 · 3차 발표 · 보고서 기준 {data['as_of']} (한국 시간)</p></header>
<div class="metrics">{metrics}</div>{original_section}<article><h2>현재 HEAD의 일별 커밋</h2>{svg_chart(data)}<p class="note">집계: {esc(data['branch'])} / HEAD {data['head'][:7]} · 활동한 날짜 {data['active_days']}일<br>{esc(data['definition'])}<br>미커밋 변경은 위 통계에 포함하지 않습니다. 보고서 기준일 이후의 기록도 추가하지 않았습니다.</p></article>
<article><h2>저장소와 집계 근거</h2><p>{esc(data['remote'])}</p><p class="note">{esc(data['source_note'])}<br>재생성: <code>python audit.py</code> · git-audit-report.html 생성 후 브라우저에서 열기</p></article>
<article><h2>{commit_heading}</h2><table><thead><tr><th>작성일</th><th>커밋</th><th>제목</th></tr></thead><tbody>{rows}</tbody></table></article>
{history_section}<p class="note">이 HTML은 HEAD {data['head'][:7]}의 생성 시점 스냅샷입니다. 보고서 저장 뒤 추가된 커밋은 python audit.py로 다시 집계합니다.</p></main></html>'''


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--no-open', action='store_true')
    parser.add_argument('--limit', type=int, default=COMMIT_DISPLAY_LIMIT,
                        help='최근 커밋 표시 개수 (기본 50개)')
    parser.add_argument('--as-of', type=date.fromisoformat, default=datetime.now(KST).date())
    args = parser.parse_args()
    if args.limit < 1:
        parser.error('--limit은 1 이상이어야 합니다.')
    data = collect(args.as_of)
    report = ROOT/'git-audit-report.html'
    report.write_text(render(data, args.limit), encoding='utf-8')
    folder = ROOT/'output/third_presentation'
    folder.mkdir(parents=True, exist_ok=True)
    (folder/'git-audit-data.json').write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({k: data[k] for k in ('start_date', 'last_commit_date', 'development_days', 'total_commits', 'active_days', 'head')}, ensure_ascii=False))
    if not args.no_open:
        webbrowser.open(report.as_uri())


if __name__ == '__main__':
    main()
