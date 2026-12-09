"""Assets + data.json for the project page, original results (no compression, no simplification, no texture resizing).
results: 12 picks in 6 rows of 2 (RESULT_ROWS): release GLBs of inference.py (<release>/<category>__<name>.glb) and the input images, copied as they are.
vae:     12 reconstructions in 6 rows of 2 (VAE_ROWS): example_recon.py at 1024 (V4n / F16 extraction + cleanup, no remesh, no decimation)
         of test-case image-to-3D GLBs (<vae_recon>, Y-up) or TexVerse GT meshes (<vae_texverse>, Z-up -> Y-up) -> one grey double-sided
         material, then Draco (gltf-transform defaults, POSITION 14 bit, faces unchanged); thumbnail = recon normal render, yaw 0.
usage: python scripts/prepare_assets.py --release R --test_cases T --vae_recon V --vae_renders N --vae_texverse TV --vae_texverse_renders TN
       --gltf_transform <gltf-transform binary>"""
import os, sys, json, glob, shutil, argparse, subprocess, numpy as np, trimesh
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# image-to-3D rows (2 per row, same 6 categories as the VAE rows): (title, [(category folder, name), ...])
RESULT_ROWS = [('Characters', [('01-cg-characters', '1-silver-knight'), ('01-cg-characters', '4-dwarf-artisan')]),
               ('Anime Characters', [('02-anime-characters', '1-green-chibi'), ('02-anime-characters', '3-keqing')]),
               ('Furniture', [('04-furniture', '1-baroque-armchair'), ('04-furniture', '3-watchmaker-desk')]),
               ('Architecture', [('05-miniature-architecture', '1-floating-wizard-island'), ('06-buildings', '2-chinese-temple')]),
               ('Creatures', [('07-creatures', '1-eldritch-deity'), ('07-creatures', '2-obsidian-dragon')]),
               ('Machinery & Vehicles', [('08-machinery-vehicles', '2-exploration-mech'), ('08-machinery-vehicles', '3-retro-robot')])]
GREY = trimesh.visual.material.PBRMaterial(baseColorFactor=[140, 133, 128, 255], metallicFactor=0.0, roughnessFactor=0.7, doubleSided=True)
# VAE rows (2 per row): test cases (<vae_recon>/<cat>__<name>.glb, Y-up) and TexVerse held-out objects (<vae_texverse>/<k>_<id>.glb, Z-up GT frame)
VAE_ROWS = [('Characters', [('tc', '01-cg-characters__4-dwarf-artisan'), ('tv', '175_e636b1fced0d420fb4f010bc7c0b7c40_4096')]),
            ('Anime Characters', [('tc', '02-anime-characters__1-green-chibi'), ('tc', '02-anime-characters__4-catgirl-adventurer')]),
            ('Furniture', [('tc', '04-furniture__1-baroque-armchair'), ('tv', '91_74ed1d5f57794034976066c0a8790ee1_2048')]),
            ('Architecture', [('tc', '05-miniature-architecture__1-floating-wizard-island'), ('tv', '114_974394f649554fc38d82585b22f10a2d_4096')]),
            ('Creatures', [('tc', '07-creatures__1-eldritch-deity'), ('tv', '101_86ad83ef96914cf0bdea7948146aa1ce_1024')]),
            ('Machinery & Vehicles', [('tc', '08-machinery-vehicles__3-retro-robot'), ('tv', '106_8b36ff16d9de44b5b738bf27e0ba4245_4096')])]
ZUP_TO_YUP = np.array([[1, 0, 0, 0], [0, 0, 1, 0], [0, -1, 0, 0], [0, 0, 0, 1]], dtype=np.float64)


def grey_glb(mesh_path, dst, zup=False):
    m = trimesh.load(mesh_path, force='mesh', process=False)
    m = trimesh.Trimesh(m.vertices, m.faces, process=False)
    if zup: m.apply_transform(ZUP_TO_YUP)
    m.visual = trimesh.visual.TextureVisuals(material=GREY); m.export(dst); return m


BASELINE_FOLDERS = {"TRELLIS.2": "trellis2", "Pixal3D": "pixal3d"}
COMPARISON_ASSETS = (
    "01-cg-characters/1-silver-knight.glb",
    "08-machinery-vehicles/3-retro-robot.glb",
    "04-furniture/1-baroque-armchair.glb",
    "05-miniature-architecture/1-floating-wizard-island.glb",
)


