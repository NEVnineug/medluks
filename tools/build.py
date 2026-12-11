"""Static site generator for the Медлюкс website.

    python3 tools/build.py            # builds into ./docs (preview, noindex)
    python3 tools/build.py --prod     # production build (indexable), same output dir

Content: data/original.json (extracted from the original site) + data/site.json (contacts, mappings).
Templates: src/templates, static files: src/static.
All internal links are written as relative URLs so the site works on any host or sub-path.
"""
import json, os, re, shutil, sys, html
from datetime import date
from jinja2 import Environment, FileSystemLoader, pass_context
from markupsafe import Markup
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'docs')
STATIC = os.path.join(ROOT, 'src', 'static')
PROD = '--prod' in sys.argv
# base path of the deployed site; used only by 404.html, which can be served from any depth
BASE = '/' if PROD else os.environ.get('SITE_BASE', '/medluks/')

O = json.load(open(os.path.join(ROOT, 'data', 'original.json'), encoding='utf-8'))
S = json.load(open(os.path.join(ROOT, 'data', 'site.json'), encoding='utf-8'))
BR = S['branches']
BRANCHES = ('medpractice', 'dentistry')

# ---------------------------------------------------------------- helpers
def rel_url(from_path, to):
    """Relative URL from page path (like /a/b/) to target (/c/ or /assets/x.css)."""
    if re.match(r'^(https?:|mailto:|tel:|viber:|#)', to):
        return to
    frag = ''
    if '#' in to:
        to, frag = to.split('#', 1)
        frag = '#' + frag
    d = from_path if from_path.endswith('/') else from_path.rsplit('/', 1)[0] + '/'
    depth = len([x for x in d.split('/') if x])
    res = '../' * depth + to.lstrip('/')
    return (res or './') + frag

def page_url(path):
    return S['site_url'] + path

_img_cache = {}
def img_info(src):
    """Map an original image path to the optimized asset and its responsive variants."""
    if not src:
        return None
    if src in _img_cache:
        return _img_cache[src]
    p = src
    if p.startswith('/static/assets/img/'):
        p = p[len('/static/assets/img/'):]
    elif p.startswith('/media/'):
        p = p[len('/media/'):]
    elif p.startswith('img/'):
        p = p[4:]
    p = os.path.splitext(p)[0]
    base = os.path.join(STATIC, 'img', p)
    if not os.path.exists(base + '.webp'):
        raise FileNotFoundError(src)
    W, H = Image.open(base + '.webp').size
    variants = []
    for suf in ('-480', '-960'):
        f = base + suf + '.webp'
        if os.path.exists(f):
            variants.append(('/assets/img/' + p + suf + '.webp', Image.open(f).size[0]))
    variants.append(('/assets/img/' + p + '.webp', W))
    info = {'src': '/assets/img/' + p + '.webp', 'w': W, 'h': H, 'variants': variants}
    _img_cache[src] = info
    return info

def price_num(v):
    m = re.search(r'(\d[\d\s]*)', v.replace('\xa0', ' '))
    return int(m.group(1).replace(' ', '')) if m else None

def fmt_uah(n):
    return '{:,}'.format(n).replace(',', ' ')

def plural(n, one, few, many):
    n = abs(n) % 100
    if 11 <= n <= 19:
        return many
    n %= 10
    return one if n == 1 else few if 2 <= n <= 4 else many

def initials(name):
    parts = [p for p in re.split(r'\s+', name) if p]
    return ''.join(p[0] for p in parts[:2]).upper()

def strip_tags(s):
    return re.sub(r'<[^>]+>', '', s)

# ---------------------------------------------------------------- data model
NAV = {b: O['nav'][b] for b in BRANCHES}
SVC_NAME = {(b, i['slug']): i['name'] for b in BRANCHES for i in NAV[b]}
PRICE_ID = {('dentistry', 'sedation_narcosis'): 'sedation'}

