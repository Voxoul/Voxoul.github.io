"""Build index.html from the Pixal3D project page (scripts/template_pixal3d.html: layout, styles, viewer scripts) and data.json.
Sections: hero metadata / method / citation are placeholders; VAE (click-to-load cards, one row of 2 per category), Results (input + textured <->
geometry slider, grouped by category) and Comparisons (ours + baseline placeholders) are generated from data.json.
usage: python scripts/build_page.py   (run from anywhere; writes <project>/index.html)"""
import os, re, json, html

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
T = open(os.path.join(ROOT, 'scripts', 'template_pixal3d.html'), encoding='utf-8').read()
D = json.load(open(os.path.join(ROOT, 'data.json'), encoding='utf-8'))
NAME = html.escape(D.get('name', 'SDForcer'))
PAPER_SUBTITLE = 'Cell-Local Surface-Distance Forcing for O-Voxel Shape Autoencoding'
PAPER_TITLE = f'{NAME}: {PAPER_SUBTITLE}'
ABSTRACT = (
    'The reconstruction fidelity of a shape variational autoencoder bounds the geometry available to a downstream '
    '3D generator. Mesh decoders are either field-based, extracting the surface from a scalar field, or '
    "field-free, like O-Voxel in TRELLIS.2, which predicts each active cell's mesh attributes directly as a "
    "strong practical baseline. Yet nothing in a field-free decoder locates the surface relative to the cell's "
    'corners, edges, and dual vertex. Without this local geometric context, direct attribute and rendering losses '
    'leave sub-voxel vertex placement under-constrained, especially on occluded interior surfaces, and lack local '
    'cues to reject false-positive borderline voxels. We present SDForcer, which introduces corner query features '
    'into the O-Voxel decoder via a shared coordinate-conditioned operator on each active cell feature to predict '
    'the dual vertex and quad-splitting weight. During training, a linear readout on this operator forms an '
    'auxiliary cell-local distance field constrained at the eight corners by unsigned distance magnitudes, which '
    'also enter the encoder. Edge-zero and dual-point objectives add targeted supervision at surface crossings '
    'and dual vertices. Because these query features remain on the inference path without contouring the field, '
    'SDForcer improves geometric reconstruction while keeping mesh extraction field-free for open, non-manifold, '
    'and thin shapes. On Toys4k-PBR at resolution 512, under the same training budget and 32-channel latent width '
    'as fine-tuned TRELLIS.2, SDForcer lowers all-surface mesh distance by 4.4% (lower on 96% of shapes) and '
    'matches or exceeds it on all six metrics with a calibrated decoding threshold. Gains hold on a harder '
    'Sketchfab test set and transfer without retraining from resolution 512 to 1024, lowering mesh distance on '
    'both sets by 4.9% and 2.1% over the fine-tuned baseline (8.4% and 14.4% over official TRELLIS.2). Expanding '
    'the latent from 32 to 64 channels widens the margin to 6.4% and makes SDForcer best on every metric, showing '
    'that the added distance information benefits from higher latent capacity. We find that, without sign '
    'supervision, the field learns to change sign across most edges the surface crosses, reflecting an intrinsic '
    'link between the learned field and the surface. Image-to-3D experiments confirm that these gains carry over '
    'to generation, and we will release all code and trained weights.'
)
IMAGE_EXTENSIONS = ('.png', '.jpg', '.jpeg', '.webp', '.avif')
TODO = '<span class="todo">[TODO]</span>'


def sub(pattern, repl, s, count=1):
    out, n = re.subn(pattern, lambda m: repl, s, count=count, flags=re.S)
    assert n == count, f'template changed: {pattern[:60]} matched {n}x'
    return out


def asset_path(value, suffixes):
    if (not re.fullmatch(r'(?:results|vae|compa)/(?:[A-Za-z0-9_.-]+/)*[A-Za-z0-9_.-]+', value)
            or any(part in ('.', '..') for part in value.split('/'))
            or not value.lower().endswith(suffixes)):
        raise ValueError(f'Invalid asset path: {value!r}')
    return value


