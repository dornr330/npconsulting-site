#!/usr/bin/env python3
"""늘품컨설팅 홈페이지 - 유튜브 인증 영상 라이브러리 생성기

1) 채널 RSS에서 새 영상을 찾아 data/videos.json 에 추가합니다. (#shorts 는 짝이 되는 본편에 연결)
2) videos.html (영상 라이브러리)을 만들고, index.html 의 영상 섹션과 sitemap.xml 을 갱신합니다.

  python3 scripts/videos.py            # RSS 확인 + 페이지 생성
  python3 scripts/videos.py --offline  # RSS 없이 페이지만 다시 생성
"""
import html, json, re, sys, urllib.request, xml.etree.ElementTree as ET
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / 'data' / 'videos.json'
CHANNEL_ID = 'UCMfy-g8mWkfncvQ9UUp9QLA'
HANDLE = '%EB%8A%98%ED%92%88%EC%BB%A8%EC%84%A4%ED%8C%85'  # @늘품컨설팅
CHANNEL_URL = f'https://www.youtube.com/@{HANDLE}'
SUB_URL = CHANNEL_URL + '?sub_confirmation=1'
SITE = 'https://npconsulting.biz/'

SERIES = {
    'c4': {'name': '4주기 요양병원 인증 기본강의', 'short': '4주기 요양병원', 'pl': 'PLA9V9Y0gsKzc', 'shorts_pl': 'PLM0ff1NZOSo4'},
    'basic': {'name': '기본인증제 조사항목·규정 핵심 정리', 'short': '기본인증제', 'pl': 'PLLCaJkXeSUIk', 'shorts_pl': 'PLEXTdGp6i53o'},
    'app': {'name': '손위생 모니터링 앱', 'short': '손위생 앱', 'pl': 'PLIjaHnsx7GLU'},
}
CHAPTERS = {
    'c4': {1: ('환자안전보장활동', 'PLLqwpDsfdu8Q'), 2: ('진료전달체계와 평가', 'PLPkxjz-OJlmA'), 3: ('환자진료', 'PLVOGX89HRV9M'),
           4: ('의약품관리', 'PLWw05Xu1jTEc'), 5: ('환자권리존중 및 보호', 'PLVTB6MeomK1s'), 6: ('질 향상 및 환자안전 활동', 'PLLeN9IUwj8xE'),
           7: ('감염관리', 'PLHpUt4esq-pU'), 8: ('경영 및 조직운영', 'PLOH3imnjDDks'), 9: ('인적자원관리', 'PLC9d3v_d1w-s'),
           10: ('시설 및 환경관리', 'PLIy-XBn3moQQ'), 11: ('의료정보·의무기록 관리', 'PLLvXDM_ug6AI'), 12: ('성과관리', 'PLWn21s_BAAak')},
    'basic': {0: ('기본인증제 개요', ''), 1: ('환자안전보장활동', 'PLRd0XtsCOVS4'), 2: ('진료전달체계와 평가', 'PLfLVaOMe6Acs'), 3: ('환자진료', 'PLA6uJhUbidEU'),
              4: ('의약품관리', 'PLTcyvUHLvBm8'), 5: ('수술 및 마취진정관리', 'PLHyrvRbsl5_k'), 6: ('환자권리존중 및 보호', 'PLZReKpNHtNOM'),
              7: ('환자안전 및 의료 질 향상 활동', 'PLe-NmTkzwndA'), 8: ('감염관리', 'PLAGonCb2iOpg'), 9: ('경영 및 조직운영', 'PLbQMRFVd3HfM'),
              10: ('인적자원관리', 'PLevMf3U0IHWE'), 11: ('시설 및 환경관리', 'PLUsMbmQbbvtE'), 12: ('의료정보·의무기록 관리', 'PLC4gNRfeLNgo')},
    'app': {'app': ('손위생 모니터링 앱', 'PLIjaHnsx7GLU')},
}
e = lambda s: html.escape(str(s), quote=True)


