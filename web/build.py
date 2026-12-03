"""Build the local walking guide from the project's curated Markdown and JSON."""
import json
import os
from html import escape
from pathlib import Path
from urllib.parse import unquote, urlsplit

from markdown_it import MarkdownIt

WEB = Path(__file__).resolve().parent
ROOT = WEB.parent
OUT = WEB / 'site'
places = json.loads((ROOT / 'places.json').read_text())['places']
by_id = {p['id']: p for p in places}
docs = {ROOT / 'data' / p['name'] / 'README.md': f"places/{p['id']}/" for p in places}
for path in (ROOT / 'history').glob('*.md'):
    docs[path] = 'history/' if path.stem == 'README' else f'history/{path.stem}/'
docs[ROOT / 'data/README.md'] = 'places/'


def rel(target, directory):
    return os.path.relpath(target, directory)


def page(route, title, content):
    directory = OUT / route
    directory.mkdir(parents=True, exist_ok=True)
    nav = [('行程', OUT), ('景点', OUT / 'places'), ('广州历史', OUT / 'history'), ('地图', ROOT / 'map.html')]
    links = ''.join(f'<a href="{rel(target,directory)}">{label}</a>' for label, target in nav)
    (directory / 'index.html').write_text(f'''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{escape(title)} · 广州两日</title><link rel="stylesheet" href="{rel(WEB/'style.css',directory)}"><header><a class="brand" href="{rel(OUT,directory)}">广州两日</a><nav>{links}</nav></header><main>{content}</main></html>''')


def article(path, route):
    parser = MarkdownIt('commonmark', {'html': True}).enable('table')
    tokens = parser.parse(path.read_text())
    for block in tokens:
        for token in block.children or []:
            attribute = {'image': 'src', 'link_open': 'href'}.get(token.type)
            if not attribute:
                continue
            url = urlsplit(token.attrGet(attribute))
            if url.scheme or url.netloc or not url.path:
                continue
            target = (path.parent / unquote(url.path)).resolve()
            if target in docs:
                target = OUT / docs[target]
            token.attrSet(attribute, rel(target, OUT / route) + ('#' + url.fragment if url.fragment else ''))
            if token.type == 'image':
                token.attrSet('loading', 'lazy')
    return '<article>' + parser.renderer.render(tokens, parser.options, {}) + '</article>'


for path, route in docs.items():
    if route != 'places/':
        page(route, path.read_text().splitlines()[0].lstrip('# '), article(path,route))


def cards(items, directory):
    result = []
    for p in items:
        name = p['name']
        to = rel(OUT / 'places' / p['id'], directory)
        img = rel(ROOT / 'data' / name / 'photos/01.jpg', directory)
        low, high = p['visit_minutes']
        result.append(f'<a class="card" href="{to}"><img src="{img}" loading="lazy" alt="{name}"><span>{name}</span><small>{p["district"]} · {low}–{high} 分钟</small></a>')
    return '<div class="grid">'+''.join(result)+'</div>'


catalog = '<h1>按片区逛广州</h1>'
for area in dict.fromkeys(p['area'] for p in places):
    catalog += f'<h2>{area}</h2>'+cards([p for p in places if p['area']==area], OUT/'places')
page('places','景点',catalog)


def place_links(ids):
    return ' → '.join(f'<a href="places/{key}/">{by_id[key]["name"]}</a>' for key in ids)


cover = rel(ROOT/'data/恩宁路/photos/01.jpg', OUT)
home = f'''<section class="hero"><div><p>广州 · 一至两日步行指南</p><h1>第一天，从西关<br>走到沙面</h1><p>早茶之后沿恩宁路的骑楼慢慢走，午后过桥，到沙面树荫下看珠江。</p><a class="action" href="#day1">看第一天路线 ↓</a> <a href="{rel(ROOT/'map.html',OUT)}">打开地图</a></div><figure><img src="{cover}" alt="恩宁路骑楼街景"><figcaption><a href="places/enning/">恩宁路 · 实景照片与出处</a></figcaption></figure></section>
<section id="day1"><h2>第一天怎么走</h2><p>上午从长寿路站到宝华路喝早茶，经第十甫路进恩宁路，拐入永庆坊。粤剧艺术博物馆就在旁边。午后前往沙面，沿沙面大街走到江边。</p>{cards([by_id[k] for k in ['baohua','enning','yongqing','shamian']],OUT)}<p>沿途加一站　{place_links(['opera'])}　·　<a href="{rel(ROOT/'map-day1.png',OUT)}">查看第一天定位图</a></p><details><summary>只玩一天，傍晚去哪里看广州塔？</summary><p>从黄沙站坐1号线到杨箕，换5号线到珠江新城。跨区移动预留约一小时，沿花城广场向南走到海心沙看塔。</p></details></section>
<section><h2>第二天怎么选</h2><div class="choices">'''
for title,desc,ids in [ ('越秀老城','想看建筑和吃小吃，可以上午参观纪念堂，再看北京路街面下的古道。中午走进惠福东路，饭后到文明路。',['memorial','beijing','huifu','wenming']),('长洲岛','对近代史感兴趣，可以为军校留半天。7号线长洲站后还需接驳，馆内留约两小时看校本部、宿舍和政治部。',['academy']),('珠江新城','想看展和夜景，可以下午逛省博，在日落前走到江边。广州塔在南岸，从海心沙便能拍到塔身全貌。',['museum','square','haixin','tower'])]:
    home += f'<div><h3>{title}</h3><p>{desc}</p><p>{place_links(ids)}</p></div>'
home += '</div></section><section><h2>沙面北边这条水道，两岸各发生过什么？</h2><p>岛上的银行与洋行见证了19世纪的租界。走过北边的桥，六二三路的路名又记着1925年的沙基惨案。</p><a href="history/广州近代史/#shaji">读这段历史 →</a>　<a href="places/shamian/">看沙面现场照片 →</a></section>'
page('','广州一至两日行程',home)
