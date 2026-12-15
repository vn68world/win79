from pathlib import Path
from zipfile import ZipFile
from xml.etree import ElementTree as ET
from html import escape
import re, json

ROOT=Path(__file__).parent
NS={'w':'http://schemas.openxmlformats.org/wordprocessingml/2006/main','r':'http://schemas.openxmlformats.org/officeDocument/2006/relationships'}
W='{'+NS['w']+'}'
UPDATED={'win79':'2026-03-19','game-bai':'2026-04-02','no-hu':'2026-04-13','ban-ca':'2026-05-06','xo-so':'2026-05-21','the-thao':'2026-06-11','khuyen-mai-win79':'2026-06-30','huong-dan':'2026-11-10','chinh-sach-bao-mat':'2026-07-24','gioi-thieu':'2026-08-18','choi-co-trach-nhiem':'2026-09-14','dieu-kien-dieu-khoan':'2026-10-07'}
FILES={'win79':'index.html','game-bai':'game-bai.html','no-hu':'no-hu.html','ban-ca':'ban-ca.html','xo-so':'xo-so.html','the-thao':'the-thao.html','khuyen-mai-win79':'khuyen-mai-win79.html','gioi-thieu':'gioi-thieu.html','huong-dan':'huong-dan.html','dieu-kien-dieu-khoan':'dieu-kien-dieu-khoan.html','chinh-sach-bao-mat':'chinh-sach-bao-mat.html','choi-co-trach-nhiem':'choi-co-trach-nhiem.html'}
def text(el): return ''.join(t.text or '' for t in el.findall('.//w:t',NS))
def getmeta(doc):
    paras=[]; body=doc.find('w:body',NS)
    for el in body:
        if el.tag==W+'p': paras.append(text(el).strip())
    vals={}
    for i,t in enumerate(paras):
        if t.startswith('3、title') and i+1<len(paras): vals['title']=paras[i+1]
        if t.startswith('4、description') and i+1<len(paras): vals['description']=paras[i+1]
    return vals

def inline(el,rels):
    out=[]
    for child in el:
        tag=child.tag.split('}')[-1]
        if tag=='r':
            val=''.join(escape(t.text or '') for t in child.findall('.//w:t',NS))
            if child.find('w:rPr/w:b',NS) is not None: val=f'<strong>{val}</strong>'
            if child.find('w:rPr/w:i',NS) is not None: val=f'<em>{val}</em>'
            out.append(val)
        elif tag=='hyperlink':
            rid=child.attrib.get('{'+NS['r']+'}id',''); label=''.join(escape(t.text or '') for t in child.findall('.//w:t',NS))
            href=rels.get(rid,'#'); rel=' rel="nofollow noopener noreferrer"' if href.startswith(('http://','https://','//')) else ''; out.append(f'<a href="{escape(href,quote=True)}"{rel}>{label}</a>')
    return ''.join(out)
def relmap(z):
    try: root=ET.fromstring(z.read('word/_rels/document.xml.rels'))
    except KeyError:return {}
    return {x.attrib['Id']:x.attrib['Target'] for x in root}
def listkind(el):
    n=el.find('w:pPr/w:numPr/w:numId',NS)
    if n is None:return None
    # Read numbering definitions for bullet vs numbered list.
    return 'ul'