# ---------------------------------------------------------------- data
COURSES = {
    'c4': ('요양병원 4주기','요양병원', '4주기', '#14665b','#e7f4ef','M5 33V11H19V33M19 17H32V33M2 33H36M10 17H14M12 15V19M10 24H14M24 23H27M24 28H27M11 33V29H14V33'),
    'basic': ('기본인증제','기본인증제','', '#875613','#fcf1db','M13 7H7V34H31V7H25M14 5H24V11H14ZM12 18L15 21L20 15M23 19H26M12 26L15 29L20 23M23 27H26'),
    'rehab': ('재활의료기관 2주기','재활의료기관','2주기','#5d4a9e','#f0ecfc','M18 7a3 3 0 1 0 6 0a3 3 0 1 0-6 0M5 12L18 14L32 8M18 14L16 23L9 33M16 23L25 24L29 33'),
    'acute': ('급성기병원 5주기','급성기병원','5주기','#235aa1','#e6f0fc','M4 18C0 7 11 1 19 10C27 1 38 7 34 18M6 24L19 35L32 24M2 20H12L16 14L21 26L25 20H36'),
}
for key,(name,*_) in COURSES.items():
    SERIES.setdefault(key,{})['short']=name
CHAPTERS['rehab']={i:(label,'') for i,(label,_) in CHAPTERS['c4'].items()}
CHAPTERS['acute']={i:(label,'') for i,(label,_) in CHAPTERS['basic'].items() if i}
CHAPTERS['acute'][13]=('성과관리','')
for key in COURSES:
    CHAPTERS[key]['st']=('시스템 추적조사','')
    CHAPTERS[key][0]=('기초교육·개요','')
    CHAPTERS[key]['extra']=('기타 강의','')
CHAPTERS['acute']['intro']=('주기별 변경 사항','')
CHAPTERS['rehab']['intro']=('장별 핵심 요약','')

def parse_title(title):
    t=re.sub(r'\s+', ' ', title).strip()
    left,_,item=t.replace('｜','|').partition('|')
    left,item=left.strip(),item.strip()
    tag=re.match(r'^\[([^]]+)\]\s*(.*)',left)
    prefix,q=tag.groups() if tag else ('',left)
    key=re.sub(r'\s','',prefix or t)
    if '재활' in key and '2주기' in key: s='rehab'
    elif '급성기' in key and '5주기' in key: s='acute'
    elif '기본인증' in key: s='basic'
    elif '요양' in key and '4주기' in key: s='c4'
    elif '손위생' in left and '앱' in left:
        return dict(s='app',c='',ch='app',q=left,i=item,a='')
    elif not tag and re.match(r'^\d+\.\d+\s',item) and '주기' not in t: s='c4'
    else: return None
    src=prefix or t
    code=re.search(r'\d+(?:\.\d+)+(?:[·,]\s*\d+(?:\.\d+)+)*',prefix)
    if not code: code=re.match(r'^(\d+(?:\.\d+)+)(?=\s|$)',item)
    seq=re.search('[①-⑳]',src)
    if re.search(r'\bST\b|시스템 추적조사',src,re.I): ch,c='st','ST'+(seq[0] if seq else '')
    elif code: c=code[0];ch=int(c.split('.')[0])
    elif seq: ch,c='intro',seq[0]
    elif re.search('개요|기초교육|알아보기',src): ch,c=0,'개요' if '개요' in src else '기초교육'
    else: ch,c='extra','특강'
    if ch=='intro' and ch not in CHAPTERS[s]: ch=0
    if code: item=re.sub('^'+re.escape(c)+r'\s+', '', item)
    return dict(s=s,ch=ch,c=c,q=q or t,i=item,a='')

def norm(s):
    return re.sub(r'\s|#shorts', '', s, flags=re.I)

