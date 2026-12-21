"""Render subscription copy from the shared policy without replacing unrelated content."""
import html
import json
from pathlib import Path
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]
POLICY = json.loads((ROOT / 'assets/subscription-policy.json').read_text(encoding='utf-8'))
COPY = json.loads((ROOT / 'assets/subscription-copy.json').read_text(encoding='utf-8'))
PLAY = 'https://play.google.com/store/apps/details?id=com.flutterflow.noticatcher'

def text(copy, key, **params):
    value = copy[key]
    for name, replacement in params.items():
        value = value.replace('{' + name + '}', str(replacement))
    return html.escape(value)

def fragment(value):
    return BeautifulSoup(value, 'html.parser')

def price_grid(copy):
    """Free and the one paid plan. Prices are regional, so none are printed here."""
    options = [(copy['v2MonthlyLabel'], ''),
               (copy['v2AnnualLabel'], f'<small class="plan-trial">{text(copy,"planTrialBadge")}</small>'),
               (copy['planLifetime'], f'<small>{text(copy,"planLifetimeNote")}</small>')]
    rows = ''.join(f'<li><span>{html.escape(name)}</span>{note}</li>' for name, note in options)
    return ('<div class="pricing-grid">'
            '<article class="price-card free-tier"><div class="card-tier">Free</div>'
            f'<h2 dir="auto">{text(copy,"v2TrialTitle")}</h2><div class="card-body"><p dir="auto">{text(copy,"v2TrialBody")}</p>'
            f'<p class="card-fine" dir="auto">{text(copy,"v2DataNotice")}</p></div>'
            f'<a class="btn btn-glass" href="{PLAY}">{text(copy,"v2Download")}</a></article>'
            '<article class="price-card recommended"><div class="card-tier">Pro</div>'
            f'<h2 dir="auto">{text(copy,"paidState")}</h2><div class="card-body"><p dir="auto">{text(copy,"v2UnlimitedBenefits")}</p>'
            f'<ul class="plan-options" dir="auto">{rows}</ul></div>'
            f'<a class="btn btn-primary" href="{PLAY}">{text(copy,"v2Download")}</a></article></div>')

PRICE_STYLE = (
    '.pricing-grid{grid-template-columns:repeat(2,minmax(0,1fr));max-width:920px;align-items:stretch}'
    '@media (max-width:720px){.pricing-grid{grid-template-columns:minmax(0,1fr)}}'
    '.price-card{display:flex;flex-direction:column}'
    '.price-card h2{font-size:1.3rem;line-height:1.35;margin:.35rem 0 1rem;text-wrap:balance}'
    '.price-card .card-body{flex:1}'
    '.price-card p{line-height:1.65;color:var(--text-muted);font-size:.95rem}'
    '.price-card p+p{margin-top:.9rem}'
    '.price-card .card-fine{font-size:.82rem}'
    '.plan-options{list-style:none;margin:1.25rem 0 0;border-top:1px solid var(--border-light)}'
    '.plan-options li{display:flex;flex-wrap:wrap;justify-content:space-between;align-items:baseline;'
    'gap:.2rem 1rem;padding:.8rem 0;border-bottom:1px solid var(--border-light);font-weight:600}'
    '.plan-options small{font-weight:400;font-size:.85rem;color:var(--text-muted)}'
    '.plan-options .plan-trial{color:#fbbf24}'
    '.price-card .btn{margin-top:1.75rem;align-self:flex-start}'
    '.pricing-header p{max-width:44rem;margin-inline:auto;line-height:1.65;color:var(--text-muted)}'
    '.pricing-header .release-pending-v2{margin-top:1.25rem;color:var(--text-main)}'
    ':lang(ko) .pricing-header,:lang(ko) .price-card{word-break:keep-all}')

# FAQ entries this script owns, by their position in the original page.
FAQ_SLOTS = {1: 'restricted', 2: 'free', 3: 'paid', 4: 'manage', 7: 'privacy'}