def render(docx, homepage=False):
    z=ZipFile(docx); root=ET.fromstring(z.read('word/document.xml')); body=root.find('w:body',NS); rels=relmap(z)
    els=list(body); active=False; saw_h1=False; body_first=True; out=[]; list_tag=None; image_meta=[]
    # Image metadata tables precede the正文 separator. Extract image names and SEO attributes.
    for el in els:
      if el.tag==W+'tbl':
       rows=[[text(c).strip() for c in row.findall('w:tc',NS)] for row in el.findall('w:tr',NS)]
       flat=' '.join(' '.join(r) for r in rows)
       if '文件名' in flat or '图片名称' in flat or '名称' in flat:
        labels={row[0].strip().lower():row for row in rows if row}
        width=max(len(row) for row in rows)
        for col in range(1,width):
         d={k:(v[col].strip() if col<len(v) else '') for k,v in labels.items()}
         filename=next((v for k,v in d.items() if '文件名' in k or '图片名称' in k or k=='名称'), '')
         alt=next((v for k,v in d.items() if k=='alt'), '')
         title=next((v for k,v in d.items() if 'title' in k), '')
         pos=next((v for k,v in d.items() if '建议位置' in k), '')
         if filename and filename.lower().endswith(('.webp','.png','.jpg','.jpeg')):image_meta.append((filename,alt,title,pos))
    # Also read image metadata written as paragraphs rather than tables.
    allparas=[text(el).strip() for el in els if el.tag==W+'p']
    for i,line in enumerate(allparas):
      m=re.search(r'([^：:]+\.(?:webp|png|jpe?g))',line,re.I)
      if m:
       filename=m.group(1).strip()
       window=' '.join(allparas[max(0,i-5):i+1])
       altm=re.search(r'ALT(?:（[^）]*）)?[:：]\s*([^，。]+)',window,re.I)
       titlem=re.search(r'Title(?:（[^）]*）)?[:：]\s*([^，。]+)',window,re.I)
       position=next((x.split('：',1)[-1].strip() for x in reversed(allparas[max(0,i-5):i]) if '建议位置' in x), '')
       image_meta.append((filename,altm.group(1).strip() if altm else '',titlem.group(1).strip() if titlem else '',position))
    # Remove duplicate metadata in reading order, keep existing asset names only.
    metas=[]
    for f,a,t,*rest in image_meta:
      if (ROOT/'assets'/f).exists() and f not in [x[0] for x in metas]:metas.append((f,a,t,rest[0] if rest else ''))
    # Match each image to its corresponding placement note in document order.
    placement_notes=[x for x in allparas if '建议位置' in x]
    metas=[(f,a,t,placement_notes[i].split('：',1)[-1].strip() if i<len(placement_notes) else pos) for i,(f,a,t,pos) in enumerate(metas)]
    used=set()
    def add_image(item):
      f,a,t,pos=item
      used.add(f)
      return f'<figure class="doc-image"><img src="assets/{escape(f,quote=True)}" alt="{escape(a or t or f,quote=True)}" title="{escape(t or a or f,quote=True)}" loading="lazy"></figure>'
    def close_list():
      nonlocal list_tag
      if list_tag:out.append(f'</{list_tag}>');list_tag=None
    for el in els:
      if el.tag==W+'p':
       tx=text(el).strip()
       if not active:
        style0=el.find('w:pPr/w:pStyle',NS); st0=style0.attrib.get(W+'val','') if style0 is not None else ''
        if '正文' in tx:
         active=True
         continue
        elif st0.lower()=='heading1':
         if saw_h1:active=True
         else:saw_h1=True
        if not active:continue
       if not tx:close_list();continue
       style=el.find('w:pPr/w:pStyle',NS); st=style.attrib.get(W+'val','') if style is not None else ''
       if body_first and not st.lower().startswith('heading'):
        close_list();out.append(f'<h1>{inline(el,rels)}</h1>');body_first=False
        if not homepage and metas:out.append(add_image(metas[0]))
        continue
       body_first=False
       if st.lower().startswith('heading'):
        close_list(); level=re.search(r'(\d+)',st); level=int(level.group(1)) if level else 2; level=max(1,min(level,4))
        if level==1 and not body_first:level=2
        body_first=False
        heading=tx.lower()
        out.append(f'<h{level}>{inline(el,rels)}</h{level}>')
        if level==1 and not homepage and metas and not used:out.append(add_image(metas[0]))
        for item in metas:
         pos=item[3].lower()
         target=re.search(r'【([^】]+)】',pos)
         if item[0] not in used and target and target.group(1).lower() in heading:out.append(add_image(item))
       elif el.find('w:pPr/w:numPr',NS) is not None:
        desired=listkind(el)
        if list_tag!=desired:close_list();out.append(f'<{desired}>');list_tag=desired
        out.append(f'<li>{inline(el,rels)}</li>')
       else:
        close_list();out.append(f'<p>{inline(el,rels)}</p>')
        # Place first illustration immediately after the opening paragraph block.
        if len(out)>=2 and out[-1].startswith('<p>') and out[-2].startswith('<p>'):
         for item in metas:
          if item[0] not in used and '引言' in item[3]:out.append(add_image(item))
      elif active and el.tag==W+'tbl':
       if any('正文' in text(p) for p in el.findall('.//w:p',NS)):continue
       close_list();rows=[]
       for row in el.findall('w:tr',NS):
        cells=[]
        for c in row.findall('w:tc',NS):
         paras=[f'<p>{inline(p,rels)}</p>' for p in c.findall('w:p',NS) if text(p).strip()]
         cells.append(''.join(paras))
        rows.append(cells)
       if rows:
        out.append('<div class="table-scroll"><table><tbody>')
        for ri,row in enumerate(rows):
         out.append('<tr>'+''.join(('<th>'+c+'</th>') if ri==0 else ('<td>'+c+'</td>') for c in row)+'</tr>')
        out.append('</tbody></table></div>')
    close_list()
    for item in metas:
     if item[0] not in used:out.append(add_image(item))
    return ''.join(out),getmeta(root)