def ingest(videos,entries):
    known={v['id'] for v in videos}|{v.get('sh') for v in videos}
    top=min((v['n'] for v in videos),default=0)
    count=0
    for vid,title,pub in reversed(entries):
        if not re.fullmatch(r'[\w-]{11}',vid,re.ASCII) or vid in known or re.search('#(?:shorts?|쇼츠)',title,re.I): continue
        p=parse_title(title)
        if not p: continue
        top-=1
        videos.append(dict(id=vid,d='',**p,n=top,date=pub))
        known.add(vid)
        count+=1
    for vid,title,_ in entries:
        if vid in known or not re.search('#(?:shorts?|쇼츠)',title,re.I) or not re.fullmatch(r'[\w-]{11}',vid,re.ASCII): continue
        k=norm(re.sub(r'\[[^]]+\]|#(?:shorts?|쇼츠)','',title,flags=re.I))[:12]
        hits=[v for v in videos if len(k)>=7 and norm(v['q']).startswith(k)]
        if len(hits)==1 and not hits[0].get('sh'): hits[0]['sh']=vid
    return count

def update_from_rss(videos):
    ns={'a':'http://www.w3.org/2005/Atom','yt':'http://www.youtube.com/xml/schemas/2015'}
    for param in ['channel_id='+CHANNEL_ID,'playlist_id=UU'+CHANNEL_ID[2:]]:
        try:
            req=urllib.request.Request('https://www.youtube.com/feeds/videos.xml?'+param,headers={'User-Agent':'Mozilla/5.0 (npconsulting.biz video sync)'})
            with urllib.request.urlopen(req,timeout=25) as res:
                feed=ET.fromstring(res.read())
            entries=[tuple(en.findtext(k,'',ns) for k in ('yt:videoId','a:title','a:published')) for en in feed.findall('a:entry',ns)]
            if not entries: raise ValueError('빈 피드')
            return ingest(videos,entries)
        except Exception as err:
            print('::warning::유튜브 피드 확인 실패',err)
    raise RuntimeError('유튜브 갱신 실패: 기존 페이지 유지')

def code_key(v):
    ch=v['ch']
    rank={'intro':0.5,'st':100,'extra':101,'app':102}.get(ch,ch)
    return (rank,tuple(map(int,re.findall(r'\d+',v['c']))),v['c'],-v['n'])

def watch_url(v, chapter_list=True):
    pl = CHAPTERS.get(v['s'], {}).get(v['ch'], ('', ''))[1] if chapter_list else ''
    return f'https://www.youtube.com/watch?v={v["id"]}' + (f'&list={pl}' if pl else '')


def chapter_name(v):
    return CHAPTERS[v['s']].get(v['ch'], ('', ''))[0]


YT_ICON = ('<svg class="yt" width="{w}" height="{w}" viewBox="0 0 24 24" aria-hidden="true"><path fill="#FF0033" d="M23 7.2a3 3 0 0 0-2.1-2.1C19 4.6 12 4.6 12 4.6s-7 0-8.9.5A3 3 0 0 0 1 7.2 31 31 0 0 0 .5 12 '
           '31 31 0 0 0 1 16.8a3 3 0 0 0 2.1 2.1c1.9.5 8.9.5 8.9.5s7 0 8.9-.5a3 3 0 0 0 2.1-2.1c.4-1.6.5-4.8.5-4.8s0-3.2-.5-4.8z"/><path fill="#fff" d="M9.8 15.1 15.5 12 9.8 8.9z"/></svg>')
yt_icon = lambda w=18: YT_ICON.format(w=w)


