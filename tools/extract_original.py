"""Extract content from a crawl of the original medluks.com into data/original.json.

Usage: python3 tools/extract_original.py <crawl_pages_dir> data/original.json
The crawl dir contains files named like `medpractice__gastroenterology.html`.
"""
import json, re, sys, os
from bs4 import BeautifulSoup, NavigableString, Tag

SRC, OUT = sys.argv[1], sys.argv[2]

def load(name):
    p = os.path.join(SRC, name + '.html')
    return BeautifulSoup(open(p, encoding='utf-8').read(), 'lxml') if os.path.exists(p) else None

def clean_text(s):
    s = s.replace('\xa0', ' ')
    s = re.sub(r'\s+', ' ', s).strip()
    s = re.sub(r'\s+([.,:;!?])', r'\1', s)
    return s

def inline_html(el):
    """Return clean inline HTML keeping <b>, <a href>, <br>."""
    out = []
    for node in el.children:
        if isinstance(node, NavigableString):
            if node.__class__.__name__ == 'Comment':
                continue
            out.append(re.sub(r'\s+', ' ', str(node).replace('<', '&lt;').replace('>', '&gt;')))
        elif isinstance(node, Tag):
            if node.name == 'i' and 'bi' in (node.get('class') or []):
                continue
            inner = inline_html(node)
            if node.name in ('b', 'strong'):
                if inner.strip():
                    out.append('<b>' + inner.strip() + '</b>')
            elif node.name == 'a':
                href = node.get('href', '')
                out.append('<a href="%s">%s</a>' % (href, inner.strip()))
            elif node.name == 'br':
                out.append(' ')
            elif node.name == 'em' or node.name == 'i':
                out.append('<em>' + inner + '</em>')
            else:
                out.append(inner)
    s = ''.join(out)
    s = re.sub(r'\s+', ' ', s).strip()
    s = re.sub(r'\s+([.,:;!?])', r'\1', s)
    s = re.sub(r'</b>\s*<b>', ' ', s)
    return s

def is_question(p):
    kids = [k for k in p.children if not (isinstance(k, NavigableString) and not k.strip())]
    bs = [k for k in kids if isinstance(k, Tag) and k.name in ('b', 'strong')]
    txt = clean_text(p.get_text())
    btxt = clean_text(' '.join(b.get_text() for b in bs))
    return bs and len(btxt) >= len(txt.rstrip('?:').strip()) - 2

def parse_table(tbl):
    rows = []
    for tr in tbl.select('tbody tr'):
        tds = tr.find_all('td')
        if len(tds) >= 2:
            rows.append([clean_text(tds[0].get_text()), clean_text(tds[-1].get_text())])
    return rows

def parse_blocks(container):
    blocks = []
    for el in container.find_all(recursive=False):
        cls = el.get('class') or []
        if el.name == 'p':
            if not clean_text(el.get_text()):
                continue
            style = el.get('style', '')
            if is_question(el):
                blocks.append({'t': 'h', 'text': clean_text(el.get_text())})
            else:
                blocks.append({'t': 'p', 'html': inline_html(el), 'note': 'italic' in style})
        elif el.name == 'ul':
            blocks.append({'t': 'ul', 'items': [inline_html(li) for li in el.find_all('li', recursive=False)]})
        elif el.name in ('h2', 'h3', 'h4'):
            blocks.append({'t': 'h', 'text': clean_text(el.get_text())})
        elif el.name == 'div' and el.find('table'):
            h = el.find(['h3', 'h2'])
            blocks.append({'t': 'table', 'title': clean_text(h.get_text()) if h else '', 'rows': parse_table(el.find('table'))})
        elif el.name == 'div' and 'row' in cls:
            imgs = el.find_all('img')
            textcol = [c for c in el.find_all('div', recursive=False) if not c.find('img')]
            if textcol:
                inner = []
                for c in textcol:
                    inner += parse_blocks(c)
                blocks.append({'t': 'figure', 'blocks': inner,
                               'img': [{'src': i['src'], 'alt': i.get('alt', '')} for i in imgs]})
            else:
                blocks.append({'t': 'gallery', 'img': [{'src': i['src'], 'alt': i.get('alt', '')} for i in imgs]})
        elif el.name == 'div':
            blocks += parse_blocks(el)
    return blocks

def meta(soup):
    t = soup.find('title')
    d = soup.find('meta', attrs={'name': 'description'})
    return clean_text(t.get_text()) if t else '', d['content'].strip() if d else ''

