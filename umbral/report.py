"""Render a portable audit without sending data to third parties."""
from collections import Counter
from html import escape


LABEL = {"required": "Campo vacío", "type": "Formato inválido", "range": "Fuera de rango",
         "duplicate": "Clave repetida", "choice": "Valor fuera de catálogo", "width": "Ancho de fila"}


def render(report, changes=None):
    style = """
    :root{font:16px/1.5 system-ui;color:#20263c;background:#f2f1f8}*{box-sizing:border-box}
    body{max-width:1220px;margin:auto;padding:28px 5vw}nav{font-weight:800;border-bottom:1px solid #bbc0d0;padding-bottom:18px}
    header{background:#22273e;color:white;padding:clamp(24px,4vw,56px);margin:24px 0;border-radius:15px}
    h1{font-size:clamp(34px,5vw,70px);letter-spacing:-.06em;line-height:1.05;margin:12px 0}
    small{letter-spacing:.12em;font-weight:700}header small{color:#b2adff}h2{font-size:21px;letter-spacing:-.04em}
    .stats,.profiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(165px,1fr));gap:12px}
    article,section{background:white;border:1px solid #dadce7;border-radius:10px;padding:18px}article b{display:block;font-size:34px}
    section{margin:14px 0;overflow:auto}.track{background:#e7e7f3;border-radius:5px;height:9px;overflow:hidden;margin:9px 0}
    .track i{display:block;background:#7060d6;height:100%}table{width:100%;border-collapse:collapse;text-align:left}
    td,th{padding:9px;border-bottom:1px solid #dddfea}thead{background:#f4f3fa}input,select{font:inherit;padding:8px;max-width:100%}
    .filters{display:flex;flex-wrap:wrap;gap:12px;margin-bottom:12px}.tag{color:#5948a9;font-weight:650}
    footer{font-size:13px;color:#535d71;margin:20px 0}@media print{.filters{display:none}body{padding:0}}
    """
    esc = lambda v: escape(str(v), quote=True)
    total = report["rows"]
    issues = report["issues"]
    stats = "".join(f"<article>{label}<b>{value}</b></article>" for label, value in
                    [("Registros", total), ("Filas válidas", total-report["bad_rows"]),
                     ("Filas con errores", report["bad_rows"]), ("Hallazgos", len(issues))])
    profiles = []
    for col in report["contract"]["columns"]:
        filled = total-report["empty"].get(col, 0)
        pct = round(filled*100/total, 1) if total else 0
        profiles.append(f'<div><b>{esc(col)}</b><div class="track"><i style="width:{pct}%"></i></div>'
                        f'{filled} de {total} presentes</div>')
    counts = Counter(i["rule"] for i in issues)
    options = "".join(f'<option value="{esc(k)}">{esc(LABEL[k])} ({n})</option>'
                      for k, n in sorted(counts.items()))
    rows = "".join(f'<tr data-rule="{esc(i["rule"])}"><td>{i["row"]}</td><td>{esc(i["key"])}</td>'
                   f'<td>{esc(i["column"])}</td><td class="tag">{LABEL[i["rule"]]}</td></tr>' for i in issues)
    script = """
    const q=document.querySelector('#q'),rule=document.querySelector('#rule'),rows=[...document.querySelectorAll('tr[data-rule]')];
    function filter(){let n=0;for(const row of rows){row.hidden=(rule.value && row.dataset.rule!==rule.value)||
      !row.textContent.toLowerCase().includes(q.value.toLowerCase());if(!row.hidden)n++;}
      document.querySelector('#count').textContent=n+' hallazgos visibles';}
    q.oninput=filter;rule.onchange=filter;filter();
    """
    comparison = ""
    if changes is not None:
        parts = []
        for group, title in (("resolved", "Corregidos"), ("added", "Nuevos")):
            entries = changes[group]
            items = "".join(f'<tr><td>{esc(i["key"])}</td><td>{esc(i["column"])}</td>'
                            f'<td>{LABEL[i["rule"]]}</td><td>{i["count"]}</td></tr>' for i in entries)
            table = ('<table><thead><tr><th>Clave</th><th>Columna</th><th>Regla</th><th>Casos</th></tr></thead>'
                     f'<tbody>{items}</tbody></table>') if entries else "<p>Sin cambios en este grupo.</p>"
            parts.append(f'<details><summary>{title} · {sum(i["count"] for i in entries)}</summary>{table}</details>')
        comparison = ('<section><h2>Cambios desde la entrega anterior</h2>' + "".join(parts) +
                      f'<p>Persistentes · {changes["persistent"]}</p></section>')
    return f"""<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
    <title>Umbral · {esc(report['source'])}</title><style>{style}</style><nav>◧ &nbsp; UMBRAL</nav>
    <header><small>INFORME DE CALIDAD</small><h1>{esc(report['contract']['name'])}</h1>Archivo analizado · {esc(report['source'])}</header>
    <div class="stats">{stats}</div>{comparison}<section><h2>Completitud por columna</h2><div class="profiles">{''.join(profiles)}</div></section>
    <section><h2>Explorar hallazgos</h2><div class="filters"><label>Buscar <input id="q" type="search"></label>
    <label>Regla <select id="rule"><option value="">Todas</option>{options}</select></label></div>
    <p id="count" aria-live="polite">{len(issues)} hallazgos visibles</p><table><thead><tr><th>Registro</th><th>Clave</th><th>Columna</th><th>Hallazgo</th></tr></thead>
    <tbody>{rows}</tbody></table></section><footer>Los registros se numeran desde 1, después del encabezado.</footer><script>{script}</script></html>"""
