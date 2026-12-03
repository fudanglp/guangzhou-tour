"""Build the local walking guide from the project's curated Markdown and JSON."""
import json
import os
from functools import cache
from shutil import copyfile
from html import escape
from pathlib import Path
from urllib.parse import unquote, urlsplit

from markdown_it import MarkdownIt

WEB = Path(__file__).resolve().parent
ROOT = WEB.parent
STAGING = WEB / '.generated' / os.environ.get('GUIDE_VITE_COMMAND', 'build')
OUT = STAGING / 'pages'
PUBLIC = STAGING / 'public'
DATA = ROOT / 'data'
places = json.loads((DATA / 'places.json').read_text())['places']
by_id = {p['id']: p for p in places}
docs = {ROOT / 'data' / p['name'] / 'README.md': f"places/{p['id']}/" for p in places}
for path in (ROOT / 'history').glob('*.md'):
    docs[path] = 'history/' if path.stem == 'README' else f'history/{path.stem}/'
docs[ROOT / 'data/README.md'] = 'places/'
page_directories = {OUT, *(OUT / route for route in docs.values())}


@cache
def publish_asset(source):
    relative = source.relative_to(ROOT)
    destination = PUBLIC / relative
    destination.parent.mkdir(parents=True, exist_ok=True)
    copyfile(source, destination)
    return OUT / relative


OUT.mkdir(parents=True, exist_ok=True)
PUBLIC.mkdir(parents=True, exist_ok=True)
for name in ('map.html', 'style.css', 'history.css', 'history.js'):
    copyfile(WEB / name, OUT / name)
copyfile(DATA / 'places.json', PUBLIC / 'places.json')
copyfile(DATA / 'maps/map-overview.png', PUBLIC / 'map-overview.png')
config_path = ROOT / '.config'
browser_key = os.environ.get('BAIDU_MAP_AK')
if browser_key is None and config_path.is_file():
    browser_key = json.loads(config_path.read_text()).get('baiduMapAk')
(PUBLIC / 'map-config.json').write_text(json.dumps({'baiduMapAk': browser_key or ''}))
for place in places:
    publish_asset(ROOT / place['image']['file'])


def rel(target, directory):
    address = os.path.relpath(target, directory)
    return address + '/' if target in page_directories else address


def page(route, title, content, stylesheet=None):
    directory = OUT / route
    directory.mkdir(parents=True, exist_ok=True)
    nav = [('行程', OUT), ('景点', OUT / 'places'), ('广州历史', OUT / 'history'), ('地图', OUT / 'map.html')]
    links = ''.join(f'<a href="{rel(target,directory)}">{label}</a>' for label, target in nav)
    extra_css = f'<link rel="stylesheet" href="{rel(OUT/stylesheet, directory)}">' if stylesheet else ''
    (directory / 'index.html').write_text(f'''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{escape(title)} · 广州两日</title><link rel="stylesheet" href="{rel(OUT/'style.css',directory)}">{extra_css}<header><a class="brand" href="{rel(OUT,directory)}">广州两日</a><nav>{links}</nav></header><main>{content}</main></html>''')


def render_markdown(path, route, text):
    parser = MarkdownIt('commonmark', {'html': True}).enable('table')
    tokens = parser.parse(text)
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
            else:
                target = publish_asset(target)
            address = rel(target, OUT / route)
            if token.type == 'image':
                address = '/' + target.relative_to(OUT).as_posix()
            token.attrSet(attribute, address + ('#' + url.fragment if url.fragment else ''))
            if token.type == 'image':
                token.attrSet('loading', 'lazy')
    if route.startswith('history/'):
        # The whole plate opens at its local resolution, including archival map lettering.
        render_image = parser.renderer.rules['image']
        def linked_plate(tokens, index, options, env):
            image = render_image(tokens, index, options, env)
            src = escape(rel(OUT / tokens[index].attrGet('src').lstrip('/'), OUT / route), quote=True)
            return f'<a class="plate-link" href="{src}">{image}</a>'
        parser.renderer.rules['image'] = linked_plate
    return parser.renderer.render(tokens, parser.options, {})