data = {'services': {}, 'nav': {}, 'doctors': {}, 'prices': {}, 'about': {}, 'education': {}, 'legal': {}}

# ---- nav (service order + names)
idx = load('index')
for branch in ('medpractice', 'dentistry'):
    items = []
    for a in idx.select('#navbar a'):
        href = a.get('href', '')
        m = re.match(r'^/%s/([a-z_]+)/$' % branch, href)
        if m and m.group(1) not in ('about', 'treatments', 'doctors', 'education', 'prices'):
            items.append({'slug': m.group(1), 'name': clean_text(a.get_text())})
    data['nav'][branch] = items

# ---- treatments listing (small images)
for branch in ('medpractice', 'dentistry'):
    s = load(branch + '__treatments')
    smalls = {}
    for card in s.select('.card, .treatment-box, .col-lg-4, .col-md-6'):
        a = card.find('a', href=re.compile(r'^/%s/' % branch))
        img = card.find('img')
        if a and img:
            slug = a['href'].strip('/').split('/')[-1]
            smalls.setdefault(slug, img['src'])
    data['about'].setdefault(branch, {})['service_images'] = smalls

# ---- service pages
for branch in ('medpractice', 'dentistry'):
    slugs = [i['slug'] for i in data['nav'][branch]] + (['pediatrics', 'psychology', 'family_medicine'] if branch == 'medpractice' else [])
    for slug in slugs:
        s = load(branch + '__' + slug)
        if not s:
            continue
        title, desc = meta(s)
        h1 = s.select_one('#treatment-page h1')
        h1_parts = [clean_text(x) for x in h1.decode_contents().split('<br/>')] if h1 else []
        h1_parts = [clean_text(BeautifulSoup(x, 'lxml').get_text()) for x in h1_parts]
        top = s.select_one('#treatment-page .row img')
        content = s.select_one('#treatment-page .content')
        blocks = parse_blocks(content) if content else []
        data['services'][branch + '/' + slug] = {
            'branch': branch, 'slug': slug, 'title': title, 'description': desc,
            'h1': h1_parts, 'image': top['src'] if top else '', 'image_alt': top.get('alt', '') if top else '',
            'blocks': blocks,
        }

# ---- doctors
def parse_team(branch):
    s = load(branch + '__doctors')
    title, desc = meta(s)
    intro = [inline_html(p) for p in s.select('#doctors .mb-5 > p')]
    groups = []
    for sec in s.select('section.team, #team, .team'):
        pass
    # walk h2 + members in document order
    main = s.find('main')
    cur = None
    for el in main.find_all(['h2', 'div']):
        if el.name == 'h2' and el.find_parent(class_='section-title') is not None or (el.name == 'h2' and el.get_text(strip=True) in ('Засновники', 'Адміністрація', 'Лікарі', 'Стоматологи', 'Гігієністи', 'Асистенти', 'Медсестри', 'Реєстратори', 'Феї чистоти')):
            name = clean_text(el.get_text())
            if name.startswith('Команда'):
                continue
            cur = {'name': name, 'members': []}
            groups.append(cur)
        elif el.name == 'div' and 'member' in (el.get('class') or []) and cur is not None:
            img = el.find('img'); h4 = el.find('h4')
            spans = [clean_text(x.get_text()) for x in el.select('.member-info span')]
            role = ''; exp = ''
            for sp in spans:
                if sp.startswith('Досвід'):
                    exp = sp.replace('Досвід:', '').strip()
                elif not role:
                    role = sp
            link = el.find('a', href=re.compile(r'^/%s/(doctors|head|manager)/' % branch))
            cur['members'].append({'name': clean_text(h4.get_text()) if h4 else '', 'role': role, 'experience': exp,
                                   'photo': img['src'] if img else '', 'url': link['href'] if link else ''})
    top = s.select_one('#doctors img')
    return {'title': title, 'description': desc, 'intro': intro, 'groups': groups, 'image': top['src'] if top else ''}

for branch in ('medpractice', 'dentistry'):
    data['doctors'][branch] = parse_team(branch)

# ---- prices
for branch in ('medpractice', 'dentistry'):
    s = load(branch + '__prices')
    title, desc = meta(s)
    cats = []
    for li in s.select('ul.price-list > li'):
        head = li.select_one('.priceblock')
        coll = li.select_one('.collapse')
        cats.append({'id': coll['id'].replace('price_', '') if coll else '', 'name': clean_text(head.get_text()),
                     'rows': parse_table(li.find('table')) if li.find('table') else []})
    extra = [inline_html(p) for p in s.select('#price ~ p, #treatment-page .content > p')]
    data['prices'][branch] = {'title': title, 'description': desc, 'categories': cats, 'notes': extra}