def viewer(cls, src, extra=''):
    """one split viewer: right half = 'sv-textured' layer (as is), left half = 'sv-wireframe' layer (grey material)."""
    if src is None:
        return f'<div class="{cls} placeholder-viewer"><div class="placeholder-text">Coming soon</div></div>'
    left, right = (src, src) if isinstance(src, str) else src
    left = asset_path(left, ('.glb',))
    right = asset_path(right, ('.glb',))
    sh, ex = ('0', '0.8') if 'data-dual' in extra else ('1', '1.0')     # VAE: both layers grey, lit alike
    return (f'<div class="{cls} split-viewer"{extra}>\n'
            f'  <model-viewer class="sv-textured" camera-orbit="180deg 90deg auto" data-src="{right}" shadow-intensity="{sh}" '
            f'environment-image="neutral" exposure="{ex}" interaction-prompt="none" style="clip-path:inset(0 0 0 50%);"></model-viewer>\n'
            f'  <model-viewer class="sv-wireframe" camera-orbit="180deg 90deg auto" data-src="{left}" shadow-intensity="0" '
            f'environment-image="neutral" exposure="0.8" interaction-prompt="none" style="clip-path:inset(0 50% 0 0);"></model-viewer>\n'
            f'  <div class="sv-slider"><div class="sv-line"></div><div class="sv-handle">⇔</div></div>\n</div>')


# ---- head, nav, hero ----
s = sub(r'<title>.*?</title>', f'<title>{PAPER_TITLE}</title>', T)
s = sub(r'<meta name="description" content="[^"]*">', f'<meta name="description" content="{NAME} project page">', s)
s = sub(r'<div class="logo">Pixal3D</div>', f'<a class="logo" href="#top">{NAME}</a>', s)
s = sub(r'<div class="hero">', '<div class="hero" id="top">', s)
s = sub(r'https://fonts.googleapis.com/css2[^"]+',
        'https://fonts.googleapis.com/css2?family=Archivo+Black&amp;family=DM+Sans:wght@400;500;600;700;800&amp;display=swap', s)
s = sub(r'                <li><a href="#video">Video</a></li>\n', '', s)
s = sub(r'                <li><a href="#method">Method</a></li>\n', '', s)
s = sub(r'        \.hero::before \{.*?\n        \}\n\n', '', s)
s = sub(r'        /\* Video \*/.*?(?=        \.hero-buttons \{)', '', s)
s = sub(r'<li><a href="#abstract">Abstract</a></li>',
        '<li><a href="#abstract">Abstract</a></li>\n'
        '                <li><a href="#method">Method</a></li>\n'
        '                <li><a href="#video">Video</a></li>\n'
        '                <li><a href="#vae">VAE</a></li>', s)
hero = f'''<div class="hero-content">
            <div class="hero-copy">
                <p class="hero-topic">Shape VAE &amp; Image-to-3D</p>
                <h1 aria-label="{PAPER_TITLE}">{NAME} <span class="hero-paper-title">{PAPER_SUBTITLE}</span></h1>
                <p class="hero-authors">Shengming Cao, Jiaming Zhang, Zhenkai Wang, Yuchi Ma, Xinglin Hou</p>
                <div class="hero-buttons">
                    <a href="#video" class="btn btn-amber">Demo Video <span aria-hidden="true">↘</span></a>
                    <a href="#vae" class="btn btn-primary">VAE Reconstruction <span aria-hidden="true">↘</span></a>
                    <a href="#results" class="btn btn-mint">Image-to-3D Results <span aria-hidden="true">↘</span></a>
                    <a href="#comparisons" class="btn btn-lilac">Comparisons to others <span aria-hidden="true">↘</span></a>
                </div>
                <ul class="hero-resources">
                    <li><a href="https://arxiv.org/abs/2612.12775">arXiv</a></li>
                    <li><a href="https://github.com/Voxoul/SDForcer">Code</a></li>
                    <li><a href="https://huggingface.co/Voxoul/SDForcer">Model</a></li>
                </ul>
            </div>
            <figure class="hero-art">
                <div class="hero-panels">
                    <img src="assets/sdforcer_2x2_front.png" width="2048" height="2048" decoding="async"
                         alt="Front views of four SDForcer image-to-3D textured meshes: anime character, floating wizard island, obsidian dragon, and exploration mech.">
                </div>
                <figcaption>Image-to-3D results · Anime, Architecture, Creatures &amp; Machinery</figcaption>
            </figure>
        </div>
    </div>

    <!-- Abstract -->'''
s = sub(r'<div class="hero-content fade-in">.*?</div>\s*</div>\s*<!-- Video -->\s*<section id="video">.*?</section>\s*<!-- Abstract -->', hero, s)
s = sub(r'<p class="abstract-text">.*?</p>', f'<p class="abstract-text">{html.escape(ABSTRACT)}</p>', s)