# spine title, scope, and cloth color for each volume
volumes = {
    '时间线': ('广州城纪', '公元前214年 — 2010年', 'chronicle'),
    '广州近代史': ('广州近代史', '1840 — 1949', 'modern'),
    '近代史与景点': ('近代史与景点', '七处现场的步行笔记', 'walks'),
    '人物': ('人物', '从留下的实物与建筑读人', 'people'),
    '事件': ('事件', '1757 — 1957', 'events'),
    '地点': ('地点', '从荔湾到珠江两岸', 'sites'),
}


def timeline_entries(manuscript, route, body):
    entries = []
    for event in body.strip().removeprefix('### ').split('\n### '):
        heading, prose = event.split('\n', 1)
        date, subject = heading.split(' · ', 1)
        entries.append(f'<div class="entry"><p class="date">{escape(date)}</p><h3>{escape(subject)}</h3>'
                       + render_markdown(manuscript, route, prose) + '</div>')
    return ''.join(entries)


def history_book(manuscript, route):
    volume = manuscript.stem
    title, scope, theme = volumes[volume]
    intro, *chapters = manuscript.read_text().strip().split('\n## ')
    _, _, intro = intro.partition('\n')
    contents, leaves = [], []
    for number, chapter in enumerate(chapters, 1):
        heading, body = chapter.split('\n', 1)
        label, subject = heading.split(' · ', 1)
        chapter_key = f'era-{number}'
        menu = subject if volume == '近代史与景点' else label
        hint = subject if theme in ('chronicle', 'events') else ''
        contents.append(f'<a href="#{chapter_key}"><span>{escape(menu)}</span><small>{escape(hint)}</small></a>')
        if theme == 'chronicle':
            text = timeline_entries(manuscript, route, body)
        else:
            text = '<div class="chapter-text">' + render_markdown(manuscript, route, body) + '</div>'
        previous = f'<a href="#era-{number-1}">← 上一章</a>' if number > 1 else ''
        following = f'<a href="#era-{number+1}">下一章 →</a>' if number < len(chapters) else '<a href="#era-1">回到卷首 ↑</a>'
        leaves.append(f'<section class="leaf" id="{chapter_key}" tabindex="-1" aria-label="{escape(heading)}">'
                      f'<div class="running"><span>{escape(label)}</span><span>{number:02d} / {len(chapters):02d}</span></div>'
                      f'<h2>{escape(subject)}</h2>{text}<nav class="turn" aria-label="翻章">{previous}{following}</nav></section>')
    shelf = []
    for name, (spine, _, _) in volumes.items():
        target = 'history/' if name == '时间线' else docs[ROOT / f'history/{name}.md']
        state = ' aria-current="page"' if name == volume else ''
        shelf.append(f'<a href="{rel(OUT/target, OUT/route)}"{state}>{spine}</a>')
    introduction = render_markdown(manuscript, route, intro) if intro.strip() else ''
    return ('<nav class="shelf" aria-label="广州历史各卷">'+''.join(shelf)+'</nav>'
            + f'<div class="book {theme}"><aside class="binding"><div class="imprint">广州历史</div><h1>{title}</h1>'
            + f'<p class="span-years">{scope}</p><nav class="eras" aria-label="本卷目录">'
            + ''.join(contents) + '</nav></aside><div class="leaves">' + ''.join(leaves) + '</div></div>'
            + (f'<aside class="afterword">{introduction}</aside>' if introduction else '')
            + f'<script type="module" src="{rel(OUT/"history.js", OUT/route)}"></script>')