# ---- about pages
for branch in ('medpractice', 'dentistry'):
    s = load(branch + '__about')
    title, desc = meta(s)
    a = data['about'][branch]
    a.update({'title': title, 'description': desc})
    hero = s.select_one('section[id^=hero]')
    a['hero_h1'] = clean_text(hero.find('h1').get_text(' '))
    a['hero_h2'] = clean_text(hero.find('h2').get_text(' '))
    a['hero_video'] = [x['src'] for x in hero.find_all('source')]
    a['hero_poster'] = hero.find('video').get('poster', '')
    about = s.select_one('section#about')
    a['about_image'] = about.find('img')['src']
    a['about_blocks'] = []
    for c in about.select('.content'):
        a['about_blocks'] += parse_blocks(c)
    a['stats'] = []
    for c in s.select('.purecounter'):
        label = c.find_next('p')
        a['stats'].append({'value': int(c['data-purecounter-end']), 'label': clean_text(label.get_text()) if label else ''})
    a['advantages'] = []
    tabs = [clean_text(h.get_text()) for h in s.select('#advantages-clinic .nav-link h4')]
    for i, pane in enumerate(s.select('#advantages-clinic .tab-pane')):
        img = pane.find('img')
        body = pane.find('div', class_=re.compile('details|col-lg-8')) or pane
        h3 = pane.find('h3')
        blocks = [b for b in parse_blocks(body) if not (b['t'] == 'h' and h3 and b['text'] == clean_text(h3.get_text()))]
        a['advantages'].append({'tab': tabs[i] if i < len(tabs) else '', 'title': clean_text(h3.get_text()) if h3 else '',
                                'blocks': blocks, 'img': img['src'] if img else '', 'alt': img.get('alt', '') if img else ''})
    team = s.select_one('section#team')
    a['team_blocks'] = parse_blocks(team.select_one('.content') or team.find('div', class_=re.compile('col-lg'))) if team else []
    a['team_image'] = team.find('img')['src'] if team and team.find('img') else ''
    a['gallery'] = [{'src': i['src'], 'alt': i.get('alt', '')} for i in s.select('#gallery img')]
    a['why'] = [{'title': clean_text(b.find('h3').get_text()), 'text': clean_text(b.find('p').get_text())} for b in s.select('#advantages-doctors .icon-box')]
    a['reviews'] = []
    for t in s.select('.testimonial-item'):
        ps = [clean_text(p.get_text()) for p in t.find_all('p') if clean_text(p.get_text())]
        a['reviews'].append({'name': clean_text(t.find('h3').get_text()), 'photo': t.find('img')['src'] if t.find('img') else '', 'text': ps})
    a['contact_image'] = (s.select_one('#contact img') or {}).get('src', '') if s.select_one('#contact img') else ''

# ---- education
for branch in ('medpractice', 'dentistry'):
    s = load(branch + '__education')
    title, desc = meta(s)
    content = s.select_one('#treatment-page .content') or s.select_one('#treatment-page')
    blocks = [b for b in parse_blocks(content) if b['t'] != 'gallery']
    data['education'][branch] = {'title': title, 'description': desc,
        'h1': [clean_text(BeautifulSoup(x, 'lxml').get_text()) for x in s.select_one('#treatment-page h1').decode_contents().split('<br/>')],
        'image': s.select_one('#treatment-page img')['src'],
        'blocks': blocks,
        'photos': [i['src'] for i in s.select('#treatment-page a[href^="/media/"] img, .gallery img')]}

# ---- legal
for key in ('privacy_policy', 'oferta_medpractice', 'oferta_dentistry'):
    s = load(key)
    title, desc = meta(s)
    main = s.select_one('#treatment-page') or s.find('main')
    blocks = []
    for el in main.find_all(['h1', 'h2', 'h3', 'p', 'li']):
        txt = clean_text(el.get_text())
        if not txt or txt == 'На головну сторінку':
            continue
        blocks.append({'t': el.name, 'html': inline_html(el)})
    data['legal'][key] = {'title': title, 'description': desc, 'blocks': blocks}

json.dump(data, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('services', len(data['services']), 'teams', {k: sum(len(g['members']) for g in v['groups']) for k, v in data['doctors'].items()})