def price_cat(branch, slug):
    pid = PRICE_ID.get((branch, slug), slug)
    for c in O['prices'][branch]['categories']:
        if c['id'] == pid:
            return c
    return None

def min_price(branch, slug):
    c = price_cat(branch, slug)
    if not c:
        return None
    nums = [price_num(r[1]) for r in c['rows'] if price_num(r[1])]
    return min(nums) if nums else None

# doctors index
DOCTORS = {}
for b in BRANCHES:
    for g in O['doctors'][b]['groups']:
        for m in g['members']:
            m['group'] = g['name']
            m['branch'] = b
            m['initials'] = initials(m['name'])
            m['photo_info'] = img_info(m['photo']) if m['photo'] else None
            DOCTORS.setdefault((b, m['name']), m)

def find_doctor(name, prefer):
    for b in (prefer,) + tuple(x for x in BRANCHES if x != prefer):
        for g in O['doctors'][b]['groups']:
            if g['name'] in ('Лікарі', 'Стоматологи'):
                for m in g['members']:
                    if m['name'] == name:
                        return m
    return None

def bookable(branch):
    """Names offered in the original booking form for this branch."""
    names = []
    for g in O['doctors'][branch]['groups']:
        if g['name'] in ('Лікарі', 'Стоматологи', 'Гігієністи'):
            for m in g['members']:
                if m['name'] not in names:
                    names.append(m['name'])
    return sorted(names, key=lambda s: s.replace("'", ''))

def convert_mark_lists(blocks):
    """Turn runs of '✔ ...' / '• ...' paragraphs into lists."""
    out = []
    for bl in blocks:
        if bl['t'] == 'p':
            txt = strip_tags(bl['html']).strip()
            if txt[:1] in ('✔', '•'):
                item = re.sub(r'^\s*(<b>)?\s*[✔•]\s*', r'\1', bl['html']).strip()
                if out and out[-1]['t'] == 'ul' and out[-1].get('auto'):
                    out[-1]['items'].append(item)
                else:
                    out.append({'t': 'ul', 'items': [item], 'auto': True})
                continue
        out.append(bl)
    return out

def structure(blocks):
    """Split flat blocks into intro / sections / price table / closing."""
    blocks = convert_mark_lists(blocks)
    intro, sections, table, closing = [], [], None, []
    cur = None
    for bl in blocks:
        if bl['t'] == 'table':
            table = bl
            cur = 'closing'
            continue
        if cur == 'closing':
            closing.append(bl)
            continue
        if bl['t'] == 'h':
            cur = {'title': bl['text'].rstrip(':').strip(), 'blocks': []}
            sections.append(cur)
            continue
        if bl['t'] == 'figure':
            inner = structure(bl['blocks'])
            sections.append({'title': inner['sections'][0]['title'] if inner['sections'] else '',
                             'blocks': (inner['sections'][0]['blocks'] if inner['sections'] else inner['intro']) +
                                       [b for s in inner['sections'][1:] for b in ([{'t': 'h3', 'text': s['title']}] + s['blocks'])],
                             'figure': bl['img']})
            cur = sections[-1]
            continue
        if cur is None:
            intro.append(bl)
        else:
            cur['blocks'].append(bl)
    return {'intro': intro, 'sections': sections, 'table': table, 'closing': closing}

SERVICES = {}
for b in BRANCHES:
    for i in NAV[b]:
        key = b + '/' + i['slug']
        sv = O['services'][key]
        st = structure(sv['blocks'])
        cat = price_cat(b, i['slug'])
        rows = (st['table'] or {}).get('rows') or (cat or {}).get('rows') or []
        lead = st['intro'][0]['html'] if st['intro'] and st['intro'][0]['t'] == 'p' else ''
        SERVICES[key] = dict(sv, name=i['name'], key=key, url='/%s/%s/' % (b, i['slug']), structure=st, rows=rows,
                             lead=lead, min_price=min_price(b, i['slug']), small=O['about'][b]['service_images'].get(i['slug']),
                             doctors=[d for d in (find_doctor(n, b) for n in S['service_doctors'].get(key, [])) if d])

