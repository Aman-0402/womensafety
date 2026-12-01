// A small WebGL night city: one beacon (you) and a lit route to it.
(function () {
    const canvas = document.getElementById("city");
    if (!canvas) return;
    const gl = canvas.getContext("webgl", { antialias: true, alpha: true, powerPreference: "low-power" });
    if (!gl) {
        canvas.hidden = true;
        return;
    }

    const vertexSource = `
        attribute vec3 position;
        attribute vec4 color;
        uniform mat4 matrix;
        varying vec4 tint;
        varying float depth;
        void main() {
            gl_Position = matrix * vec4(position, 1.0);
            tint = color;
            depth = gl_Position.w;
        }`;
    const fragmentSource = `
        precision mediump float;
        uniform float alpha;
        varying vec4 tint;
        varying float depth;
        void main() {
            float fog = clamp((depth - 14.0) / 26.0, 0.0, 1.0);
            gl_FragColor = vec4(tint.rgb, tint.a * alpha * (1.0 - fog));
        }`;

    let program, matrixAt, alphaAt, positionAt, colorAt, solid, lights, route, ring, beam;

    function shader(type, source) {
        const item = gl.createShader(type);
        gl.shaderSource(item, source);
        gl.compileShader(item);
        return item;
    }

    // Vertices are x, y, z, r, g, b, a.
    function buffer(data) {
        const id = gl.createBuffer();
        gl.bindBuffer(gl.ARRAY_BUFFER, id);
        gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(data), gl.STATIC_DRAW);
        return { id: id, count: data.length / 7 };
    }

    function quad(out, a, b, c, d, color) {
        [a, b, c, a, c, d].forEach(function (p) { out.push(p[0], p[1], p[2], ...color); });
    }

    // Repeatable pseudo-random numbers keep the city the same on every visit.
    let seed = 7;
    function random() {
        seed = (seed * 16807) % 2147483647;
        return seed / 2147483647;
    }

    function build() {
        const blocks = [], windows = [];
        for (let gx = -9; gx <= 9; gx++) {
            for (let gz = -9; gz <= 9; gz++) {
                if (Math.abs(gx) < 2 && Math.abs(gz) < 2) continue;   // open square
                if (gx === 0 || (gz === 4 && gx < 0)) continue;       // streets
                const x = gx * 1.25, z = gz * 1.25, w = 0.42;
                const h = 0.35 + Math.pow(random(), 2.2) * 3.4;
                const warm = random() > 0.82;
                const top = warm ? [0.55, 0.12, 0.42, 1] : [0.27, 0.2, 0.62, 1];
                const side = [top[0] * 0.55, top[1] * 0.55, top[2] * 0.62, 1];
                const front = [top[0] * 0.36, top[1] * 0.36, top[2] * 0.45, 1];
                const x0 = x - w, x1 = x + w, z0 = z - w, z1 = z + w;
                quad(blocks, [x0, h, z0], [x1, h, z0], [x1, h, z1], [x0, h, z1], top);
                quad(blocks, [x0, 0, z1], [x1, 0, z1], [x1, h, z1], [x0, h, z1], front);
                quad(blocks, [x0, 0, z0], [x1, 0, z0], [x1, h, z0], [x0, h, z0], front);
                quad(blocks, [x1, 0, z0], [x1, 0, z1], [x1, h, z1], [x1, h, z0], side);
                quad(blocks, [x0, 0, z0], [x0, 0, z1], [x0, h, z1], [x0, h, z0], side);
                for (let y = 0.25; y < h - 0.2; y += 0.34) {
                    [-0.2, 0.2].forEach(function (offset) {
                        const faces = [[x + offset, z1 + 0.012, 1], [x + offset, z0 - 0.012, 1],
                                       [x1 + 0.012, z + offset, 0], [x0 - 0.012, z + offset, 0]];
                        faces.forEach(function (face) {
                            if (random() > 0.28) return;
                            const dx = face[2] ? 0.06 : 0, dz = face[2] ? 0 : 0.06;
                            quad(windows,
                                [face[0] - dx, y, face[1] - dz], [face[0] + dx, y, face[1] + dz],
                                [face[0] + dx, y + 0.13, face[1] + dz], [face[0] - dx, y + 0.13, face[1] - dz],
                                [1, 0.72, 0.18, 0.95]);
                        });
                    });
                }
            }
        }
        const path = [];
        const segment = function (x0, z0, x1, z1) {
            quad(path, [x0, 0.03, z0], [x1, 0.03, z0], [x1, 0.03, z1], [x0, 0.03, z1], [1, 0.69, 0, 1]);
        };
        segment(-11, 4.92, 0.08, 5.08);
        segment(-0.08, 0, 0.08, 5.08);

        const circle = [];
        for (let i = 0; i < 64; i++) {
            const a = (i / 64) * Math.PI * 2, b = ((i + 1) / 64) * Math.PI * 2;
            const p = function (angle, r) { return [Math.cos(angle) * r, 0.05, Math.sin(angle) * r]; };
            quad(circle, p(a, 0.92), p(b, 0.92), p(b, 1), p(a, 1), [1, 0.1, 0.3, 1]);
        }
        const pillar = [];
        const low = [1, 0.12, 0.28, 0.95], high = [1, 0.12, 0.28, 0];
        [[0.16, 0, -0.16, 0], [0, 0.16, 0, -0.16]].forEach(function (s) {
            const a = [s[0], 0, s[1]], b = [s[2], 0, s[3]];
            [a, b, [b[0], 7, b[2]], a, [b[0], 7, b[2]], [a[0], 7, a[2]]].forEach(function (p) {
                pillar.push(p[0], p[1], p[2], ...(p[1] ? high : low));
            });
        });

        solid = buffer(blocks);
        lights = buffer(windows);
        route = buffer(path);
        ring = buffer(circle);
        beam = buffer(pillar);
    }

    function setup() {
        program = gl.createProgram();
        gl.attachShader(program, shader(gl.VERTEX_SHADER, vertexSource));
        gl.attachShader(program, shader(gl.FRAGMENT_SHADER, fragmentSource));
        gl.linkProgram(program);
        gl.useProgram(program);
        matrixAt = gl.getUniformLocation(program, "matrix");
        alphaAt = gl.getUniformLocation(program, "alpha");
        positionAt = gl.getAttribLocation(program, "position");
        colorAt = gl.getAttribLocation(program, "color");
        gl.enableVertexAttribArray(positionAt);
        gl.enableVertexAttribArray(colorAt);
        gl.enable(gl.DEPTH_TEST);
        gl.enable(gl.BLEND);
        gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);
        seed = 7;
        build();
    }

    // Column-major 4x4 helpers.
    function multiply(a, b) {
        const out = new Array(16);
        for (let c = 0; c < 4; c++) {
            for (let r = 0; r < 4; r++) {
                out[c * 4 + r] = a[r] * b[c * 4] + a[4 + r] * b[c * 4 + 1] +
                                 a[8 + r] * b[c * 4 + 2] + a[12 + r] * b[c * 4 + 3];
            }
        }
        return out;
    }

    function camera(angle, tilt) {
        const wide = canvas.width / canvas.height;
        const f = 1 / Math.tan((wide < 1 ? 58 : 42) * Math.PI / 360);
        const projection = [f / wide, 0, 0, 0, 0, f, 0, 0, 0, 0, -1.004, -1, 0, 0, -0.2, 0];
        // Shift the beacon to the right on wide screens so the headline stays clear.
        projection[8] = wide > 1.3 ? -0.42 : 0;
        projection[9] = wide > 1.3 ? 0 : wide < 1 ? -0.42 : 0.2;
        const c = Math.cos(angle), s = Math.sin(angle);
        const turn = [c, 0, s, 0, 0, 1, 0, 0, -s, 0, c, 0, 0, 0, 0, 1];
        const ct = Math.cos(tilt), st = Math.sin(tilt);
        const pitch = [1, 0, 0, 0, 0, ct, st, 0, 0, -st, ct, 0, 0, 0, 0, 1];
        const back = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, -0.6, -19, 1];
        return multiply(projection, multiply(back, multiply(pitch, turn)));
    }

    function draw(mesh, matrix, alpha) {
        gl.bindBuffer(gl.ARRAY_BUFFER, mesh.id);
        gl.vertexAttribPointer(positionAt, 3, gl.FLOAT, false, 28, 0);
        gl.vertexAttribPointer(colorAt, 4, gl.FLOAT, false, 28, 12);
        gl.uniformMatrix4fv(matrixAt, false, matrix);
        gl.uniform1f(alphaAt, alpha);
        gl.drawArrays(gl.TRIANGLES, 0, mesh.count);
    }

    const still = window.matchMedia("(prefers-reduced-motion: reduce)");
    let pointerX = 0, pointerY = 0, easedX = 0, easedY = 0, frame = 0, visible = true;

    function render(time) {
        frame = 0;
        const seconds = still.matches ? 1.2 : time / 1000;
        easedX += (pointerX - easedX) * 0.05;
        easedY += (pointerY - easedY) * 0.05;
        gl.viewport(0, 0, canvas.width, canvas.height);
        gl.clearColor(0, 0, 0, 0);
        gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
        const view = camera(0.7 + Math.sin(seconds * 0.11) * 0.35 + easedX * 0.35, 0.56 + easedY * 0.12);
        gl.depthMask(true);
        draw(solid, view, 1);
        draw(lights, view, 0.9);
        draw(route, view, 0.65 + Math.sin(seconds * 3) * 0.35);
        gl.depthMask(false);
        for (let i = 0; i < 3; i++) {
            const phase = (seconds * 0.38 + i / 3) % 1;
            const size = 0.2 + phase * 5.5;
            draw(ring, multiply(view, [size, 0, 0, 0, 0, 1, 0, 0, 0, 0, size, 0, 0, 0, 0, 1]), 1 - phase);
        }
        draw(beam, view, 1);
        if (visible && !document.hidden && !still.matches) schedule();
    }

    function schedule() {
        if (!frame) frame = requestAnimationFrame(render);
    }

    function resize() {
        const ratio = Math.min(window.devicePixelRatio || 1, 1.5);
        canvas.width = Math.max(1, Math.round(canvas.clientWidth * ratio));
        canvas.height = Math.max(1, Math.round(canvas.clientHeight * ratio));
        schedule();
    }

    setup();
    new ResizeObserver(resize).observe(canvas);
    new IntersectionObserver(function (entries) {
        visible = entries[0].isIntersecting;
        if (visible) schedule();
    }).observe(canvas);
    document.addEventListener("visibilitychange", schedule);
    still.addEventListener("change", schedule);
    window.addEventListener("pointermove", function (event) {
        pointerX = event.clientX / window.innerWidth - 0.5;
        pointerY = event.clientY / window.innerHeight - 0.5;
    }, { passive: true });
    canvas.addEventListener("webglcontextlost", function (event) { event.preventDefault(); });
    canvas.addEventListener("webglcontextrestored", function () { setup(); schedule(); });
})();