def card(v, lazy=True):
    sname = SERIES[v['s']]['short']
    code = f'<span class="vc-code">{e(v["c"])}</span>' if v['c'] else ''
    ans = f'<p class="vc-ans"><b>답</b>{e(v["a"])}</p>' if v['a'] else ''
    dur = f'<span class="vc-dur">{e(v["d"])}</span>' if v.get('d') else ''
    short = (f'<a class="vc-short" href="https://www.youtube.com/shorts/{v["sh"]}" target="_blank" rel="noopener">'
             f'{yt_icon(14)}쇼츠 보기</a>') if v.get('sh') else ''
    lazy_attr = ' loading="lazy"' if lazy else ''
    search = ' '.join([v['q'], v['a'], v['i'], v['c'], chapter_name(v), sname, str(v['ch'])+'장' if isinstance(v['ch'],int) and v['ch'] else '', {'rehab':'재활 2주기','acute':'급성기 5주기','c4':'요양 4주기'}.get(v['s'],'')]).lower()
    return (f'<article class="vc" data-s="{v["s"]}" data-ch="{v["s"]}-{v["ch"]}" data-n="{v["n"]}" data-k="{e(search)}">'
            f'<a class="vc-link" href="{e(watch_url(v))}" target="_blank" rel="noopener" aria-label="{e(v["q"])} - 유튜브에서 보기">'
            f'<span class="vc-thumb"><img src="https://i.ytimg.com/vi/{v["id"]}/mqdefault.jpg" alt="" width="320" height="180"{lazy_attr}>'
            f'{dur}<span class="vc-play">{yt_icon(46)}</span></span>'
            f'<span class="vc-meta"><span class="vc-tag vc-{v["s"]}">{e(sname)}</span>{code}</span>'
            f'<span class="vc-q">{e(v["q"])}</span></a>{ans}<p class="vc-item">{e(v["i"])}</p>{short}</article>')


# ---------------------------------------------------------------- videos.html
def tiles(videos):
    result=[]
    for s,(name,label,cycle,color,tint,path) in COURSES.items():
        count=sum(v['s']==s for v in videos)
        result.append(f'<a class="course" data-key="{s}" style="--tone:{color};--wash:{tint}" href="videos.html?s={s}"><svg viewBox="0 0 38 38" aria-hidden="true"><path d="{path}"/></svg><span><strong>{label} {cycle}</strong><small>강의 {count}편</small></span><i aria-hidden="true">↗</i></a>')
    return ''.join(result)

def build_videos_page(videos):
    page=(ROOT/'scripts/library.html').read_text(encoding='utf8')
    chapters={s:{str(k):v[0] for k,v in c.items()} for s,c in CHAPTERS.items()}
    for v in videos: chapters[v['s']].setdefault(str(v['ch']),'')
    ordered=sorted(videos,key=code_key)
    tags={'COURSES':tiles(videos),'CHAPTERS':json.dumps(chapters,ensure_ascii=False),'CARDS':'\n'.join(card(v) for v in ordered),
          'COUNT':str(sum(v['s'] in COURSES for v in videos)),'CHANNEL':CHANNEL_URL,'SUB':SUB_URL,'YT':yt_icon(19),'TILES':TILES}
    for k,v in tags.items(): page=page.replace('@@'+k+'@@',v)
    return page

TILES="""
.course-row{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:14px;margin-bottom:36px}
.course-row .course{position:relative;display:flex;align-items:center;gap:14px;padding:24px 17px;background:white;border:1px solid #e1e5e6;border-radius:16px;color:#182c36;text-decoration:none;transition:.18s;line-height:1.4}
.course-row .course:hover,.course-row .course[aria-current]{border-color:var(--tone);box-shadow:0 5px 16px #1333450c;transform:translateY(-2px)}
.course-row .course[aria-current]{background:var(--wash);box-shadow:inset 0 0 0 1px var(--tone)}
.course-row svg{box-sizing:border-box;width:51px;height:51px;flex:none;background:var(--wash);color:var(--tone);padding:10px;stroke:currentColor;stroke-width:2;fill:none;stroke-linejoin:round;stroke-linecap:round;border-radius:15px}
.course-row strong{display:block;letter-spacing:-.045em;font-size:clamp(16px,1.35vw,19px);font-weight:740;word-break:keep-all}
.course-row small{display:block;margin-top:4px;color:var(--tone);font-size:14px;font-weight:600}
.course-row i{position:absolute;right:13px;top:9px;color:var(--tone);font:18px Arial}
@media(max-width:1120px){.course-row{grid-template-columns:1fr 1fr}}
@media(max-width:650px){.course-row{gap:9px;margin-bottom:24px}.course-row .course{padding:14px 11px;gap:8px;flex-direction:column;align-items:start;border-radius:13px}.course-row svg{width:37px;height:37px;padding:6px;border-radius:11px}.course-row strong{font-size:clamp(13px,3.7vw,16px)}.course-row small{font-size:13px;margin:2px 0 0}}
"""

