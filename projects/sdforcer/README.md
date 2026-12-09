# SDForcer project page

Template borrowed from [Pixal3D](https://ldyang694.github.io/projects/pixal3d/) and [TopoMesh](https://logan0601.github.io/projects/topomesh/index.html).

- `index.html`: generated, do not edit by hand. Edit `scripts/build_page.py`, `scripts/theme.css`, `scripts/viewers.js`, or `data.json`, then run `python3 scripts/build_page.py`.
- `data.json`: lists the VAE, Image-to-3D Results, and Comparisons items. A comparison GLB set to `null` shows a "Coming soon" placeholder.
- `results/<category>/<name>.{png,glb}`: the 12 image-to-3D results on the page (6 rows of 2, `RESULT_ROWS` in `scripts/prepare_assets.py`): input image and the `inference.py` GLB (original release model, seed 666666), copied unchanged.
- `vae/<name>.glb`, `vae/<name>.jpg`: the 12 VAE reconstructions on the page (6 rows of 2, `VAE_ROWS` in `scripts/prepare_assets.py`; 7 test cases + 5 held-out TexVerse objects). `example_recon.py` at 1024, V4n / F16 extraction + cleanup, no remesh, no decimation; grey material; Draco (POSITION 14 bit, faces unchanged). Card thumbnail = normal render. Use **Load 3D** on a card to open the reconstruction.
- `compa/trellis2/` and `compa/pixal3d/` store the baseline GLBs for the four comparison rows.
- `scripts/prepare_assets.py`: copies the assets and writes `data.json`, linking any baseline GLBs already present in `compa/`.

Placeholders are marked `[TODO]`: authors, links, and BibTeX.

For a local 3D preview, run `python -m http.server 8000 --bind 127.0.0.1` in this folder and open http://127.0.0.1:8000. The viewer fetches GLBs over HTTP. The 3D controls display this preview command when the page is opened directly from disk.

The 3D engine loads on demand from a pinned CDN release. The control shows engine setup, download progress, and decoding separately. Use **Cancel** during loading or **Close** when done to release the page's model references.

