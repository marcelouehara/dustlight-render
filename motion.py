"""Video longo do Dustlight Films em MOTION (16:9, ~9 min), 100% animado em HyperFrames, sem imagem de IA (desde 16/12/2026).
O motor de cenas e o mesmo do Dux Mundi (repo publico marcelouehara/duxmundi-render, baixado em motor/ pelo motion.yml),
com MARCA=dustlight: preto e dourado do logo, mapa de papel envelhecido, Playfair nos titulos, nomes em ingles, cena "espaco".

JOB (env, JSON = client_payload.job): {"id", "title", "youtube_description", "thumb_text", "thumb_paises": [ISO3],
  "hashtags": [], "chapters": [{"title", "first_scene"}], "scenes": [{"narration", "cena": {"tipo", ...}}],
  "fontes": [titulos], "fontes_url": [urls], "pergunta", "publicar_em"?, "teste"?, "previa"?}
teste: 6 cenas, nao sobe. previa: video inteiro, sobe NAO LISTADO (so com o link) para o Marcelo aprovar.
Voz: Fish Adrian no modelo gratis s2.1-pro-free; nunca cai para o s1 pago.
Saida: out/longo.json, out/thumb.jpg, out/longo.mp4.
"""
import json
import os
import shutil
import sys
from concurrent.futures import ThreadPoolExecutor

os.environ.setdefault("MARCA", "dustlight")
sys.path.insert(0, os.path.abspath("motor"))
import comum as cm  # noqa: E402
import geo_hf as g  # noqa: E402
import capa_ia  # noqa: E402

MAX_CENAS = 56
VOZ = "bf322df2096a46f18c579d0baa36f41d"  # Adrian
AVISO_DESC = "Animated maps and graphics. Narration based on documented historical facts."

job = json.loads(os.environ["JOB"])
teste, previa = bool(job.get("teste")), bool(job.get("previa"))
for p in ("work", "out"):
    os.makedirs(p, exist_ok=True)
PROJ = os.path.abspath("work/proj")
shutil.rmtree(PROJ, ignore_errors=True)
os.makedirs(f"{PROJ}/assets/audio", exist_ok=True)
res = {"id": job["id"], "title": job["title"], "teste": teste, "previa": previa}

cenas = job["scenes"][:MAX_CENAS]
capitulos = {max(0, int(c["first_scene"]) - 1): (k + 1, c["title"]) for k, c in enumerate(job.get("chapters") or [])}
capitulos = {k: v for k, v in capitulos.items() if k < len(cenas)}

with ThreadPoolExecutor(3) as ex:
    list(ex.map(lambda ic: cm.fish(ic[1]["narration"], f"{PROJ}/assets/audio/f{ic[0]:02d}.mp3", VOZ), enumerate(cenas)))
duracoes = [round(cm.dur(f"{PROJ}/assets/audio/f{i:02d}.mp3"), 2) for i in range(len(cenas))]
print("voz ok", round(sum(duracoes)), "s", flush=True)

total, marcas, tipos = g.montar_projeto(PROJ, cenas, duracoes, capitulos)
res["tipos"] = {t: tipos.count(t) for t in sorted(set(tipos))}
print("projeto ok", total, "s", res["tipos"], flush=True)
cm.run(*cm.HF, "render", PROJ, "-o", os.path.abspath("work/anim.mp4"), "--crf", "20", "--quiet", quiet=False)
cm.mixar("work/anim.mp4", "out/longo.mp4", total, musica=f"{cm.AQUI}/audio/fundo.mp3")
res["duracao"] = round(cm.dur("out/longo.mp4"))
res["capitulos"] = marcas

# capa: texto grande + silhueta do pais (ou so o texto, se a historia nao tiver pais)
CAPA = os.path.abspath("work/capa")
os.makedirs(CAPA, exist_ok=True)
# capa com ilustracao do tema (kie); se a IA falhar, a capa antiga
if not capa_ia.gerar("dustlight", job, CAPA):
    open(f"{CAPA}/index.html", "w").write(g.capa_html(job.get("thumb_text") or job["title"], job.get("thumb_paises") or []))
shutil.copy(f"{PROJ}/hyperframes.json", f"{CAPA}/hyperframes.json")
cm.run(*cm.HF, "snapshot", CAPA, "--at", "0.5", "--no-end", "-o", os.path.abspath("work/capa_snap"), quiet=False)
png = next(os.path.join(dp, f) for dp, _, fs in os.walk("work/capa_snap") for f in fs if f.endswith(".png"))
cm.run("ffmpeg", "-y", "-i", png, "-vf", "scale=1280:720", "-q:v", "2", "out/thumb.jpg")

tags = [h.replace("#", "").strip() for h in job.get("hashtags") or [] if h.strip()]
fontes = " | ".join(f"{t} {u}" for t, u in zip(job.get("fontes") or [], job.get("fontes_url") or []))
CTA_EBOOK = "🎬 Want to make AI videos on autopilot? Full guide + free bot (in Portuguese): https://datadux.com.br/ebook/guia-ia-videos-automaticos"
descricao = (CTA_EBOOK + "\n\n" + job["youtube_description"] + "\n\n" + "\n".join(marcas) + "\n\n" + AVISO_DESC
             + ("\n\nSources: Wikipedia (" + fontes + ")" if fontes else "") + "\n\n" + " ".join("#" + x.replace(" ", "") for x in tags[:5]))
res["descricao"] = descricao

# outros idiomas (31/12/2026, pedido do Marcelo): titulo/descricao em PT e ES pela API + faixas de audio para o Studio
trad = {}
if not teste and not previa:
    import traducao
    trad, novas = traducao.tudo(job, "en", ["pt", "es"], PROJ, duracoes, total, marcas)
    for lg in novas:
        res[f"faixa_{lg}"] = True

if teste:
    res["url"] = "(teste: nao subiu no YouTube; mp4 nos artefatos do Actions)"
elif os.environ.get("SEM_UPLOAD"):
    res["url"] = "(local: sem upload)"
else:
    res.update(cm.upload("out/longo.mp4", job["title"], descricao, tags, None if previa else job.get("publicar_em"),
                         "out/thumb.jpg", trad or None, nao_listado=previa))
with open("out/longo.json", "w") as f:
    json.dump(res, f, ensure_ascii=False, indent=1)
print(json.dumps(res, ensure_ascii=False))
