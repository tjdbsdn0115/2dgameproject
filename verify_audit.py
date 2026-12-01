"""Verify archived dates remain separate from reconstructed Git commits."""
from datetime import date
import html
import json
from unittest.mock import patch
import subprocess

import audit


def main():
    today = date(2026, 12, 1)
    data = audit.collect(today)
    archive = data['original_history']
    assert archive['total_commits'] == 47
    expected = {'2026-11-23': 5, '2026-11-24': 0, '2026-11-25': 0,
                '2026-11-26': 0, '2026-11-27': 0, '2026-11-28': 1, '2026-11-29': 0}
    assert {r['date']: r['commits'] for r in archive['requested_daily']} == expected
    assert len(archive['requested_commits']) == 6
    actual = audit.read_commits('HEAD', today)
    assert data['total_commits'] == len(actual)
    assert sum(r['commits'] for r in data['daily']) == len(actual)
    if data['original_history_in_main']:
        current_ids = {c['sha'] for c in actual}
        assert all(c['sha'] in current_ids for c in archive['requested_commits'])
        current_days = {r['date']: r['commits'] for r in data['daily']}
        assert current_days['2026-11-23'] == 5 and current_days['2026-11-28'] == 1
        assert current_days['2026-11-27'] == current_days['2026-11-29'] == 0
    for item in archive['requested_commits']:
        source = audit.read_commits(item['sha'], today)[0]
        assert source == item
    page = audit.render(data)
    assert '커밋 기록 없음' in page and '현재 HEAD의 일별 커밋' in page
    assert all(html.escape(c['subject']) in page for c in archive['requested_commits'])
    metadata = json.loads((audit.ROOT/'output/commit_history_reorganization.json').read_text(encoding='utf-8'))
    with patch.object(audit, 'git', side_effect=subprocess.CalledProcessError(1, 'git')):
        fallback = audit.original_history(metadata, today)
    assert fallback['commits'] == archive['commits']
    assert fallback['requested_daily'] == archive['requested_daily']
    print('PASS: 47 archived originals; Nov23=5, Nov27=0, Nov28=1, Nov29=0; '
          '6 original subjects; current totals separate; exported snapshot fallback matches Git')


if __name__ == '__main__':
    main()