def comparison_rows(results):
    by_glb = {item["glb"]: item for category in results for item in category["items"]}
    rows = []
    for asset_name in COMPARISON_ASSETS:
        item = by_glb[f"results/{asset_name}"]
        models = {"Ours": item["glb"]}
        for method, folder in BASELINE_FOLDERS.items():
            path = f"compa/{folder}/{asset_name}"
            models[method] = path if os.path.isfile(os.path.join(ROOT, path)) else None
        rows.append({"img": item["img"], "glb": models})
    return rows


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--release', required=True); p.add_argument('--test_cases', required=True); p.add_argument('--vae_recon', required=True); p.add_argument('--vae_renders', required=True)
    p.add_argument('--vae_texverse', required=True); p.add_argument('--vae_texverse_renders', required=True)
    p.add_argument('--gltf_transform', required=True)
    args = p.parse_args()
    available = {f"{category}/{name}.glb" for _, picks in RESULT_ROWS for category, name in picks}
    missing = set(COMPARISON_ASSETS) - available
    if missing:
        p.error("comparison assets missing from RESULT_ROWS: " + ", ".join(sorted(missing)))

    data = {'name': 'SDForcer', 'vae_desc': 'Shape VAE at resolution 1024: reconstructions of our image-to-3D meshes and of held-out TexVerse objects.',
            'vae': [], 'results': [], 'comparison_methods': ['Ours', *BASELINE_FOLDERS], 'comparisons': []}
    for d in ('results', 'vae'):
        shutil.rmtree(f'{ROOT}/{d}', ignore_errors=True)
    for title, picks in RESULT_ROWS:
        items = []
        for cat, name in picks:
            os.makedirs(f'{ROOT}/results/{cat}', exist_ok=True)
            img, out = f'results/{cat}/{name}.png', f'results/{cat}/{name}.glb'
            shutil.copyfile(f'{args.test_cases}/{cat}/{name}.png', f'{ROOT}/{img}'); shutil.copyfile(f'{args.release}/{cat}__{name}.glb', f'{ROOT}/{out}')
            items.append({'name': name, 'img': img, 'glb': out}); print(out, os.path.getsize(f'{ROOT}/{out}') >> 20, 'MB', flush=True)
        data['results'].append({'title': title, 'items': items})
    data['comparisons'] = comparison_rows(data['results'])
    os.makedirs(f'{ROOT}/vae', exist_ok=True)
    for title, picks in VAE_ROWS:
        row = []
        for src, n in picks:
            rc, sheet, label = ((f'{args.vae_recon}/{n}.glb', f'{args.vae_renders}/{n}.jpg', n.split('__', 1)[1]) if src == 'tc' else
                                (f'{args.vae_texverse}/{n}.glb', f'{args.vae_texverse_renders}/{n}.jpg', 'TexVerse ' + n.split('_')[1][:8]))
            out_rc, thumb = f'vae/{n}.glb', f'vae/{n}.jpg'
            m = grey_glb(rc, f'{ROOT}/{out_rc}', zup=(src == 'tv')); assert len(m.faces) < 16_000_000, n     # Draco WASM limit
            subprocess.run([args.gltf_transform, 'draco', f'{ROOT}/{out_rc}', f'{ROOT}/{out_rc}'], check=True, stdout=subprocess.DEVNULL)
            im = Image.open(sheet); r = im.height // 2
            tile = im.crop((0, r, r, 2 * r)); tile.paste((255, 255, 255), (0, 0, r // 2, r // 16))   # recon row, yaw 0; cover the sheet label
            tile.resize((512, 512), Image.LANCZOS).save(f'{ROOT}/{thumb}', quality=90)
            row.append({'name': label, 'recon': out_rc, 'thumb': thumb}); print(out_rc, len(m.faces), os.path.getsize(f'{ROOT}/{out_rc}') >> 20, 'MB', flush=True)
        data['vae'].append({'title': title, 'items': row})
    json.dump(data, open(f'{ROOT}/data.json', 'w'), indent=1)


if __name__ == '__main__':
    main()
