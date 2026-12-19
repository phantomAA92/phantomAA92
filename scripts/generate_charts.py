
#!/usr/bin/env python3
import html
import math
import os
import requests
from collections import defaultdict
USER = os.getenv("GITHUB_OWNER") or "phantomAA92"
TOKEN = os.getenv("GH_TOKEN") or os.getenv("GITHUB_TOKEN")
HEADERS = {"Authorization": f"token {TOKEN}"} if TOKEN else {}
OUT_DIR = os.path.join("assets", "github-charts")
LANG_DONUT = os.path.join(OUT_DIR, "languages-donut.svg")
REPOS_BAR = os.path.join(OUT_DIR, "top-repos-bar.svg")
BACKGROUND = "#0D1117"
TEXT = "#E6EDF3"
MUTED = "#8B949E"
GRID = "#30363D"
PALETTE = ["#58A6FF","#F0883E","#F85149","#3FB950","#A371F7","#DB61A2","#D29922","#39C5CF","#8B949E"]
os.makedirs(OUT_DIR, exist_ok=True)
def paginate(url, params=None):
    params = params or {"per_page":100,"page":1}
    results=[]
    while url:
        resp=requests.get(url, headers=HEADERS, params=params); resp.raise_for_status()
        results.extend(resp.json())
        link=resp.headers.get("Link",""); next_url=None
        if link:
            for p in link.split(","):
                if 'rel=\"next\"' in p:
                    next_url=p[p.find("<")+1:p.find(">")]; break
        if not next_url: break
        url=next_url; params=None
    return results
def list_repos_for_user(username):
    url=f"https://api.github.com/users/{username}/repos"
    repos=paginate(url, params={"per_page":100,"type":"owner"})
    if TOKEN:
        try:
            me=requests.get("https://api.github.com/user", headers=HEADERS); me.raise_for_status()
            if me.json().get("login","").lower()==username.lower():
                more=paginate("https://api.github.com/user/repos", params={"per_page":100,"affiliation":"owner"})
                repos_map={r["full_name"]:r for r in repos}
                for r in more:
                    if r.get("owner",{}).get("login","").lower()==username.lower():
                        repos_map[r["full_name"]]=r
                repos=list(repos_map.values())
        except requests.HTTPError:
            pass
    return [repo for repo in repos if not repo.get("private", False)]
def get_repo_languages(full_name):
    resp=requests.get(f"https://api.github.com/repos/{full_name}/languages", headers=HEADERS); resp.raise_for_status(); return resp.json()
def aggregate_languages(repos):
    total=defaultdict(int); repo_lang_bytes={}
    for r in repos:
        full=r["full_name"]
        try: langs=get_repo_languages(full)
        except requests.HTTPError: langs={}
        repo_lang_bytes[full]=sum(langs.values())
        for lang,b in langs.items(): total[lang]+=b
    return dict(total), repo_lang_bytes
def top_n(d,n=8): return dict(sorted(d.items(), key=lambda kv: kv[1], reverse=True)[:n])
def color(index): return PALETTE[index%len(PALETTE)]
def svg_text(x,y,text,size=14,fill=TEXT,weight="normal",anchor="start"):
    return f'<text x="{x}" y="{y}" fill="{fill}" font-size="{size}" font-weight="{weight}" text-anchor="{anchor}">{html.escape(str(text))}</text>'
def write_svg(path,content):
    with open(path,"w",encoding="utf-8") as file:
        file.write(f'<svg xmlns="http://www.w3.org/2000/svg" width="720" height="440" viewBox="0 0 720 440"><rect width="720" height="440" rx="18" fill="{BACKGROUND}"/>{content}</svg>')
    print("Saved",path)
def render_donut(labels,data):
    total=sum(data); cx=210; cy=250; outer=132; inner=82; angle=-math.pi/2; parts=[]
    parts.append(svg_text(30,48,"Language distribution",22,TEXT,"bold"))
    for index,value in enumerate(data):
        next_angle=angle+2*math.pi*value/total
        x1=cx+outer*math.cos(angle); y1=cy+outer*math.sin(angle)
        x2=cx+outer*math.cos(next_angle); y2=cy+outer*math.sin(next_angle)
        ix2=cx+inner*math.cos(next_angle); iy2=cy+inner*math.sin(next_angle)
        ix1=cx+inner*math.cos(angle); iy1=cy+inner*math.sin(angle)
        large=1 if next_angle-angle>math.pi else 0
        path=f"M {x1:.2f} {y1:.2f} A {outer} {outer} 0 {large} 1 {x2:.2f} {y2:.2f} L {ix2:.2f} {iy2:.2f} A {inner} {inner} 0 {large} 0 {ix1:.2f} {iy1:.2f} Z"
        parts.append(f'<path d="{path}" fill="{color(index)}" stroke="{BACKGROUND}" stroke-width="3"/>')
        angle=next_angle
    parts.append(svg_text(cx,cy-3,"LANGUAGES",11,MUTED,"bold","middle"))
    parts.append(svg_text(cx,cy+18,f"{len(data)} categories",12,TEXT,"normal","middle"))
    for index,(label,value) in enumerate(zip(labels,data)):
        y=140+index*29
        parts.append(f'<circle cx="405" cy="{y-5}" r="6" fill="{color(index)}"/>')
        parts.append(svg_text(422,y,label,15))
    write_svg(LANG_DONUT,"".join(parts))
def render_repos(labels,data):
    parts=[svg_text(30,48,"Largest public repositories by code volume",22,TEXT,"bold"),
           svg_text(255,82,"Code bytes (MB)",12,MUTED)]
    max_value=max(data,default=1) or 1
    for index,(label,value) in enumerate(zip(labels,data)):
        y=112+index*37
        short_label=label if len(label)<=26 else label[:23]+"..."
        parts.append(svg_text(30,y+5,short_label,13))
        parts.append(f'<rect x="255" y="{y-12}" width="350" height="16" rx="8" fill="{GRID}"/>')
        parts.append(f'<rect x="255" y="{y-12}" width="{350*value/max_value:.1f}" height="16" rx="8" fill="{color(index)}"/>')
        parts.append(svg_text(620,y+2,f"{value:.2f}",12,MUTED))
    parts.append(svg_text(30,414,"Public repositories, ranked by GitHub-reported language bytes",11,MUTED))
    write_svg(REPOS_BAR,"".join(parts))
def main():
    print("Listing repos for", USER)
    repos=list_repos_for_user(USER); print("Found", len(repos), "repos")
    langs_total, repo_bytes = aggregate_languages(repos)
    if not langs_total: print("No language data. Exiting."); return
    top_langs=top_n(langs_total,8); others=sum(langs_total.values())-sum(top_langs.values())
    labels=list(top_langs.keys()); data=list(top_langs.values())
    if others>0: labels.append("Other"); data.append(others)
    total_bytes=sum(data)
    labels=[f"{label}  {value/total_bytes:.1%}" for label,value in zip(labels,data)]
    render_donut(labels,data)
    top_repos=top_n({repo:size for repo,size in repo_bytes.items() if size>0},8)
    repo_labels=[repo.split("/",1)[-1] for repo in top_repos]
    repo_data=[round(size/(1024*1024),2) for size in top_repos.values()]
    render_repos(repo_labels,repo_data)
if __name__=="__main__": main()