# ---- Results: one gallery per category ----
s = sub(r'<div class="section-label">Results</div>',
        '<div class="section-label">Image-to-3D Results</div>'
        '\n'
        '            <p class="section-desc">\n'
        '                Our image-to-3D results are strong across a wide range of object categories.\n'
        '                Fine details in character models remain challenging.\n'
        '                The image-to-3D model received limited training on a small collection of open-source data,\n'
        '                leaving room for improvement with more data and further training.\n'
        '            </p>', s)
s = sub(r'                Click "Load 3D" to load the model\.',
        '                Each example pairs an input image with its generated 3D model.\n'
        '                Click "Load 3D" to inspect it.', s)
reminder = """
        <aside class="viewer-reminder fade-in" aria-label="3D viewer reminder">
            <img src="assets/viewer-helper.webp" alt="" width="64" height="64" loading="lazy" decoding="async">
            <p>Close the 3D viewer when you&rsquo;re done to free up memory.</p>
        </aside>
"""
blocks = []
for cat in D['results']:
    items = [f'''<div class="results-gallery-item">
    <div class="rg-input"><img src="{asset_path(it['img'], IMAGE_EXTENSIONS)}" alt="Input" loading="lazy" /></div>
    {viewer('rg-output', it['glb'])}
</div>''' for it in cat['items']]
    blocks.append(f'<div class="category-title fade-in">{html.escape(cat["title"])}</div>\n'
                  f'<div class="results-gallery fade-in">\n' + '\n'.join(items) + '\n</div>')
s = sub(r'<div class="results-gallery fade-in">.*?</div>\s*</section>\s*<!-- Comparisons -->',
        reminder + '\n'.join(blocks) + '\n    </section>\n\n    <!-- Comparisons -->', s)

# ---- VAE reconstruction gallery ----
def card(it):
    label = re.sub(r'^\d+-', '', it['name'])
    if label.startswith('TexVerse '):
        label = 'TexVerse'
    name = html.escape(label)
    recon = asset_path(it['recon'], ('.glb',))
    thumb = asset_path(it['thumb'], IMAGE_EXTENSIONS)
    return (f'<button type="button" class="vae-card" data-recon="{recon}" data-name="{name}" '
            f'aria-label="Load 3D for {name}" '
            f"""style="--bg-image: url('{thumb}');">"""
            f'<span class="vae-load viewer-action" aria-hidden="true">Load 3D</span>'
            f'<span class="vae-name">{name}</span></button>')


rows = [f"""<div class="vae-row"><div class="vae-row-title">{html.escape(r['title'])}</div>{''.join(card(it) for it in r['items'])}</div>"""
        for r in D['vae']]
vae = f"""<!-- VAE -->
    <section id="vae">
        <div class="fade-in">
            <div class="section-label">VAE Reconstruction</div>
            <p class="section-desc vae-desc">{html.escape(D.get('vae_desc', ''))}</p>
            <p class="vae-storage-note">VAE reconstructions are compressed with Draco to reduce file size.</p>
        </div>
        <div class="vae-grid fade-in">
            {(chr(10) + '            ').join(rows)}
        </div>
    </section>
    <div id="vaeModal" class="vae-modal" role="dialog" aria-modal="true" aria-labelledby="vaeTitle">
        <button type="button" class="vae-close" aria-label="Close 3D viewer">&times;</button>
        <div class="vae-modal-title" id="vaeTitle"></div>
        <div class="vae-modal-body" id="vaeBody"></div>
    </div>

    <!-- Results -->"""
s = sub(r'<!-- Results -->', vae, s)

# ---- Comparisons: ours + baselines (None = placeholder) ----
methods = D['comparison_methods']
s = sub(r'            <p class="section-desc" style="margin-bottom: 0.5rem;">\s*'
        r'Click "Load 3D" to load models\..*?\*\s*Meshes of TRELLIS 2.*?</p>',
        """
            <p class="section-desc">
                Click "Load 3D" to compare models generated from the same input image.
                Drag to rotate, right-drag to pan, and scroll to zoom. Camera movements
                are synchronized within each row.
            </p>""".lstrip("\n"), s)
