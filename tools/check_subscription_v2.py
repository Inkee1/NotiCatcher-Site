"""Check regional-price guidance, the free allowance, the paid plan and legacy management access."""
import json
import re
import subprocess
import tempfile
from pathlib import Path
from bs4 import BeautifulSoup

root = Path(__file__).resolve().parents[1]
copy = json.loads((root/'assets/subscription-copy.json').read_text(encoding='utf-8'))
policy = json.loads((root/'assets/subscription-policy.json').read_text(encoding='utf-8'))

def check_no_fixed_prices(soup, location):
    visible = soup.get_text(' ', strip=True)
    assert not re.search(r'\$\s*\d|\bUSD\b|\d\s*[%％]', visible), (location, 'fixed price or discount')
    def visit(value):
        if isinstance(value, dict):
            assert not {'offers', 'price', 'lowPrice', 'highPrice', 'priceCurrency', 'priceSpecification'} & value.keys(), (location, 'structured price')
            for item in value.values(): visit(item)
        elif isinstance(value, list):
            for item in value: visit(item)
    for script in soup.find_all('script', type='application/ld+json'):
        visit(json.loads(script.string))

count = 0
for path in root.glob('*/price/index.html'):
    lang = path.parent.parent.name
    if lang != 'en':
        # These full disclosures previously fell back to English in localized copy.
        for key in ('v2TrialBody', 'v2UnlimitedBenefits'):
            assert copy[lang][key] != copy['en'][key], (lang, key, 'untranslated disclosure')
    soup = BeautifulSoup(path.read_text(encoding='utf-8'), 'html.parser')
    visible = soup.get_text(' ', strip=True)
    check_no_fixed_prices(soup, lang + '/price')
    assert [card.select_one('.card-tier').get_text(strip=True) for card in soup.select('.price-card')] == ['Free', 'Pro'], lang
    free, paid = (card.get_text(' ', strip=True) for card in soup.select('.price-card'))
    assert copy[lang]['v2TrialTitle'] in free and copy[lang]['v2TrialBody'] in free, (lang, 'free allowance')
    assert copy[lang]['paidState'] in paid and copy[lang]['v2UnlimitedBenefits'] in paid, (lang, 'paid benefits')
    for key in ('v2MonthlyLabel', 'v2AnnualLabel', 'planTrialBadge', 'planLifetime', 'planLifetimeNote'):
        assert copy[lang][key] in paid, (lang, key)
    # Every app is treated the same: no tier names or restricted-app lists remain.
    assert not soup.select('.app-note, #apps-modal') and 'Basic' not in visible and 'Telegram' not in visible, (lang, 'old tiers')
    assert copy[lang]['v2DataNotice'] in visible, (lang, 'price privacy notice')
    assert copy[lang]['v2ReferencePrice'] in visible, lang
    if not policy.get('playReleaseReady', False):
        assert copy[lang]['v2ReleasePending'] in visible, lang
    assert not soup.select('.btn-buy, #btn-basic-cta, #btn-pro-cta'), lang
    assert 'notiCreateCheckoutSession' not in str(soup), lang
    assert soup.select_one('link[rel="canonical"]'), lang
    for link in soup.select('.pricing-grid a'):
        assert link['href'] == 'https://play.google.com/store/apps/details?id=com.flutterflow.noticatcher', lang
    faq = BeautifulSoup((path.parent.parent/'faq/index.html').read_text(encoding='utf-8'), 'html.parser')
    check_no_fixed_prices(faq, lang + '/faq')
    faq_text = faq.get_text(' ', strip=True)
    assert 'Basic' not in faq_text and not faq.select('.faq-item[data-v2="restricted"]'), (lang, 'faq old tiers')
    assert len(faq.select('.faq-item')) == 7, (lang, 'faq items')
    for key in ('v2TrialTitle', 'v2TrialBody', 'v2DataNotice', 'paidState', 'v2UnlimitedBenefits', 'v2ReferencePrice'):
        assert copy[lang][key] in faq_text, (lang, 'faq', key)
    legacy = BeautifulSoup((path.parent.parent/'myinfo/index.html').read_text(encoding='utf-8'), 'html.parser')
    assert legacy.select_one('#generate-transfer-v2'), lang
    assert legacy.select_one('#btn-cancel-subscription'), lang
    assert not legacy.select('[data-tab="signup"]'), lang
    for script in legacy.find_all('script', type='module'):
        if script.get('src'): continue
        with tempfile.TemporaryDirectory(prefix='noticatcher-js-') as directory:
            file = Path(directory)/'check.mjs'
            file.write_text(script.get_text(), encoding='utf-8')
            result = subprocess.run(['node', '--check', str(file)], capture_output=True, text=True)
            assert result.returncode == 0, (lang, result.stderr)
    count += 1
for lang in ('ko', 'en'):
    for page in ('privacy', 'terms'):
        assert (root/lang/page/'index.html').exists()
    terms = BeautifulSoup((root/lang/'terms/index.html').read_text(encoding='utf-8'), 'html.parser')
    check_no_fixed_prices(terms, lang + '/terms')
    assert terms.select_one('a[href="/' + lang + '/myinfo/"]'), lang
print(f'PASS: {count} locales; no fixed prices or discounts; regional guidance, benefits, closed checkout, legacy management and JS syntax')