def svc_list(b):
    return [SERVICES[b + '/' + i['slug']] for i in NAV[b]]

# ---------------------------------------------------------------- jinja
env = Environment(loader=FileSystemLoader(os.path.join(ROOT, 'src', 'templates')), autoescape=True,
                  trim_blocks=True, lstrip_blocks=True)

@pass_context
def j_url(ctx, to):
    return rel_url(ctx['page_path'], to)

@pass_context
def j_fix(ctx, s):
    """Rewrite root-relative links inside content HTML; mark external links."""
    def rep(m):
        href = m.group(1)
        if href.startswith('/'):
            return 'href="%s"' % rel_url(ctx['page_path'], href)
        if href.startswith('http') and 'medluks.com' not in href:
            return 'href="%s" target="_blank" rel="noopener"' % href
        if href.startswith('http://www.medluks.com') or href.startswith('https://medluks.com'):
            return 'href="%s"' % rel_url(ctx['page_path'], '/')
        return m.group(0)
    return Markup(re.sub(r'href="([^"]*)"', rep, s))

@pass_context
def j_img(ctx, src, alt='', sizes='100vw', cls='', loading='lazy', fetchpriority=None, pos=None):
    info = img_info(src) if isinstance(src, str) else src
    if not info:
        return ''
    srcset = ', '.join('%s %dw' % (rel_url(ctx['page_path'], u), w) for u, w in info['variants'])
    attrs = ['src="%s"' % rel_url(ctx['page_path'], info['variants'][min(1, len(info['variants']) - 1)][0] if len(info['variants']) > 1 else info['src'])]
    if len(info['variants']) > 1:
        attrs.append('srcset="%s"' % srcset)
        attrs.append('sizes="%s"' % sizes)
    attrs += ['width="%d"' % info['w'], 'height="%d"' % info['h'], 'alt="%s"' % html.escape(alt, quote=True)]
    if loading:
        attrs.append('loading="%s"' % loading)
    attrs.append('decoding="async"')
    if fetchpriority:
        attrs.append('fetchpriority="%s"' % fetchpriority)
    if cls:
        attrs.append('class="%s"' % cls)
    if pos:
        attrs.append('style="object-position:%s"' % pos)
    return Markup('<img %s>' % ' '.join(attrs))

@pass_context
def j_imgsrc(ctx, src, size=None):
    info = img_info(src)
    if size:
        for u, w in info['variants']:
            if w >= size:
                return rel_url(ctx['page_path'], u)
    return rel_url(ctx['page_path'], info['src'])

env.globals.update(url=j_url, img=j_img, imgsrc=j_imgsrc, S=S, BR=BR, NAV=NAV, SERVICES=SERVICES, svc_list=svc_list,
                   fmt_uah=fmt_uah, plural=plural, year=date.today().year, PROD=PROD, page_url=page_url,
                   price_num=price_num, initials=initials, BASE=BASE)
env.filters['fix'] = j_fix
env.filters['striptags_'] = strip_tags
env.filters['tojson_'] = lambda v: Markup(json.dumps(v, ensure_ascii=False))

PAGES = []
def render(template, path, **ctx):
    ctx.setdefault('branch', None)
    ctx['page_path'] = path
    canon = ctx.pop('canonical_path', None)
    ctx['canonical'] = page_url(canon or path)
    out = env.get_template(template).render(**ctx)
    out = re.sub(r'\n\s*\n+', '\n', out)
    dest = os.path.join(OUT, path.strip('/'), 'index.html') if path.endswith('/') else os.path.join(OUT, path.strip('/'))
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    open(dest, 'w', encoding='utf-8').write(out)
    if not ctx.get('noindex_page') and not canon:
        PAGES.append(path)