def update_schema(soup, copy):
    def visit(value):
        if isinstance(value, dict):
            if value.get('@type') == 'FAQPage':
                value['mainEntity'] = [{'@type': 'Question', 'name': node.select_one('.faq-question').get_text(' ', strip=True),
                  'acceptedAnswer': {'@type': 'Answer', 'text': ' '.join(p.get_text().strip() for p in node.select('.faq-answer p'))}}
                  for node in soup.select('.faq-item')]
            if value.get('@type') in ('SoftwareApplication', 'MobileApplication', 'Product'):
                # The app's purchase screen supplies regional prices and offers.
                # Publishing a fixed USD offer here would misrepresent that page.
                value.pop('offers', None)
            for item in value.values(): visit(item)
        elif isinstance(value, list):
            for item in value: visit(item)
    for script in soup.find_all('script', type='application/ld+json'):
        value = json.loads(script.string)
        visit(value)
        script.string = json.dumps(value, ensure_ascii=False, indent=2)

def update_page(path, lang, page):
    copy = COPY[lang]
    soup = BeautifulSoup(path.read_text(encoding='utf-8'), 'html.parser')
    auth = soup.select_one('#auth-link')
    if auth and page != 'myinfo':
        auth['href'] = PLAY
        auth.string = copy['v2Download']
    if page != 'myinfo':
        for script in soup.select('script[type="module"]'):
            if page == 'price' or 'firebase-config' in script.get('src', ''):
                script.decompose()
    footer = soup.select_one('#wisesignal-legal-footer')
    if footer and not soup.select_one('#subscription-v2-links'):
        legal_lang = 'ko' if lang == 'ko' else 'en'
        footer.append(fragment(f'<p id="subscription-v2-links"><a href="/{legal_lang}/privacy/">{text(copy,"v2Privacy")}</a> · '
          f'<a href="/{legal_lang}/terms/">{text(copy,"v2Terms")}</a> · '
          f'<a href="/{lang}/myinfo/">{text(copy,"v2ExistingCustomers")}</a></p>'))
    if page == 'price':
        grid = soup.select_one('.pricing-grid')
        assert grid is not None, path
        grid.replace_with(fragment(price_grid(copy)))
        intro = soup.select_one('.pricing-header') or soup.select_one('.page-header')
        if intro:
            for p in intro.find_all('p'): p.decompose()
            intro.append(fragment(f'<p dir="auto">{text(copy,"v2ReferencePrice")}</p>'))
            if not POLICY.get('playReleaseReady', False):
                intro.append(fragment(f'<p role="status" class="release-pending-v2" dir="auto" style="border:1px solid #f59e0b;padding:1rem;border-radius:12px;">{text(copy,"v2ReleasePending")}</p>'))
        # Every app is treated the same now, so the restricted-app note and list are gone.
        for obsolete in soup.select('#checkout-overlay, #checkout-debug-panel, .app-note, #apps-modal'):
            obsolete.decompose()
        if not soup.select_one('script[data-subscription-navigation]'):
            soup.body.append(fragment('<script data-subscription-navigation>document.getElementById("mobile-menu-btn")?.addEventListener("click",()=>document.getElementById("nav-links")?.classList.toggle("active"));</script>'))
        style = soup.select_one('#subscription-v2-style')
        if style is None:
            style = soup.new_tag('style', id='subscription-v2-style')
            soup.head.append(style)
        style.string = PRICE_STYLE
    if page == 'faq':
        items = soup.select('.faq-item')
        if not soup.select('.faq-item[data-v2]'):
            for index, slot in FAQ_SLOTS.items():
                if index < len(items): items[index]['data-v2'] = slot
        for obsolete in soup.select('.faq-item[data-v2="restricted"]'):
            obsolete.decompose()
        replacements = {
          'free':(copy['v2TrialTitle'], copy['v2TrialBody'] + ' ' + copy['v2DataNotice']),
          'paid':(copy['paidState'], copy['v2UnlimitedBenefits'] + ' ' + copy['v2ReferencePrice']),
          'manage':(copy['v2StatusTitle'], copy['v2ContinueCancel'] + '. ' + copy['v2LegacyBody']),
          'privacy':(copy['v2Privacy'], copy['v2DataNotice']),
        }
        for slot, (question, answer) in replacements.items():
            item = soup.select_one(f'.faq-item[data-v2="{slot}"]')
            if item is None: continue
            button = item.select_one('.faq-question'); button.clear()
            button.append(question); button.append(fragment('<i class="bx bx-chevron-down"></i>'))
            body = item.select_one('.faq-answer'); body.clear()
            body.append(fragment('<p>' + html.escape(answer) + '</p>'))
            if slot == 'paid': body.append(fragment(f'<p><a href="/{lang}/price/">{text(copy,"paidState")}</a></p>'))
    if page == 'myinfo':
        for node in soup.select('[data-tab="signup"], #btn-google-signup'):
            node.decompose()
        form = soup.select_one('#form-signup')
        if form: form['style'] = 'display:none!important'
        header = soup.select_one('.login-header p')
        if header: header.string = copy['v2ExistingCustomers'] + '. ' + copy['v2LegacyBody']
        if not soup.select_one('#legacy-transfer-v2'):
            target = soup.select_one('#logged-in-view')
            target.append(fragment(f'<section id="legacy-transfer-v2" style="margin:2rem 0;padding:1.5rem;border:1px solid #64748b;border-radius:16px;">'
              f'<h2>{text(copy,"v2LegacyTitle")}</h2><p>{text(copy,"v2LegacyBody")}</p>'
              f'<button type="button" class="btn btn-primary" id="generate-transfer-v2">{text(copy,"v2GenerateCode")}</button>'
              f'<label style="display:block;margin-top:1rem">{text(copy,"v2LegacyCode")} '
              '<input id="transfer-code-v2" readonly autocomplete="off" style="display:block;width:100%;font-family:monospace;padding:.7rem;"/></label>'
              f'<p>{text(copy,"v2CodeExpires")}</p><p id="transfer-status-v2" role="status"></p></section>'))
            module = soup.find('script', type='module')
            module.string = module.get_text() + '''
// Existing subscribers only: issue a short-lived, one-use connection code.
document.getElementById('generate-transfer-v2').addEventListener('click', async (event) => {
  const button = event.currentTarget;
  const status = document.getElementById('transfer-status-v2');
  const output = document.getElementById('transfer-code-v2');
  status.textContent = ''; output.value = ''; button.disabled = true;
  try {
    if (!auth.currentUser) throw new Error('AUTH_REQUIRED');
    const token = await auth.currentUser.getIdToken(true);
    const response = await fetch('https://us-central1-noticatcher-eb157.cloudfunctions.net/notiIssueLegacyTransferCode', {
      method: 'POST', headers: {'Content-Type': 'application/json', Authorization: 'Bearer ' + token}, body: '{}'
    });
    if (!response.ok) throw new Error('CONNECTION_FAILED');
    const data = await response.json(); output.value = data.code; output.focus(); output.select();
  } catch (_) { status.textContent = ''' + json.dumps(copy['v2Retry'], ensure_ascii=False) + '''; }
  finally { button.disabled = false; }
});
'''
    update_schema(soup, copy)
    path.write_text('\n'.join(line.rstrip() for line in str(soup).splitlines())+'\n', encoding='utf-8')

def main():
    count = 0
    for price in ROOT.glob('*/price/index.html'):
        lang = price.parent.parent.name
        if lang not in COPY: raise ValueError('Missing translations: ' + lang)
        for page in ('home', 'price', 'faq', 'download', 'myinfo'):
            path = ROOT / lang / ('index.html' if page == 'home' else page + '/index.html')
            if path.exists(): update_page(path, lang, page); count += 1
    print('Updated pages:', count)

if __name__ == '__main__': main()
