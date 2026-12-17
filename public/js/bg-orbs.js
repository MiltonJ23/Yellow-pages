document.addEventListener("DOMContentLoaded", () => {
    const stage = document.getElementById("frosted-stage");
    if (!stage) return;

    const orbElements = Array.from(stage.querySelectorAll(".mupeci-orb"));
    if (orbElements.length === 0) return;

    let width = window.innerWidth;
    let height = window.innerHeight;

    const orbs = orbElements.map((el, idx) => {
        const computedWidth = parseFloat(window.getComputedStyle(el).width);
        const diameter = computedWidth > 0 ? computedWidth : 120;
        const radius = diameter / 2;

        const startPositions = [
            { x: width * 0.2, y: height * 0.28, vx: 58, vy: 44 },
            { x: width * 0.76, y: height * 0.34, vx: -50, vy: 54 },
            { x: width * 0.48, y: height * 0.72, vx: 46, vy: -52 },
        ];
        const preset = startPositions[idx % startPositions.length];

        return {
            el,
            radius,
            x: Math.min(Math.max(radius, preset.x), Math.max(radius, width - radius)),
            y: Math.min(Math.max(radius, preset.y), Math.max(radius, height - radius)),
            vx: preset.vx,
            vy: preset.vy,
        };
    });

    function renderOrbs() {
        for (const orb of orbs) {
            const tx = orb.x - orb.radius;
            const ty = orb.y - orb.radius;
            orb.el.style.transform = `translate3d(${tx.toFixed(1)}px, ${ty.toFixed(1)}px, 0)`;
        }
    }

    renderOrbs();

    window.addEventListener("resize", () => {
        width = window.innerWidth;
        height = window.innerHeight;
        for (const orb of orbs) {
            orb.x = Math.min(Math.max(orb.radius, orb.x), Math.max(orb.radius, width - orb.radius));
            orb.y = Math.min(Math.max(orb.radius, orb.y), Math.max(orb.radius, height - orb.radius));
        }
    });

    let lastTime = performance.now();

    function step(now) {
        const dt = Math.min((now - lastTime) / 1000, 0.05);
        lastTime = now;

        for (const orb of orbs) {
            orb.x += orb.vx * dt;
            orb.y += orb.vy * dt;

            if (orb.x - orb.radius <= 0) {
                orb.x = orb.radius;
                orb.vx = Math.abs(orb.vx);
            } else if (orb.x + orb.radius >= width) {
                orb.x = Math.max(orb.radius, width - orb.radius);
                orb.vx = -Math.abs(orb.vx);
            }

            if (orb.y - orb.radius <= 0) {
                orb.y = orb.radius;
                orb.vy = Math.abs(orb.vy);
            } else if (orb.y + orb.radius >= height) {
                orb.y = Math.max(orb.radius, height - orb.radius);
                orb.vy = -Math.abs(orb.vy);
            }
        }

        for (let i = 0; i < orbs.length; i++) {
            for (let j = i + 1; j < orbs.length; j++) {
                const a = orbs[i];
                const b = orbs[j];
                const dx = b.x - a.x;
                const dy = b.y - a.y;
                const dist = Math.hypot(dx, dy);
                const minDist = a.radius + b.radius;

                if (dist > 0 && dist < minDist) {
                    const nx = dx / dist;
                    const ny = dy / dist;

                    const overlap = (minDist - dist) / 2;
                    a.x -= nx * overlap;
                    a.y -= ny * overlap;
                    b.x += nx * overlap;
                    b.y += ny * overlap;

                    const dvx = b.vx - a.vx;
                    const dvy = b.vy - a.vy;
                    const velAlongNormal = dvx * nx + dvy * ny;

                    if (velAlongNormal < 0) {
                        a.vx += velAlongNormal * nx;
                        a.vy += velAlongNormal * ny;
                        b.vx -= velAlongNormal * nx;
                        b.vy -= velAlongNormal * ny;
                    }
                }
            }
        }

        renderOrbs();
        requestAnimationFrame(step);
    }

    requestAnimationFrame(step);
});