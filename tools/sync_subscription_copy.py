"""Copy the plan wording the site shares with the app from the app's ARB files.

usage: python tools/sync_subscription_copy.py <NotiCatcher repo>
Only the keys in FROM_APP are touched; the site's own strings stay as they are.
Then run tools/update_subscription_v2.py.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COPY = ROOT / 'assets/subscription-copy.json'
FROM_APP = ['v2TrialTitle', 'v2TrialBody', 'v2DataNotice', 'v2NotStarted', 'paidState', 'v2MonthlyLabel',
            'v2AnnualLabel', 'planTrialBadge', 'planLifetime', 'planLifetimeNote']


def arb_name(site_locale):
    head, _, tail = site_locale.replace('_', '-').partition('-')
    if not tail: return head
    return head + '_' + (tail.upper() if len(tail) == 2 else tail.capitalize() if tail.isalpha() else tail)


def main():
    app = Path(sys.argv[1])
    copy = json.loads(COPY.read_text(encoding='utf-8'))
    for locale, strings in copy.items():
        arb = json.loads((app / f'lib/l10n/app_{arb_name(locale)}.arb').read_text(encoding='utf-8'))
        for key in FROM_APP:
            strings[key] = arb[key]
    COPY.write_text(json.dumps(copy, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Synced', len(FROM_APP), 'keys for', len(copy), 'locales')


if __name__ == '__main__': main()