for key,page in FILES.items():
 docx=ROOT/'article'/f'{key}.docx'
 if not docx.exists():raise SystemExit(f'Missing {docx}')
 body,meta=render(docx, homepage=(key=='win79'))
 body=re.sub(r'<p>[^<]*正文[^<]*</p>','',body)
 if '<h1>' not in body: body=re.sub(r'<h2>(.*?)</h2>',r'<h1>\1</h1>',body,count=1)
 # Keep exactly one page H1 even if the source uses several Heading 1 paragraphs.
 seen_h1=[0]
 def normalize_h1(m):
  seen_h1[0]+=1
  return m.group(0) if seen_h1[0]==1 else '<h2>'+m.group(1)+'</h2>'
 body=re.sub(r'<h1>(.*?)</h1>',normalize_h1,body,flags=re.S)
 date_iso=UPDATED[key]
 date_label=f'{date_iso[8:10]}/{date_iso[5:7]}/{date_iso[:4]}'
 body=re.sub(r'(</h1>)',rf'\1<p class="updated-date">Cập nhật lần cuối: <time datetime="{date_iso}">{date_label}</time></p>',body,count=1)
 # Turn the FAQ section into native accessible disclosure widgets and build matching JSON-LD.
 qa=[]
 faq=re.search(r'(<h2>[^<]*(?:Câu Hỏi Thường Gặp|FAQ)[^<]*</h2>)(.*?)(?=<h2>|$)',body,re.S|re.I)
 if faq:
  section=faq.group(2); questions=list(re.finditer(r'<h3>(.*?)</h3>',section,re.S))
  if questions:
   folded=[]
   for qi,q in enumerate(questions):
    answer_start=q.end(); answer_end=questions[qi+1].start() if qi+1<len(questions) else len(section)
    answer=re.sub(r'<p>\s*</p>','',section[answer_start:answer_end]).strip()
    question=re.sub(r'<.*?>','',q.group(1)).strip()
    if answer:
     qa.append({'@type':'Question','name':question,'acceptedAnswer':{'@type':'Answer','text':re.sub(r'<.*?>',' ',answer).strip()}})
     folded.append(f'<details class="faq-item"><summary>{q.group(1)}</summary><div class="faq-answer">{answer}</div></details>')
   if folded:body=body[:faq.start(2)]+'<div class="faq-list">'+''.join(folded)+'</div>'+body[faq.end(2):]
 path=ROOT/page; html=path.read_text(encoding='utf8')
 start=html.index('<article class="home-article"'); end=html.index('</article>',start)+len('</article>')
 html=html[:start]+f'<article class="home-article" data-home-article="{str(key=="win79").lower()}">{body}</article>'+html[end:]
 if meta.get('title'): html=re.sub(r'<title>.*?</title>',f'<title>{escape(meta["title"])} | Win79</title>',html,count=1)
 if meta.get('description'): html=re.sub(r'<meta name="description" content=".*?">',f'<meta name="description" content="{escape(meta["description"],quote=True)}">',html,count=1)
 # Add static-site SEO metadata and a page-specific featured image.
 canonical=f'https://gamewin79.co.com/{"" if key=="win79" else key}'
 featured=re.search(r'<img[^>]+src="assets/([^"]+)"[^>]+alt="([^"]*)"[^>]*>',body)
 image_url=f'https://gamewin79.co.com/assets/{featured.group(1)}' if featured else 'https://gamewin79.co.com/assets/win79game-logo.webp'
 image_alt=featured.group(2) if featured else 'Win79'
 seo_title=meta.get('title') or key.replace('-',' ').title()
 seo_desc=meta.get('description') or ''
 tags=[f'<meta property="og:locale" content="vi_VN">',f'<meta property="og:type" content="website">',f'<meta property="og:title" content="{escape(seo_title,quote=True)}">',f'<meta property="og:description" content="{escape(seo_desc,quote=True)}">',f'<meta property="og:url" content="{canonical}">','<meta property="og:site_name" content="Win79">',f'<meta property="og:image" content="{image_url}">',f'<meta property="og:image:alt" content="{escape(image_alt,quote=True)}">','<meta name="twitter:card" content="summary_large_image">',f'<meta name="twitter:title" content="{escape(seo_title,quote=True)}">',f'<meta name="twitter:description" content="{escape(seo_desc,quote=True)}">',f'<meta name="twitter:image" content="{image_url}">']
 html=re.sub(r'<link rel="canonical" href="[^"]+">',f'<link rel="canonical" href="{canonical}">',html,count=1)
 html=html.replace('</head>',f'<meta property="og:updated_time" content="{date_iso}T00:00:00+07:00"><meta property="article:modified_time" content="{date_iso}T00:00:00+07:00"></head>',1)
 if '<meta property="og:locale"' in html: html=re.sub(r'<meta property="og:locale"[^>]*>.*?(?=<script type="application/ld\+json">|</head>)',''.join(tags),html,count=1,flags=re.S)
 else: html=html.replace('</head>',''.join(tags)+'</head>',1)
 if key=='win79':html=html.replace('<link rel="stylesheet" href="assets/site.css">','<link rel="preload" as="image" href="assets/slide.webp" fetchpriority="high"><link rel="stylesheet" href="assets/site.css">',1)
 page_schema=json.dumps({'@context':'https://schema.org','@type':'WebPage','name':seo_title,'url':canonical,'dateModified':date_iso},ensure_ascii=False).replace('</','<\\/')
 html=html.replace('</head>',f'<script type="application/ld+json">{page_schema}</script></head>',1)
 if qa:
  schema=json.dumps({'@context':'https://schema.org','@type':'FAQPage','mainEntity':qa},ensure_ascii=False).replace('</','<\\/')
  html=html.replace('</head>',f'<script type="application/ld+json">{schema}</script></head>',1)
 # Mark every off-site link nofollow, including links emitted by the shared page template.
 def nofollow(m):
  tag=m.group(0)
  if re.search(r'href="(?:https?:)?//',tag) and 'nofollow' not in tag:
   tag=re.sub(r'rel="[^"]*"', 'rel="nofollow noopener noreferrer"',tag) if 'rel=' in tag else tag[:-1]+' rel="nofollow noopener noreferrer">'
  return tag
 html=re.sub(r'<a\b[^>]*>',nofollow,html)
 html=re.sub(r'href="index\.html(?:([?#][^"]*))?"',r'href="/\1"',html)
 html=re.sub(r'href="([a-z0-9-]+)\.html([?#][^"]*)?"',lambda m:'href="/'+m.group(1)+(m.group(2) or '')+'"',html)

 path.write_text(html,encoding='utf8')
 print(page,'rendered',len(body),'chars; images metadata',len(re.findall(r'<figure class="doc-image">',body)))