for path, route in docs.items():
    if route.startswith('history/'):
        manuscript = ROOT/'history/时间线.md' if route == 'history/' else path
        page(route, volumes[manuscript.stem][0], history_book(manuscript, route), 'history.css')
    elif route != 'places/':
        text = path.read_text()
        page(route, text.splitlines()[0].lstrip('# '), '<article>' + render_markdown(path,route,text) + '</article>')


def cards(items, directory):
    result = []
    for p in items:
        name = p['name']
        to = rel(OUT / 'places' / p['id'], directory)
        img = '/' + publish_asset(DATA / name / 'photos/01.jpg').relative_to(OUT).as_posix()
        low, high = p['visit_minutes']
        result.append(f'<a class="card" href="{to}"><img src="{img}" loading="lazy" alt="{name}"><span>{name}</span><small>{p["district"]} · {low}–{high} 分钟</small></a>')
    return '<div class="grid">'+''.join(result)+'</div>'


catalog = '<h1>按片区逛广州</h1>'
for area in dict.fromkeys(p['area'] for p in places):
    catalog += f'<h2>{area}</h2>'+cards([p for p in places if p['area']==area], OUT/'places')
page('places','景点',catalog)


def place_links(ids):
    return ' → '.join(f'<a href="places/{key}/">{by_id[key]["name"]}</a>' for key in ids)


cover = '/' + publish_asset(DATA/'恩宁路/photos/01.jpg').relative_to(OUT).as_posix()
home = f'''<section class="hero"><div><p>广州 · 一至两日步行指南</p><h1>第一天，从西关<br>走到沙面</h1><p>早茶之后沿恩宁路的骑楼慢慢走，午后过桥，到沙面树荫下看珠江。</p><a class="action" href="#day1">看第一天路线 ↓</a> <a href="{rel(OUT/'map.html',OUT)}">打开地图</a></div><figure><img src="{cover}" alt="恩宁路骑楼街景"><figcaption><a href="places/enning/">恩宁路 · 实景照片与出处</a></figcaption></figure></section>
<section id="day1"><h2>第一天怎么走</h2><p>上午从长寿路站到宝华路喝早茶，经第十甫路进恩宁路，拐入永庆坊。粤剧艺术博物馆就在旁边。午后前往沙面，沿沙面大街走到江边。</p>{cards([by_id[k] for k in ['baohua','enning','yongqing','shamian']],OUT)}<p>沿途加一站　{place_links(['opera'])}　·　<a href="{rel(publish_asset(DATA/'maps/map-day1.png'),OUT)}">查看第一天定位图</a></p><details><summary>只玩一天，傍晚去哪里看广州塔？</summary><p>从黄沙站坐1号线到杨箕，换5号线到珠江新城。跨区移动预留约一小时，沿花城广场向南走到海心沙看塔。</p></details></section>
<section><h2>第二天怎么选</h2><div class="choices">'''
for title,desc,ids in [ ('越秀老城','想看建筑和吃小吃，可以上午参观纪念堂，再看北京路街面下的古道。中午走进惠福东路，饭后到文明路。',['memorial','beijing','huifu','wenming']),('长洲岛','对近代史感兴趣，可以为军校留半天。7号线长洲站后还需接驳，馆内留约两小时看校本部、宿舍和政治部。',['academy']),('珠江新城','想看展和夜景，可以下午逛省博，在日落前走到江边。广州塔在南岸，从海心沙便能拍到塔身全貌。',['museum','square','haixin','tower'])]:
    home += f'<div><h3>{title}</h3><p>{desc}</p><p>{place_links(ids)}</p></div>'
home += '</div></section><section><h2>沙面北边这条水道，两岸各发生过什么？</h2><p>岛上的银行与洋行见证了19世纪的租界。走过北边的桥，六二三路的路名又记着1925年的沙基惨案。</p><a href="history/广州近代史/#shaji">读这段历史 →</a>　<a href="places/shamian/">看沙面现场照片 →</a></section>'
page('','广州一至两日行程',home)
