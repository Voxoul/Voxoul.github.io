(() => {
    "use strict";

    const viewerSources = [
        "https://ajax.googleapis.com/ajax/libs/model-viewer/3.5.0/model-viewer.min.js",
        "https://cdn.jsdelivr.net/npm/@google/model-viewer@3.5.0/dist/model-viewer.min.js",
    ];
    const decoderBase = "https://cdn.jsdelivr.net/npm/three@0.160.0/examples/jsm/libs/draco/gltf/";
    const fileMessage = "3D requires HTTP. Run python -m http.server 8000 --bind 127.0.0.1 in the project folder and open http://127.0.0.1:8000.";
    let viewerLibrary;
    let libraryAttempt = 0;
    let closeExpanded = null;

    function loadScript(src) {
        return new Promise((resolve, reject) => {
            const script = document.createElement("script");
            function complete(error) {
                clearTimeout(timeout);
                script.remove();
                if (error) reject(error);
                else resolve();
            }
            const timeout = setTimeout(() => complete(new Error("Viewer download timed out.")), 12000);
            script.type = "module";
            script.crossOrigin = "anonymous";
            script.src = src;
            script.onload = () => complete(customElements.get("model-viewer") ? null : new Error("Viewer did not initialize."));
            script.onerror = () => complete(new Error("Viewer script could not load."));
            document.head.append(script);
        });
    }

    function ensureViewer() {
        if (!viewerLibrary) {
            viewerLibrary = (async () => {
                const attempt = ++libraryAttempt;
                for (const source of viewerSources) {
                    if (customElements.get("model-viewer")) break;
                    try {
                        await loadScript(attempt === 1 ? source : source + "?retry=" + attempt);
                    } catch {
                        // Try the same pinned release from the other CDN.
                    }
                }
                const Viewer = customElements.get("model-viewer");
                if (!Viewer) throw new Error("3D viewer unavailable. Check your connection, then retry.");
                Viewer.modelCacheSize = 0;
                Viewer.dracoDecoderLocation = decoderBase;
                Viewer.meshoptDecoderLocation = "https://cdn.jsdelivr.net/npm/meshoptimizer@0.21.0/meshopt_decoder.js";
            })().catch(error => {
                viewerLibrary = null;
                throw error;
            });
        }
        return viewerLibrary;
    }

    async function downloadModel(path, signal, report) {
        const url = new URL(path, location.href);
        if (url.origin !== location.origin || !/^(?:results|vae|compa)\/(?:[a-z0-9_.-]+\/)*[a-z0-9_.-]+\.glb$/i.test(path) ||
            path.split("/").some(part => part === "." || part === "..")) {
            throw new Error("Invalid local model path.");
        }
        const response = await fetch(url, {signal, mode: "same-origin", redirect: "error"});
        if (!response.ok) throw new Error("Model download failed (HTTP " + response.status + ").");
        if (!response.body) return response.blob();
        const total = Number(response.headers.get("Content-Length"));
        const reader = response.body.getReader();
        const chunks = [];
        let bytes = 0;
        try {
            while (true) {
                const {done, value} = await reader.read();
                if (done) break;
                chunks.push(value);
                bytes += value.byteLength;
                report(bytes, total);
            }
            return new Blob(chunks, {type: "model/gltf-binary"});
        } finally {
            reader.releaseLock();
        }
    }

    function waitForModel(viewer, src, signal) {
        return new Promise((resolve, reject) => {
            const listeners = new AbortController();
            const timeout = setTimeout(() => finish(new Error("Model decoding timed out. Try again.")), 90000);
            function finish(error) {
                clearTimeout(timeout);
                listeners.abort();
                signal.removeEventListener("abort", abort);
                if (error) reject(error);
                else resolve();
            }
            function abort() { finish(signal.reason); }
            if (signal.aborted) { abort(); return; }
            signal.addEventListener("abort", abort, {once: true});
            viewer.addEventListener("load", () => finish(), {signal: listeners.signal});
            viewer.addEventListener("error", () => finish(new Error("Could not render this model. Check WebGL and try again.")),
                {signal: listeners.signal});
            viewer.setAttribute("src", src);
        });
    }

    function button(label, run) {
        const item = document.createElement("button");
        item.type = "button";
        item.className = "viewer-action";
        item.textContent = label;
        item.addEventListener("click", run);
        return item;
    }

    function statusElement() {
        const status = document.createElement("p");
        status.className = "viewer-status";
        status.setAttribute("role", "status");
        return status;
    }

    function createSession() {
        return {controller: new AbortController(), urls: new Set(), viewers: new Set()};
    }

    function endSession(session) {
        session.controller.abort();
        for (const viewer of session.viewers) viewer.removeAttribute("src");
        for (const url of session.urls) URL.revokeObjectURL(url);
    }

    async function loadModels(session, viewers, report) {
        if (location.protocol === "file:") throw new Error(fileMessage);
        const signal = session.controller.signal;
        report("Starting 3D viewer…");
        await ensureViewer();
        signal.throwIfAborted();
        const progress = new Map();
        const downloads = new Map();
        let lastUpdate = 0;
        for (const viewer of viewers) {
            const path = viewer.dataset.src;
            if (!downloads.has(path)) {
                progress.set(path, [0, 0]);
                downloads.set(path, downloadModel(path, signal, (bytes, total) => {
                    progress.set(path, [bytes, total]);
                    const now = performance.now();
                    if (now - lastUpdate < 125) return;
                    lastUpdate = now;
                    const counters = [...progress.values()];
                    const downloaded = counters.reduce((sum, [n]) => sum + n, 0);
                    const known = counters.every(([, size]) => size > 0);
                    const totalBytes = counters.reduce((sum, [, size]) => sum + size, 0);
                    const label = downloads.size === 1 ? "Downloading model… " : "Downloading models… ";
                    report(label + (known ? Math.min(100, Math.floor(100 * downloaded / totalBytes)) + "%"
                        : (downloaded / 1048576).toFixed(1) + " MiB"));
                }).then(async blob => {
                    const header = new DataView(await blob.slice(0, 12).arrayBuffer());
                    signal.throwIfAborted();
                    if (header.byteLength !== 12 || header.getUint32(0, true) !== 0x46546c67 || header.getUint32(4, true) !== 2 || header.getUint32(8, true) !== blob.size) {
                        throw new Error("The server did not return a complete GLB file.");
                    }
                    const objectURL = URL.createObjectURL(blob);
                    session.urls.add(objectURL);
                    return objectURL;
                }));
            }
        }
        report(downloads.size === 1 ? "Downloading model…" : "Downloading models…");
        const downloaded = Promise.all(downloads.values()).then(() => {
            signal.throwIfAborted();
            report(downloads.size === 1 ? "Decoding model…" : "Decoding models…");
        });
        // Start rendering each model as soon as its file is available.
        const rendered = Promise.all(viewers.map(async viewer => {
            const src = await downloads.get(viewer.dataset.src);
            signal.throwIfAborted();
            session.viewers.add(viewer);
            await waitForModel(viewer, src, signal);
        }));
        await Promise.all([downloaded, rendered]);
    }

    function disposeModel(model) {
        const geometry = new Set();
        const materials = new Set();
        const textures = new Set();
        model.traverse(node => {
            if (node.geometry) geometry.add(node.geometry);
            for (const material of [].concat(node.material || [])) {
                materials.add(material);
                for (const value of Object.values(material)) if (value?.isTexture) textures.add(value);
            }
        });
        const images = new Set([...textures].map(texture => texture.source.data));
        for (const item of [...geometry, ...materials, ...textures]) item.dispose();
        for (const image of images) image?.close?.();
    }

    async function normalLayer(pair, signal) {
        const {gray, surface} = pair;
        const [three, {GLTFLoader}, {DRACOLoader}, {MeshoptDecoder}] = await Promise.all([
            import("three"),
            import("three/addons/loaders/GLTFLoader.js"),
            import("three/addons/loaders/DRACOLoader.js"),
            import("three/addons/libs/meshopt_decoder.module.js"),
        ]);
        signal.throwIfAborted();
        const decoder = new DRACOLoader().setDecoderPath(decoderBase);
        const loader = new GLTFLoader().setDRACOLoader(decoder).setMeshoptDecoder(MeshoptDecoder);
        let model;
        try {
            ({scene: model} = await loader.loadAsync(gray.getAttribute("src")));
        } finally {
            decoder.dispose();
        }
        if (signal.aborted) {
            disposeModel(model);
            signal.throwIfAborted();
        }
        const scene = new three.Scene();
        const camera = new three.PerspectiveCamera(30, 1, .01, 1000);
        const target = new three.Vector3();
        const renderer = new three.WebGLRenderer({antialias: true});
        renderer.setPixelRatio(Math.min(2, devicePixelRatio));
        renderer.setClearColor(0x0d0d14);
        const canvas = renderer.domElement;
        canvas.className = "viewer-normal-layer";
        let lastWidth = 0;
        let lastHeight = 0;
        const material = new three.MeshNormalMaterial({side: three.DoubleSide});
        scene.overrideMaterial = material;
        scene.add(model);
        surface.append(canvas);
        const layer = {
            render() {
                const {clientWidth: width, clientHeight: height} = surface;
                if (!width || !height) return;
                const {x, y, z} = gray.getCameraTarget();
                target.set(x, y, z);
                camera.position.setFromSpherical(gray.getCameraOrbit()).add(target);
                camera.fov = gray.getFieldOfView();
                camera.aspect = width / height;
                camera.lookAt(target);
                camera.updateProjectionMatrix();
                if (width !== lastWidth || height !== lastHeight) {
                    renderer.setSize(width, height, false);
                    lastWidth = width;
                    lastHeight = height;
                }
                canvas.style.clipPath = gray.style.clipPath;
                renderer.render(scene, camera);
            },
            dispose() {
                canvas.remove();
                material.dispose();
                disposeModel(model);
                renderer.dispose();
                renderer.forceContextLoss();
            },
        };
        // Register cleanup before returning, so closing during initialization
        // also disposes a layer that finishes between promise callbacks.
        signal.addEventListener("abort", layer.dispose, {once: true});
        return layer;
    }

    function setupGroup(container, surfaces, item) {
        const toolbar = document.createElement("div");
        toolbar.className = "viewer-toolbar";
        const status = statusElement();
        const start = button("Load 3D", startLoading);
        const close = button("× Close", () => reset());
        const normal = button("Normal", toggleNormal);
        const resetView = button("Reset", resetCamera);
        const expand = item ? button("Expand", () => openExpanded(item, reset)) : null;
        normal.setAttribute("aria-pressed", "false");
        toolbar.append(start, close, normal, resetView);
        if (expand) toolbar.append(expand);
        toolbar.append(status);
        container.prepend(toolbar);

        let session = null;
        let normalController = null;
        let ready = false;
        let leader = null;
        let frame = 0;
        let visible = false;
        let lastMove = 0;
        let lastFrame = 0;
        const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
        const visibility = new IntersectionObserver(([entry]) => {
            visible = entry.isIntersecting;
            scheduleRotation();
        });
        visibility.observe(container);
        const pairs = Array.from(surfaces, surface => ({
            surface,
            textured: surface.querySelector(".sv-textured"),
            gray: surface.querySelector(".sv-wireframe"),
            slider: surface.querySelector(".sv-slider"),
            layer: null,
        }));
        const views = pairs.flatMap(pair => [pair.textured, pair.gray]);
        const initialCameras = new Map();

        function controls() {
            start.hidden = Boolean(session);
            close.hidden = !session;
            close.textContent = ready ? "× Close" : "Cancel";
            normal.hidden = !ready;
            resetView.hidden = !ready;
            if (expand) expand.hidden = !ready;
            for (const {slider} of pairs) slider.hidden = !ready;
        }
        function clearNormal() {
            normalController?.abort();
            normalController = null;
            for (const pair of pairs) {
                pair.layer = null;
                pair.gray.style.visibility = "";
            }
            normal.setAttribute("aria-pressed", "false");
        }
        function reset(message = "") {
            clearNormal();
            if (frame) cancelAnimationFrame(frame);
            frame = 0;
            if (session) endSession(session);
            session = null;
            leader = null;
            ready = false;
            for (const view of initialCameras.keys()) {
                view.cameraTarget = view.getAttribute("camera-target") || "auto auto auto";
            }
            initialCameras.clear();
            start.textContent = message && location.protocol !== "file:" ? "Retry 3D" : "Load 3D";
            status.textContent = message;
            controls();
        }
        async function startLoading() {
            if (session) return;
            const current = session = createSession();
            controls();
            try {
                await loadModels(current, views, message => {
                    if (session === current) status.textContent = message;
                });
                await Promise.all(views.map(view => view.updateComplete));
                if (session !== current) return;
                for (const view of views) {
                    initialCameras.set(view, {
                        target: view.getCameraTarget(),
                        radius: view.getCameraOrbit().radius,
                    });
                }
                for (const {gray} of pairs) {
                    for (const material of gray.model.materials) {
                        const pbr = material.pbrMetallicRoughness;
                        pbr.setBaseColorFactor([.55, .52, .50, 1]);
                        pbr.setMetallicFactor(0);
                        pbr.setRoughnessFactor(.7);
                        pbr.baseColorTexture.setTexture(null);
                        pbr.metallicRoughnessTexture.setTexture(null);
                    }
                }
                ready = true;
                leader = pairs[0].textured;
                resetCamera();
                lastMove = performance.now();
                scheduleRotation();
                status.textContent = "";
                controls();
            } catch (error) {
                if (session === current) reset(error instanceof TypeError ? "Model download failed. Check your connection, then retry." : error.message);
            }
        }
        async function toggleNormal() {
            if (normalController) {
                clearNormal();
                status.textContent = "";
                return;
            }
            const controller = normalController = new AbortController();
            normal.setAttribute("aria-pressed", "true");
            status.textContent = "Preparing normals…";
            try {
                await Promise.all(pairs.map(async pair => {
                    const layer = await normalLayer(pair, controller.signal);
                    if (controller.signal.aborted) return;
                    pair.layer = layer;
                    pair.gray.style.visibility = "hidden";
                    layer.render();
                }));
                if (normalController === controller) status.textContent = "";
            } catch {
                if (normalController !== controller) return;
                clearNormal();
                status.textContent = "Normal view failed. Click Normal to retry.";
            }
        }
        function updateCamera(from) {
            if (!ready || from !== leader) return;
            const {theta, phi, radius} = from.getCameraOrbit();
            const fov = from.getFieldOfView() + "deg";
            const target = from.getCameraTarget();
            const initial = initialCameras.get(from);
            const dx = target.x - initial.target.x;
            const dy = target.y - initial.target.y;
            const dz = target.z - initial.target.z;
            for (const view of views) {
                if (view === from) continue;
                const camera = initialCameras.get(view);
                // Match the motion while preserving each model's fitted scale.
                const scale = initial.radius > 0 ? camera.radius / initial.radius : 1;
                const center = camera.target;
                view.cameraOrbit = theta + "rad " + phi + "rad " + (radius * scale) + "m";
                view.fieldOfView = fov;
                view.cameraTarget = (center.x + dx * scale) + "m " + (center.y + dy * scale) + "m "
                    + (center.z + dz * scale) + "m";
                view.jumpCameraToGoal();
            }
            const activeNormal = normalController;
            if (activeNormal) {
                // model-viewer applies camera changes asynchronously.
                Promise.all(pairs.map(pair => pair.gray.updateComplete)).then(() => {
                    if (normalController === activeNormal && from === leader) {
                        for (const pair of pairs) pair.layer?.render();
                    }
                });
            }
        }
        function scheduleRotation() {
            if (frame || !ready || !visible || reducedMotion.matches) return;
            frame = requestAnimationFrame(rotate);
        }
        function rotate(now) {
            frame = 0;
            if (!ready || !visible || reducedMotion.matches) return;
            if (now - lastMove > 2000 && now - lastFrame >= 32) {
                const {theta, phi, radius} = leader.getCameraOrbit();
                leader.cameraOrbit = (theta + .012) + "rad " + phi + "rad " + radius + "m";
                leader.jumpCameraToGoal();
                lastFrame = now;
            }
            scheduleRotation();
        }
        function resetCamera() {
            lastMove = performance.now();
            const from = leader;
            const current = session;
            from.cameraOrbit = from.dataset.orbit;
            from.cameraTarget = initialCameras.get(from).target.toString();
            from.fieldOfView = "auto";
            from.jumpCameraToGoal();
            from.updateComplete.then(() => {
                if (session === current) updateCamera(from);
            });
        }
        function setSplit(pair, percent) {
            pair.slider.style.left = percent + "%";
            pair.slider.setAttribute("aria-valuenow", Math.round(percent));
            pair.textured.style.clipPath = "inset(0 0 0 " + percent + "%)";
            pair.gray.style.clipPath = "inset(0 " + (100 - percent) + "% 0 0)";
            pair.layer?.render();
        }
        for (const pair of pairs) {
            const {surface, textured, gray, slider} = pair;
            for (const viewer of [textured, gray]) {
                viewer.setAttribute("camera-controls", "");
                viewer.setAttribute("touch-action", "pan-y");
                viewer.setAttribute("loading", "eager");
                viewer.dataset.orbit = viewer.getAttribute("camera-orbit");
                viewer.addEventListener("camera-change", event => {
                    if (event.detail.source === "user-interaction") {
                        leader = viewer;
                        lastMove = performance.now();
                    }
                    updateCamera(viewer);
                });
            }
            slider.tabIndex = 0;
            slider.setAttribute("role", "slider");
            slider.setAttribute("aria-label", "Textured and geometry split");
            slider.setAttribute("aria-valuemin", "5");
            slider.setAttribute("aria-valuemax", "95");
            setSplit(pair, 50);
            function move(percent) {
                const value = Math.max(5, Math.min(95, percent));
                const sync = document.getElementById("syncSliderToggle").checked;
                for (const view of sync ? pairs : [pair]) setSplit(view, value);
            }
            function track(event) {
                const rect = surface.getBoundingClientRect();
                move((event.clientX - rect.left) / rect.width * 100);
            }
            slider.addEventListener("pointerdown", event => {
                slider.setPointerCapture(event.pointerId);
                track(event);
            });
            slider.addEventListener("pointermove", event => {
                if (slider.hasPointerCapture(event.pointerId)) track(event);
            });
            slider.addEventListener("keydown", event => {
                if (event.key !== "ArrowLeft" && event.key !== "ArrowRight") return;
                event.preventDefault();
                move(Number(slider.getAttribute("aria-valuenow")) + (event.key === "ArrowLeft" ? -5 : 5));
            });
        }
        controls();
    }

    const expanded = document.getElementById("viewerModal");
    const expandedContent = document.getElementById("modalContent");
    function openExpanded(item, unload) {
        const placeholder = document.createElement("div");
        item.before(placeholder);
        expandedContent.append(item);
        expanded.classList.add("active");
        closeExpanded = () => {
            unload();
            placeholder.replaceWith(item);
            expanded.classList.remove("active");
            closeExpanded = null;
        };
        document.getElementById("modalClose").focus();
    }
    document.getElementById("modalClose").addEventListener("click", () => closeExpanded?.());
    expanded.addEventListener("click", event => {
        if (event.target === expanded) closeExpanded?.();
    });

    const vae = document.getElementById("vaeModal");
    const vaeBody = document.getElementById("vaeBody");
    const vaeClose = vae.querySelector(".vae-close");
    let vaeSession = null;
    let vaeCard = null;
    function closeVae() {
        if (vaeSession) endSession(vaeSession);
        vaeSession = null;
        vaeBody.replaceChildren();
        vae.classList.remove("open");
        document.body.style.overflow = "";
        vaeCard?.focus();
        vaeCard = null;
    }
    async function openVae(card) {
        closeVae();
        vaeCard = card;
        const current = vaeSession = createSession();
        document.getElementById("vaeTitle").textContent = card.dataset.name;
        const pane = document.createElement("div");
        pane.className = "vae-pane";
        const status = statusElement();
        const viewer = document.createElement("model-viewer");
        viewer.dataset.src = card.dataset.recon;
        for (const [key, value] of Object.entries({
            "camera-controls": "", "camera-orbit": "180deg 75deg auto", "environment-image": "neutral",
            "exposure": ".9", "interaction-prompt": "none", "loading": "eager",
        })) viewer.setAttribute(key, value);
        pane.append(viewer, status);
        vaeBody.replaceChildren(pane);
        vae.classList.add("open");
        document.body.style.overflow = "hidden";
        vaeClose.focus();
        try {
            await loadModels(current, [viewer], message => {
                if (current === vaeSession) status.textContent = message;
            });
            if (current !== vaeSession) return;
            for (const material of viewer.model.materials) material.setDoubleSided(true);
            status.textContent = "";
        } catch (error) {
            if (current !== vaeSession) return;
            endSession(current);
            status.textContent = error.message;
            if (location.protocol !== "file:") status.after(button("Retry 3D", () => openVae(card)));
        }
    }
    vaeClose.addEventListener("click", closeVae);
    vae.addEventListener("click", event => {
        if (event.target === vae) closeVae();
    });
    document.addEventListener("keydown", event => {
        if (event.key !== "Escape") return;
        if (vaeSession) closeVae();
        else closeExpanded?.();
    });
    for (const card of document.querySelectorAll(".vae-card")) card.addEventListener("click", () => openVae(card));
    for (const item of document.querySelectorAll(".results-gallery-item")) {
        const surface = item.querySelector(".split-viewer");
        if (surface) setupGroup(surface, [surface], item);
    }
    for (const row of document.querySelectorAll(".results-row")) {
        const surfaces = row.querySelectorAll(".split-viewer");
        if (surfaces.length) setupGroup(row, surfaces);
    }

    const observer = new IntersectionObserver(entries => {
        for (const entry of entries) {
            if (!entry.isIntersecting) continue;
            entry.target.classList.add("visible");
            observer.unobserve(entry.target);
        }
    }, {threshold: .08});
    for (const node of document.querySelectorAll(".fade-in")) observer.observe(node);
})();