TEASER_CSS = r'''
.vt{background:var(--stone,#F2F2EF)}
.vt-head{display:flex;flex-wrap:wrap;justify-content:space-between;align-items:end;gap:20px 48px;margin-bottom:40px}
.vt-head p{margin-top:16px;max-width:32em;font-size:18px;color:#6B675C}
.vt-cta{display:flex;flex-wrap:wrap;gap:10px}
.vt-sub{background:#FF0033;color:#fff}.vt-sub:hover{background:#E0002D}
.vt-sub .yt path:first-child{fill:#fff}.vt-sub .yt path:last-child{fill:#FF0033}
.vt-series{display:grid;grid-template-columns:1fr 1fr;gap:20px;margin-bottom:44px}
.vt-sc{display:flex;align-items:center;gap:20px;padding:24px 26px;border-radius:24px;background:#fff;text-decoration:none;border:1px solid #E3E1DA;transition:border-color .2s}
.vt-sc:hover{border-color:#CDBF94}
.vt-sc b{display:block;font-size:20px;letter-spacing:-0.035em;line-height:1.35}
.vt-sc span{font-size:14px;color:#6B675C}
.vt-num{margin-left:auto;font-size:40px;font-weight:700;letter-spacing:-0.05em;line-height:1;white-space:nowrap}
.vt-num small{font-size:16px;margin-left:2px}
.vt-latest h3{font-size:18px;font-weight:700;letter-spacing:-0.03em;margin-bottom:18px}
.vt-grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:24px 20px}
.vt .vc{display:flex;flex-direction:column;gap:8px;min-width:0}
.vt .vc-link{display:flex;flex-direction:column;gap:10px;text-decoration:none}
.vt .vc-thumb{position:relative;display:block;aspect-ratio:16/9;border-radius:14px;overflow:hidden;background:#E8E6DF}
.vt .vc-thumb img{width:100%;height:100%;object-fit:cover;transition:transform .35s}
.vt .vc-link:hover .vc-thumb img{transform:scale(1.04)}
.vt .vc-dur{position:absolute;right:8px;bottom:8px;padding:2px 7px;border-radius:6px;background:rgba(20,19,15,.82);color:#fff;font-size:12px;font-weight:700}
.vt .vc-play{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;opacity:0;transition:opacity .2s;background:rgba(20,19,15,.18)}
.vt .vc-link:hover .vc-play{opacity:1}
.vt .vc-meta{display:flex;gap:6px;align-items:center}
.vt .vc-tag{display:inline-flex;align-items:center;min-height:22px;padding:0 8px;border-radius:999px;font-size:12px;font-weight:700}
.vt .vc-acute{background:#e6f0fc;color:#235aa1}.vt .vc-rehab{background:#f0ecfc;color:#5d4a9e}.vt .vc-basic{background:#1F1D17;color:#D2B65C}.vt .vc-c4{background:#EFE8D3;color:#6E5718}.vt .vc-app{background:#E3EEE6;color:#2E5A3B}
.vt .vc-code{font-size:13px;font-weight:700;color:#93762A}
.vt .vc-q{font-size:16px;font-weight:700;line-height:1.45;letter-spacing:-0.03em;color:#1F1D17}
.vt .vc-ans{font-size:14px;color:#4A473E;line-height:1.5}.vt .vc-ans b{color:#93762A;margin-right:5px}
.vt .vc-item{font-size:13px;color:#6B675C}
.vt .vc-short{align-self:flex-start;display:inline-flex;align-items:center;gap:6px;min-height:32px;padding:0 10px 0 8px;border-radius:999px;background:#fff;font-size:13px;font-weight:600;text-decoration:none;color:#4A473E}
.vt-more{margin-top:36px;display:flex;justify-content:center}
@media (max-width:960px){.vt-grid{grid-template-columns:repeat(2,minmax(0,1fr))}.vt-series{grid-template-columns:1fr}}
@media (max-width:640px){.vt-grid{grid-template-columns:1fr}.vt-grid .vc:nth-child(n+3){display:none}.vt-sc{padding:20px}.vt-num{font-size:32px}}
'''


