"""Atualiza somente dados públicos. Execute a partir da raiz do repositório."""
from datetime import date, timedelta
import json
from pathlib import Path
import re
from urllib.request import Request, urlopen

USER = "thlsdevloper"
ASSETS = Path("assets")
BASE = f"https://github.com/{USER}"
API = f"https://api.github.com/users/{USER}"
THEMES = {
    "": dict(bg="#071917", line="#21534a", accent="#56efb5", label="#ccede4",
             cells=["#16312e", "#155744", "#198769", "#32bc86", "#56efb5"],
             body=["#fff4aa","#8affc7","#56efb5","#48d7a4","#3bc797","#30b787","#20a476","#188868"]),
    "-light": dict(bg="#f4faf8", line="#c4dfd7", accent="#006b53", label="#284940",
                   cells=["#dcece7","#96d8bf","#52ba95","#198460","#04543e"],
                   body=["#075444","#06725a","#098467","#129572","#25a482","#42b792","#5cc6a5","#78d2b3"]),
}


def get(url):
    request = Request(url, headers={"User-Agent": "thlsdevloper-profile", "Accept-Language": "en"})
    with urlopen(request, timeout=30) as response:
        return response.read().decode()


def canvas(height, theme):
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="960" height="{height}" viewBox="0 0 960 {height}">
<rect x="1" y="1" width="958" height="{height-2}" rx="15" fill="{theme['bg']}" stroke="{theme['line']}" stroke-width="2"/>
<g font-family="monospace" fill="{theme['accent']}">'''


def stats(values, theme):
    out = [canvas(122, theme)]
    for i, (title, value) in enumerate(values):
        x = 120 + i * 240
        if i:
            out.append(f"""<path d="M{x-120} 25v72" stroke="{theme['line']}"/>""")
        out.append(f'<text text-anchor="middle" x="{x}" y="56" font-size="36" font-weight="bold">{value}</text>')
        out.append(f"""<text text-anchor="middle" x="{x}" y="91" fill="{theme['label']}" font-size="18">{title}</text>""")
    return "\n".join(out) + "</g></svg>"


def calendar():
    html = get(BASE.replace(".com/", ".com/users/") + "/contributions")
    tips = dict(re.findall(r'<tool-tip [^>]*for="([^"]+)"[^>]*>([^<]+)', html))
    days = {}
    for tag in re.findall(r'<td [^>]*data-date=[^>]+>', html):
        attr = dict(re.findall(r'([\w-]+)="([^"]*)"', tag))
        tip = tips[attr["id"]]
        number = re.match(r'(No|[\d,]+) contributions? on ', tip)
        if not number:
            raise ValueError("Formato inesperado no calendário")
        days[date.fromisoformat(attr["data-date"])] = (int(attr["data-level"]), int(number[1].replace(",", "").replace("No", "0")))
    if len(days) < 350:
        raise ValueError("Calendário incompleto")
    return days


def snake(days, theme):
    colors = theme["cells"]
    start = min(days) - timedelta(days=(min(days).weekday()+1) % 7)
    width = (max(days)-start).days // 7 + 1
    left = (960 - width*17 + 3)//2
    out = [canvas(166, theme)]
    points = []
    for row in range(7):
        indices = range(width) if not row % 2 else reversed(range(width))
        for col in indices:
            key = start + timedelta(days=col*7+row)
            if key not in days:
                continue
            x, y = left+col*17, 25+row*17
            level = days[key][0]
            out.append(f'<rect x="{x}" y="{y}" width="14" height="14" rx="3" fill="{colors[level]}">')
            if level:
                t = (len(points)+1)/(len(days)+2)
                out.append(f'<animate attributeName="fill" dur="20s" repeatCount="indefinite" calcMode="discrete" keyTimes="0;{t:.5f};1" values="{colors[level]};{colors[0]};{colors[level]}"/>')
            out.append('</rect>')
            points.append(f"{x} {y}")
    route = ";".join(["-20 25"] + points + ["980 127"])
    for i in reversed(range(8)):
        shade = theme["body"][i]
        out.append(f'<g transform="translate(-20 25)"><animateTransform attributeName="transform" type="translate" values="{route}" dur="20s" begin="{i*0.054:.3f}s" repeatCount="indefinite"/>')
        out.append(f'<rect width="15" height="15" rx="5" fill="{shade}"/>')
        if i == 0:
            out.append(f"""<path d="M4 5h2v3H4zM10 5h2v3h-2z" fill="{theme['bg']}"/>""")
        out.append("</g>")
    return "\n".join(out) + "</g></svg>"


def projects(repos):
    candidates = [r for r in repos if not r["fork"] and not r["archived"] and r["name"].lower()!=USER and r["size"]]
    candidates.sort(key=lambda r: (r["stargazers_count"], r["pushed_at"] or ""), reverse=True)
    lines = []
    for repo in candidates[:3]:
        name = repo["name"]
        if not re.fullmatch(r"[A-Za-z0-9_.-]+", name):
            continue
        language = repo["language"] or "Código aberto"
        lines.append(f"- [**{name}**]({BASE}/{name}) · {language}")
    lines.append(f"- [**Terminal do perfil**]({BASE}/{USER}) · Python e GitHub Actions para atualizar estatísticas e animar o calendário de contribuições.")
    return "\n".join(lines)


def main():
    user = json.loads(get(API))
    repos = []
    for page in range(1, user["public_repos"]//100+2):
        batch = json.loads(get(f"{API}/repos?type=owner&per_page=100&page={page}"))
        repos.extend(r for r in batch if not r["private"] and r["owner"]["login"].lower()==USER)
        if len(batch) < 100:
            break
    days = calendar()
    total = sum(n for _, n in days.values())
    active = sum(n > 0 for _, n in days.values())
    values = [("Contribuições",total),("Dias ativos",active),("Repos públicos",len(repos)),("Estrelas",sum(r["stargazers_count"] for r in repos))]
    print(values)
    md = Path("README.md")
    head, rest = md.read_text(encoding="utf8").split("<!-- projects -->")
    _, tail = rest.split("<!-- /projects -->")
    md.write_text(head+"<!-- projects -->\n"+projects(repos)+"\n<!-- /projects -->"+tail, encoding="utf8")
    for suffix, theme in THEMES.items():
        (ASSETS/f"stats{suffix}.svg").write_text(stats(values, theme),encoding="utf8")
        (ASSETS/f"snake{suffix}.svg").write_text(snake(days, theme),encoding="utf8")


if __name__ == "__main__":
    main()