# ---------------------------------------------------------------- client config (doctors/services per branch)
CLIENT = {
    'doctors': {b: bookable(b) for b in BRANCHES},
    'services': {b: [i['name'] for i in NAV[b]] + (['Аналізи (забір на дому)', 'Виклик лікаря додому'] if b == 'medpractice' else ['Професійна гігієна', 'Консультація']) for b in BRANCHES},
    'phones': {b: {'href': BR[b]['phone_href'], 'label': BR[b]['phone']} for b in BRANCHES},
    'viber': {b: BR[b]['viber'] for b in BRANCHES},
}

# ---------------------------------------------------------------- build
def build():
    if os.path.exists(OUT):
        shutil.rmtree(OUT)
    os.makedirs(OUT)
    shutil.copytree(STATIC, os.path.join(OUT, 'assets'))
    json.dump(CLIENT, open(os.path.join(OUT, 'assets', 'js', 'data.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    client_js = 'window.MEDLUKS=Object.assign(%s,window.MEDLUKS_CONFIG||{});' % json.dumps(CLIENT, ensure_ascii=False)
    open(os.path.join(OUT, 'assets', 'js', 'data.js'), 'w', encoding='utf-8').write(client_js)
    os.remove(os.path.join(OUT, 'assets', 'js', 'data.json'))

    # home
    home_prices = []
    for b, slug, row, label in S['home_prices']:
        cat = next(c for c in O['prices'][b]['categories'] if c['id'] == slug)
        r = cat['rows'][row] if isinstance(row, int) else next(x for x in cat['rows'] if x[0] == row)
        svc_slug = 'sedation_narcosis' if slug == 'sedation' else slug
        home_prices.append({'branch': b, 'label': label, 'item': r[0], 'value': r[1], 'cat': SVC_NAME.get((b, svc_slug), ''),
                            'num': price_num(r[1]), 'url': '/%s/%s/' % (b, svc_slug)})
    home_team = []
    for b in BRANCHES:
        for g in O['doctors'][b]['groups']:
            if g['name'] in ('Лікарі', 'Стоматологи'):
                for m in g['members']:
                    if m['photo_info'] and m['name'] not in [x['name'] for x in home_team] and 'медсестра' not in m['role'].lower():
                        home_team.append(m)
    # interleave branches for variety
    mp = [m for m in home_team if m['branch'] == 'medpractice']
    dn = [m for m in home_team if m['branch'] == 'dentistry']
    mixed = [x for pair in zip(dn, mp) for x in pair] + dn[len(mp):] + mp[len(dn):]
    render('home.html', '/', title='Медлюкс — медична практика та стоматологія у Коломиї',
           description='«Медлюкс» у Коломиї: медична практика та стоматологія для всієї родини. Діагностика, власна лабораторія, хірургія одного дня, лікування зубів і ендоскопія уві сні. Запис онлайн або за телефоном.',
           home_prices=home_prices, home_team=mixed[:18], about=O['about'])

    for b in BRANCHES:
        a = O['about'][b]
        render('branch.html', '/%s/about/' % b, branch=b, a=a, title=a['title'], description=a['description'],
               services=svc_list(b), team=[m for g in O['doctors'][b]['groups'] if g['name'] in ('Лікарі', 'Стоматологи') for m in g['members']])
        render('services.html', '/%s/treatments/' % b, branch=b, services=svc_list(b),
               title=O_title(b + '__treatments', 'Послуги %s в Коломиї' % BR[b]['abbr']),
               description=('Напрямки діагностики та лікування в МП «Медлюкс» у м. Коломия' if b == 'medpractice' else 'Стоматологічні послуги «Медлюкс» у Коломиї: терапія, ендодонтія, дитяча стоматологія, естетика, ортодонтія, лікування уві сні, хірургія та імплантація, протезування, відбілювання.'))
        for sv in svc_list(b):
            others = [x for x in svc_list(b) if x['slug'] != sv['slug']]
            render('service.html', sv['url'], branch=b, sv=sv, others=others, title=sv['title'], description=sv['description'])
        t = O['doctors'][b]
        render('team.html', '/%s/doctors/' % b, branch=b, t=t, title=t['title'], description=t['description'])
        doc_urls = {m['name']: m['url'] for g in t['groups'] for m in g['members'] if m['url'] and '/doctors/' in m['url']}
        for g in t['groups']:
            for m in g['members']:
                if m['url']:
                    dup = doc_urls.get(m['name']) if '/doctors/' not in m['url'] else None
                    related = []
                    for key, names in S['service_doctors'].items():
                        if m['name'] in names and key in SERVICES:
                            related.append(SERVICES[key])
                    peers = [x for x in g['members'] if x is not m and x['photo_info']][:4] if g['name'] in ('Лікарі', 'Стоматологи') else []
                    kind = 'засновника' if '/head/' in m['url'] else 'лікаря' if '/doctors/' in m['url'] else 'працівника'
                    render('profile.html', m['url'], branch=b, m=m, group=g['name'], related=related, peers=peers, canonical_path=dup,
                           title='%s — %s, %s у Коломиї' % (m['name'], m['role'] or g['name'], BR[b]['full']),
                           description='%s — %s%s. %s, м. Коломия. Запис на прийом онлайн або за телефоном %s.' % (
                               m['name'], m['role'] or g['name'], (', досвід ' + m['experience']) if m['experience'] else '', BR[b]['full'], BR[b]['phone']))
        p = O['prices'][b]
        cats = []
        for c in p['categories']:
            slug = 'sedation_narcosis' if c['id'] == 'sedation' else c['id']
            cats.append(dict(c, url=('/%s/%s/' % (b, slug)) if (b + '/' + slug) in SERVICES else None,
                             title=SVC_NAME.get((b, slug), c['name'].capitalize())))
        render('prices.html', '/%s/prices/' % b, branch=b, cats=cats, title=p['title'], description=p['description'])
        e = O['education'][b]
        render('education.html', '/%s/education/' % b, branch=b, e=e, st=structure(e['blocks']), title=e['title'], description=e['description'])

    render('contacts.html', '/contacts/', title='Контакти «Медлюкс» у Коломиї — адреси, телефони, графік роботи',
           description='Телефони, адреси та графік роботи медичної практики та стоматології «Медлюкс» у м. Коломия. Філія в Івано-Франківську.')
    for key in ('privacy_policy', 'oferta_medpractice', 'oferta_dentistry'):
        l = O['legal'][key]
        render('legal.html', '/%s/' % key, l=l, title=l['title'], description=l['description'],
               branch='dentistry' if key == 'oferta_dentistry' else 'medpractice' if key == 'oferta_medpractice' else None)
    render('404.html', '/404.html', title='Сторінку не знайдено — Медлюкс', description='Сторінку не знайдено.', noindex_page=True)

    # sitemap + robots
    today = date.today().isoformat()
    sm = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for pth in PAGES:
        pr = '1.0' if pth == '/' else '0.9' if pth.endswith('/about/') or pth.count('/') == 3 and '/doctors/' not in pth else '0.6'
        sm.append('  <url><loc>%s</loc><lastmod>%s</lastmod><priority>%s</priority></url>' % (page_url(pth), today, pr))
    sm.append('</urlset>')
    open(os.path.join(OUT, 'sitemap.xml'), 'w').write('\n'.join(sm) + '\n')
    robots = 'User-agent: *\nAllow: /\n\nSitemap: %s/sitemap.xml\n' % S['site_url'] if PROD else 'User-agent: *\nDisallow: /\n'
    open(os.path.join(OUT, 'robots.txt'), 'w').write(robots)
    open(os.path.join(OUT, '.nojekyll'), 'w').write('')
    print('built %d pages -> %s (%s)' % (len(PAGES) + 1, OUT, 'prod' if PROD else 'preview/noindex'))

def O_title(name, fallback):
    return {'medpractice__treatments': 'Послуги в МП Медлюкс в Коломиї'}.get(name, fallback)

if __name__ == '__main__':
    build()