rows = []
for k, row in enumerate(D['comparisons']):
    cells = [f'<div class="result-item"><div class="result-label">Input</div>'
             f'<div class="result-input-img"><img src="{asset_path(row["img"], IMAGE_EXTENSIONS)}" alt="Input" loading="lazy" /></div></div>']
    for j, m in enumerate(methods):
        lab = 'result-label result-label-ours' if j == 0 else 'result-label'
        cells.append(f'<div class="result-item"><div class="{lab}">{html.escape(m)}</div>{viewer("", row["glb"].get(m))}</div>')
    rows.append(f'<div class="results-row fade-in" data-row="{k}">\n' + '\n'.join(cells) + '\n</div>')
s = sub(r'(<span class="toggle-text">Sync sliders within row</span>\s*</label>\s*</div>\s*</div>).*?</section>\s*<!-- Method -->',
        '<span class="toggle-text">Sync sliders within row</span>\n                </label>\n            </div>\n        </div>\n'
        + '\n'.join(rows) + '\n    </section>\n\n    <!-- Method -->', s)
s = s.replace('grid-template-columns: repeat(4, 1fr);', f'grid-template-columns: repeat({len(methods) + 1}, 1fr);', 1)

# ---- Method, citation, footer ----
method_section = """    <!-- Method -->
    <section id="method">
        <div class="fade-in">
            <div class="section-label">Method</div>
            <h2 class="section-title">Framework Overview</h2>
            <p class="section-desc method-overview">
                The first image shows how SDForcer adds a local distance field to each active cell.
                The corner query features predict the dual vertex and split weight.
                The field value itself never enters the mesh, leaving O-Voxel extraction unchanged.
            </p>
            <p class="section-desc method-overview">
                The second image shows four local losses. Three train the field to match unsigned
                distances at the eight corners, reach zero at known edge crossings, and stay near zero
                at the ground-truth dual vertex. The fourth updates the predicted dual vertex so its
                interpolated field value matches that of the ground-truth vertex, with the field held fixed.
            </p>
        </div>
        <div class="method-figures fade-in">
            <figure class="method-figure">
                <a href="assets/framework-figure-2.png" target="_blank" rel="noopener" aria-label="Open the first image at full size">
                    <img src="assets/framework-figure-2.png" width="1012" height="571" loading="lazy" decoding="async"
                         alt="Corner query features predict O-Voxel attributes and feed a training-only local distance field.">
                </a>
            </figure>
            <figure class="method-figure">
                <a href="assets/framework-figure-3.png" target="_blank" rel="noopener" aria-label="Open the second image at full size">
                    <img src="assets/framework-figure-3.png" width="1001" height="707" loading="lazy" decoding="async"
                         alt="Four local supervision terms act on corner magnitudes, edge crossings, ground-truth and predicted dual vertices.">
                </a>
            </figure>
        </div>
    </section>

"""
video_section = """    <!-- Video -->
    <section id="video">
        <div class="fade-in">
            <div class="section-label">Video</div>
            <p class="section-desc">
                An animated intuition for cell-local anchor distance constraints in O-Voxel, followed by an
                end-to-end showcase taking two single input images (Mecha Girl and Eldritch Deity) through
                SDForcer image-to-3D generation, mesh rigging, and an animated 3D duel scene.
            </p>
        </div>
        <div class="video-frame fade-in">
            <video controls playsinline preload="metadata" width="1280" height="720">
                <source src="assets/c547a0b17f2fbfeefe9e1ecc2dcb63b2.mp4" type="video/mp4">
                Your browser does not support the video tag.
            </video>
        </div>
    </section>

"""
s = sub(r'    <!-- Method -->\s*<section id="method">.*?</section>\s*(?=<!-- Citation -->)',
        '    ', s)
s = sub(r'<!-- VAE -->', method_section.lstrip() + video_section + '    <!-- VAE -->', s)
s = sub(r'If you find Pixal3D useful', f'If you find {NAME} useful', s)
bibtex = """<pre>@article{cao2026sdforcer,
  title   = {SDForcer: Cell-Local Surface-Distance Forcing for O-Voxel Shape Autoencoding},
  author  = {Cao, Shengming and Zhang, Jiaming and Wang, Zhenkai and Ma, Yuchi and Hou, Xinglin},
  journal = {arXiv preprint arXiv:2612.12775},
  year    = {2026}
}</pre>"""
s = sub(r'<pre>@article\{li2026pixal3d,.*?</pre>', bibtex, s)
s = sub(r'<p>&copy; 2026 Pixal3D.</p>',
        f'<p>&copy; 2026 {NAME}.</p>\n'
        '        <p class="template-credit">Template borrowed from '
        '<a href="https://ldyang694.github.io/projects/pixal3d/">Pixal3D</a> and '
        '<a href="https://logan0601.github.io/projects/topomesh/index.html">TopoMesh</a>.</p>', s)