def build_teaser(videos):
    latest = sorted((v for v in videos if v['s'] in COURSES), key=lambda v: v['n'])[:4]
    return f'''<!--VIDEOS-START-->
<style>{TEASER_CSS}{TILES}</style>
<section class="sec vt" id="videos">
  <div class="wrap">
    <div class="vt-head">
      <div><h2 class="h2">영상으로 보는<br>의료기관 인증 기준</h2>
      <p>우리 병원에 맞는 과정을 선택하고 장별·기준별 무료 강의를 만나보세요.</p></div>
      <div class="vt-cta">
        <a class="btn vt-sub" href="{SUB_URL}" target="_blank" rel="noopener">{yt_icon(20)}채널 구독하기</a>
        <a class="btn btn-ink" href="videos.html">인증 강의 {sum(v["s"] in COURSES for v in videos)}편 보기</a>
      </div>
    </div>
    <div class="course-row">{tiles(videos)}</div>
    <div class="vt-latest"><h3>최근 올라온 영상</h3>
      <div class="vt-grid">{"".join(card(v) for v in latest)}</div>
    </div>
    <div class="vt-more"><a class="btn btn-line" href="videos.html">장별·기준별로 골라 보기</a></div>
  </div>
</section>
<!--VIDEOS-END-->'''


def update_index(videos):
    p = ROOT / 'index.html'
    s = p.read_text(encoding='utf-8')
    block = build_teaser(videos)
    new = re.sub(r'<!--VIDEOS-START-->.*?<!--VIDEOS-END-->', lambda m: block, s, flags=re.S)
    if new == s and '<!--VIDEOS-START-->' not in s:
        raise SystemExit('index.html 에 <!--VIDEOS-START--> 표시가 없습니다')
    p.write_text(new, encoding='utf-8')


def build_sitemap():
    today = date.today().isoformat()
    urls = [('', '1.0'), ('videos.html', '0.9'), ('app.html', '0.6'), ('privacy.html', '0.3')]
    body = ''.join(f'<url><loc>{SITE}{u}</loc><lastmod>{today}</lastmod><priority>{pr}</priority></url>' for u, pr in urls)
    (ROOT / 'sitemap.xml').write_text(f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{body}</urlset>\n', encoding='utf-8')


def main():
    before = DATA.read_text(encoding='utf-8')
    videos = json.loads(before)
    if '--offline' not in sys.argv:
        print('새 영상',update_from_rss(videos),'편')
    after = json.dumps(videos, ensure_ascii=False, indent=1)
    DATA.write_text(after, encoding='utf-8')
    (ROOT / 'videos.html').write_text(build_videos_page(videos), encoding='utf-8')
    update_index(videos)
    if after != before or not (ROOT / 'sitemap.xml').exists() or '--sitemap' in sys.argv:
        build_sitemap()
    print('완료:', len(videos), '편')


if __name__ == '__main__':
    main()