# Load only the import map at startup. The 3D code imports dependencies on demand.
s = sub(r'    <script type="module" src="https://ajax.googleapis.com/[^"]+"></script>\n', '', s)
s = sub(r'    <link rel="modulepreload" href="[^"]+">\n', '', s, count=2)

# ---- styles of the new elements ----
CSS = '''
        .todo { color: #f59e0b; font-weight: 600; }
        .placeholder-block { aspect-ratio: 16 / 9; display: flex; align-items: center; justify-content: center; border: 1px dashed var(--border);
            border-radius: 14px; color: var(--text-muted); background: var(--bg-card); }
        .placeholder-viewer { width: 100%; aspect-ratio: 1 / 1; display: flex; align-items: center; justify-content: center; background: #0d0d14; }
        .placeholder-text { color: var(--text-muted); font-size: 0.85rem; }
        .category-title { margin: 36px 0 14px; font-size: 1.05rem; font-weight: 600; color: var(--text); }
        #results .results-gallery { grid-template-columns: repeat(2, 1fr); }
        .vae-grid { display: flex; flex-direction: column; gap: 18px; }
        .vae-row { display: grid; grid-template-columns: 160px 1fr 1fr; gap: 18px; align-items: center; }
        .vae-row-title { font-weight: 600; color: var(--text); }
        .vae-card { aspect-ratio: 1 / 1; border-radius: 14px; border: 1px solid var(--border); background: #fff var(--bg-image) center / cover;
            position: relative; cursor: pointer; overflow: hidden; transition: transform 0.2s, border-color 0.2s; }
        .vae-card:hover { transform: translateY(-3px); border-color: var(--primary); }
        .vae-name { position: absolute; left: 10px; bottom: 8px; font-size: 0.75rem; padding: 2px 8px; border-radius: 6px; background: rgba(0, 0, 0, 0.6); color: #e4e4e7; }
        @media (max-width: 700px) { .vae-row { grid-template-columns: 1fr 1fr; } .vae-row-title { grid-column: 1 / -1; } }
        .vae-modal { display: none; position: fixed; inset: 0; z-index: 9999; background: rgba(0, 0, 0, 0.88); flex-direction: column;
            align-items: center; justify-content: center; backdrop-filter: blur(4px); }
        .vae-close { position: absolute; top: 14px; right: 30px; font-size: 46px; color: #f1f1f1; cursor: pointer; line-height: 1; }
        .vae-close:hover { color: var(--primary-light); }
        .vae-modal-title { color: var(--text); font-weight: 600; margin-bottom: 10px; }
        .vae-modal-body { width: 85vw; height: 82vh; display: grid; grid-template-columns: 1fr; }
        .vae-pane { position: relative; background: #1a1a22; border-radius: 10px; overflow: hidden; }
        .vae-pane model-viewer { width: 100%; height: 100%; }
        .vae-pane-label { position: absolute; top: 10px; left: 12px; z-index: 2; font-size: 0.8rem; padding: 3px 8px; border-radius: 6px;
            background: rgba(0, 0, 0, 0.6); color: #e4e4e7; }
'''
with open(os.path.join(ROOT, 'scripts', 'theme.css'), encoding='utf-8') as theme:
    s = sub(r'\n    </style>', CSS + theme.read() + '    </style>', s)

with open(os.path.join(ROOT, 'scripts', 'viewers.js'), encoding='utf-8') as script:
    runtime = script.read()

viewer_modal = """
    <div class="viewer-modal-overlay" id="viewerModal" role="dialog" aria-modal="true" aria-label="Expanded result">
        <div class="viewer-modal">
            <button type="button" class="viewer-modal-close" id="modalClose" aria-label="Close 3D viewer">✕</button>
            <div class="viewer-modal-content" id="modalContent"></div>
        </div>
    </div>
"""
s = sub(r'</footer>.*?</body>',
        '</footer>\n' + viewer_modal + '    <script>\n' + runtime + '    </script>\n</body>', s)
open(os.path.join(ROOT, 'index.html'), 'w', encoding='utf-8').write(s)
print('index.html:', sum(len(r['items']) for r in D['vae']), 'VAE in', len(D['vae']), 'rows,', sum(len(c['items']) for c in D['results']), 'results,', len(D['comparisons']), 'comparison rows')
