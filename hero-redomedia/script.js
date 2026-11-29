/**
 * Redo Media Hero Experience — Blood & Floating Hands Engine
 * High-performance dual-canvas animation with 3D mouse parallax
 */

(function () {
  'use strict';

  // --- DOM References ---
  const bgCanvas = document.getElementById('bg-canvas');
  const bloodCanvas = document.getElementById('blood-canvas');
  const bgCtx = bgCanvas.getContext('2d');
  const bloodCtx = bloodCanvas.getContext('2d');

  const handTL = document.getElementById('hand-tl');
  const handBR = document.getElementById('hand-br');
  const imgHandTL = document.getElementById('img-hand-tl');
  const imgHandBR = document.getElementById('img-hand-br');
  const textBlock = document.getElementById('hero-text-block');
  const liveClock = document.getElementById('live-clock');

  // Control drawer elements
  const controlToggle = document.getElementById('control-toggle');
  const controlDrawer = document.getElementById('control-drawer');
  const bloodIntensityInput = document.getElementById('blood-intensity');
  const floatingParticlesInput = document.getElementById('floating-particles');
  const modeBtns = document.querySelectorAll('.mode-btn');
  const splashBtn = document.getElementById('trigger-splash');

  // --- Window Sizing ---
  let width = (bgCanvas.width = bloodCanvas.width = window.innerWidth);
  let height = (bgCanvas.height = bloodCanvas.height = window.innerHeight);

  function onResize() {
    width = bgCanvas.width = bloodCanvas.width = window.innerWidth;
    height = bgCanvas.height = bloodCanvas.height = window.innerHeight;
  }
  window.addEventListener('resize', onResize);

  // --- Mouse & 3D Parallax Tracking ---
  const mouse = {
    x: width / 2,
    y: height / 2,
    targetX: width / 2,
    targetY: height / 2,
    normX: 0,
    normY: 0,
    speedX: 0,
    speedY: 0,
    lastX: width / 2,
    lastY: height / 2,
  };

  window.addEventListener('mousemove', (e) => {
    mouse.targetX = e.clientX;
    mouse.targetY = e.clientY;
  });

  window.addEventListener('touchmove', (e) => {
    if (e.touches.length > 0) {
      mouse.targetX = e.touches[0].clientX;
      mouse.targetY = e.touches[0].clientY;
    }
  }, { passive: true });

  // Click on screen or hands to create a blood burst
  window.addEventListener('click', (e) => {
    // If clicking inside control panel, ignore
    if (e.target.closest('#control-panel')) return;
    spawnBloodBurst(e.clientX, e.clientY, 25);
  });

  // --- Simulation Settings ---
  let config = {
    dripRate: 6, // 1 - 10
    floatingCount: 50, // 10 - 120
    dripTimer: 0,
  };

  // --- Background Ambient Atmosphere (Particles & Geometric Glow) ---
  const ambientMotes = [];
  const TOTAL_MOTES = 35;

  for (let i = 0; i < TOTAL_MOTES; i++) {
    ambientMotes.push({
      x: Math.random() * width,
      y: Math.random() * height,
      radius: Math.random() * 2.2 + 0.6,
      vx: (Math.random() - 0.5) * 0.4,
      vy: (Math.random() - 0.7) * 0.5,
      alpha: Math.random() * 0.4 + 0.1,
      pulseSpeed: Math.random() * 0.02 + 0.01,
      phase: Math.random() * Math.PI * 2,
    });
  }

  function renderBackground() {
    bgCtx.clearRect(0, 0, width, height);

    // Subtle center radiant red bloom
    const cx = width / 2 + mouse.normX * 30;
    const cy = height / 2 + mouse.normY * 20;
    const radial = bgCtx.createRadialGradient(cx, cy, 0, cx, cy, Math.max(width, height) * 0.65);
    radial.addColorStop(0, 'rgba(215, 24, 34, 0.22)');
    radial.addColorStop(0.35, 'rgba(125, 12, 20, 0.15)');
    radial.addColorStop(0.7, 'rgba(55, 5, 10, 0.08)');
    radial.addColorStop(1, 'rgba(0, 0, 0, 0)');

    bgCtx.fillStyle = radial;
    bgCtx.fillRect(0, 0, width, height);

    // Render ambient crimson dust motes
    for (let i = 0; i < ambientMotes.length; i++) {
      const p = ambientMotes[i];
      p.x += p.vx;
      p.y += p.vy;
      p.phase += p.pulseSpeed;

      if (p.x < 0) p.x = width;
      if (p.x > width) p.x = 0;
      if (p.y < 0) p.y = height;
      if (p.y > height) p.y = 0;

      const currentAlpha = p.alpha + Math.sin(p.phase) * 0.15;
      bgCtx.beginPath();
      bgCtx.arc(p.x, p.y, p.radius, 0, Math.PI * 2);
      bgCtx.fillStyle = `rgba(255, 60, 70, ${Math.max(0.05, currentAlpha)})`;
      bgCtx.shadowColor = 'rgba(230, 20, 30, 0.6)';
      bgCtx.shadowBlur = 8;
      bgCtx.fill();
    }
    bgCtx.shadowBlur = 0;
  }

  // --- 3D Volumetric & In-Hand Vascular Blood Simulation Engine ---
  const inHandPulses = [];
  const TOTAL_IN_HAND_PULSES = 24;

  for (let i = 0; i < TOTAL_IN_HAND_PULSES; i++) {
    inHandPulses.push({
      hand: i % 2 === 0 ? 'tl' : 'br',
      branch: i % 3,
      progress: Math.random(),
      speed: Math.random() * 0.009 + 0.006,
      radius: Math.random() * 2.8 + 1.8,
      intensity: Math.random() * 0.4 + 0.6,
    });
  }

  const particles3D = [];
  const MAX_3D_PARTICLES = 160;

  class BloodParticle3D {
    constructor(x, y, z, vx, vy, vz, radius = 3.5, type = 'stream') {
      this.x = x;
      this.y = y;
      this.z = z;
      this.vx = vx;
      this.vy = vy;
      this.vz = vz;
      this.radius = radius;
      this.type = type;
      this.life = 1.0;
      this.decay = Math.random() * 0.008 + 0.005;
      this.wobblePhase = Math.random() * Math.PI * 2;
      this.wobbleSpeed = Math.random() * 0.08 + 0.03;
      this.history = [];
      this.maxHistory = 5;
    }

    update() {
      this.history.unshift({ x: this.x, y: this.y, z: this.z, r: this.radius });
      if (this.history.length > this.maxHistory) this.history.pop();

      this.wobblePhase += this.wobbleSpeed;
      this.vy += 0.14;
      this.vx *= 0.99;
      this.vy *= 0.99;
      this.vz *= 0.985;

      this.x += this.vx;
      this.y += this.vy;
      this.z += this.vz;

      const dx = this.x - mouse.x;
      const dy = this.y - mouse.y;
      const dist = Math.hypot(dx, dy);
      if (dist < 100 && dist > 0) {
        const force = ((100 - dist) / 100) * 1.8;
        this.vx += (dx / dist) * force;
        this.vy += (dy / dist) * force;
        this.vz += force * 0.8;
      }

      this.life -= this.decay;
    }
  }

  function getHandAnchorMap() {
    function getAnchor(sel, defaultX, defaultY) {
      const el = document.querySelector(sel);
      if (el) {
        const r = el.getBoundingClientRect();
        return { x: r.left + r.width / 2, y: r.top + r.height / 2 };
      }
      return { x: defaultX, y: defaultY };
    }

    return {
      tl: {
        arm: getAnchor('.drip-anchor-tl-arm', width * 0.12, height * 0.04),
        wrist: getAnchor('.drip-anchor-tl-wrist', width * 0.18, height * 0.10),
        palm: getAnchor('.drip-anchor-tl-palm', width * 0.25, height * 0.18),
        thumb: getAnchor('.drip-anchor-tl-thumb', width * 0.30, height * 0.14),
        index: getAnchor('.drip-anchor-tl-index', width * 0.33, height * 0.24),
        middle: getAnchor('.drip-anchor-tl-middle', width * 0.28, height * 0.28),
      },
      br: {
        arm: getAnchor('.drip-anchor-br-arm', width * 0.92, height * 0.92),
        wrist: getAnchor('.drip-anchor-br-wrist', width * 0.86, height * 0.86),
        palm: getAnchor('.drip-anchor-br-palm', width * 0.80, height * 0.77),
        index: getAnchor('.drip-anchor-br-index', width * 0.76, height * 0.66),
        middle: getAnchor('.drip-anchor-br-middle', width * 0.72, height * 0.72),
        thumb: getAnchor('.drip-anchor-br-thumb', width * 0.70, height * 0.82),
      }
    };
  }

  function evalCubicBezier(p0, p1, p2, p3, t) {
    const mt = 1 - t;
    const mt2 = mt * mt;
    const mt3 = mt2 * mt;
    const t2 = t * t;
    const t3 = t2 * t;
    return {
      x: mt3 * p0.x + 3 * mt2 * t * p1.x + 3 * mt * t2 * p2.x + t3 * p3.x,
      y: mt3 * p0.y + 3 * mt2 * t * p1.y + 3 * mt * t2 * p2.y + t3 * p3.y,
    };
  }

  function project3D(x, y, z) {
    const fov = 420;
    const camRotX = mouse.normY * 0.22;
    const camRotY = mouse.normX * 0.28;

    const dx = x - width / 2;
    const dy = y - height / 2;

    const cosY = Math.cos(camRotY), sinY = Math.sin(camRotY);
    const x1 = dx * cosY - z * sinY;
    const z1 = dx * sinY + z * cosY;

    const cosX = Math.cos(camRotX), sinX = Math.sin(camRotX);
    const y2 = dy * cosX - z1 * sinX;
    const z2 = dy * sinX + z1 * cosX;

    const clampedZ = Math.max(-280, Math.min(340, z2));
    const scale = fov / (fov - clampedZ);

    return {
      x: width / 2 + x1 * scale,
      y: height / 2 + y2 * scale,
      z: z2,
      scale: scale,
    };
  }

  function emit3DStream(fromAnchor, dirX, dirY, power = 1.0) {
    if (particles3D.length >= MAX_3D_PARTICLES) return;
    const vz = Math.random() * 4.5 + 2.5 * power;
    const vx = dirX * (Math.random() * 2.5 + 1.5) + (Math.random() - 0.5) * 0.8;
    const vy = dirY * (Math.random() * 2.2 + 1.0) + (Math.random() - 0.5) * 0.8;
    const r = Math.random() * 3.2 + 2.4;

    particles3D.push(new BloodParticle3D(
      fromAnchor.x + (Math.random() - 0.5) * 6,
      fromAnchor.y + (Math.random() - 0.5) * 6,
      0, vx, vy, vz, r, 'stream'
    ));
  }

  function spawnBloodBurst(x, y, count = 28) {
    for (let i = 0; i < count; i++) {
      const angle = Math.random() * Math.PI * 2;
      const speed = Math.random() * 5.5 + 2.0;
      const vz = Math.random() * 9.0 + 3.0;
      const vx = Math.cos(angle) * speed;
      const vy = Math.sin(angle) * speed - 1.2;
      const r = Math.random() * 4.5 + 2.5;

      particles3D.push(new BloodParticle3D(x, y, Math.random() * 20 - 10, vx, vy, vz, r, 'burst'));
    }
  }

  let streamTimer = 0;

  // Render all blood layers
  function renderBlood() {
    bloodCtx.clearRect(0, 0, width, height);

    const anchors = getHandAnchorMap();
    const time = performance.now() * 0.003;
    const pulseWave = Math.pow(Math.max(0, Math.sin(time * 2.2)), 4) * 0.5 + 0.5;

    // --- A. Flowing IN the Hands: Vascular Arterial Channels ---
    function drawVeinBranch(p0, p1, p2, p3) {
      bloodCtx.save();
      bloodCtx.beginPath();
      bloodCtx.moveTo(p0.x, p0.y);
      bloodCtx.bezierCurveTo(p1.x, p1.y, p2.x, p2.y, p3.x, p3.y);
      bloodCtx.strokeStyle = `rgba(160, 8, 16, ${0.45 * pulseWave})`;
      bloodCtx.lineWidth = 4.5;
      bloodCtx.lineCap = 'round';
      bloodCtx.shadowColor = 'rgba(235, 20, 35, 0.7)';
      bloodCtx.shadowBlur = 10;
      bloodCtx.stroke();

      bloodCtx.strokeStyle = `rgba(255, 35, 50, ${0.75 * pulseWave})`;
      bloodCtx.lineWidth = 2.0;
      bloodCtx.shadowBlur = 0;
      bloodCtx.stroke();
      bloodCtx.restore();
    }

    drawVeinBranch(anchors.tl.arm, anchors.tl.wrist, anchors.tl.palm, anchors.tl.index);
    drawVeinBranch(anchors.tl.arm, anchors.tl.wrist, anchors.tl.palm, anchors.tl.thumb);
    drawVeinBranch(anchors.tl.wrist, anchors.tl.palm, anchors.tl.palm, anchors.tl.middle);

    drawVeinBranch(anchors.br.arm, anchors.br.wrist, anchors.br.palm, anchors.br.index);
    drawVeinBranch(anchors.br.arm, anchors.br.wrist, anchors.br.palm, anchors.br.middle);
    drawVeinBranch(anchors.br.wrist, anchors.br.palm, anchors.br.palm, anchors.br.thumb);

    // In-hand flowing pulses
    for (let i = 0; i < inHandPulses.length; i++) {
      const pulse = inHandPulses[i];
      pulse.progress += pulse.speed * (0.8 + pulseWave * 0.6);

      const handAnchors = pulse.hand === 'tl' ? anchors.tl : anchors.br;
      let p0, p1, p2, p3;

      if (pulse.branch === 0) {
        p0 = handAnchors.arm; p1 = handAnchors.wrist; p2 = handAnchors.palm; p3 = handAnchors.index;
      } else if (pulse.branch === 1) {
        p0 = handAnchors.arm; p1 = handAnchors.wrist; p2 = handAnchors.palm; p3 = handAnchors.thumb;
      } else {
        p0 = handAnchors.wrist; p1 = handAnchors.palm; p2 = handAnchors.palm; p3 = handAnchors.middle;
      }

      if (pulse.progress >= 1.0) {
        pulse.progress = 0;
        const dirX = pulse.hand === 'tl' ? 0.75 : -0.75;
        const dirY = pulse.hand === 'tl' ? 0.65 : -0.65;
        emit3DStream(p3, dirX, dirY, 1.4);
      }

      const pt = evalCubicBezier(p0, p1, p2, p3, pulse.progress);
      bloodCtx.save();
      bloodCtx.beginPath();
      bloodCtx.arc(pt.x, pt.y, pulse.radius * (0.8 + pulseWave * 0.4), 0, Math.PI * 2);
      bloodCtx.fillStyle = `rgba(255, 45, 60, ${pulse.intensity * pulseWave})`;
      bloodCtx.shadowColor = 'rgba(255, 20, 35, 0.9)';
      bloodCtx.shadowBlur = 12;
      bloodCtx.fill();
      bloodCtx.restore();
    }

    // Bulging blood pools at fingertips
    function drawPoolingBlood(pt, baseRadius) {
      const r = baseRadius * (1.0 + Math.sin(time * 3 + pt.x * 0.05) * 0.18 + pulseWave * 0.2);
      bloodCtx.save();
      bloodCtx.beginPath();
      bloodCtx.arc(pt.x, pt.y, r, 0, Math.PI * 2);
      bloodCtx.fillStyle = 'rgba(150, 6, 14, 0.88)';
      bloodCtx.shadowColor = 'rgba(235, 20, 35, 0.85)';
      bloodCtx.shadowBlur = 14;
      bloodCtx.fill();

      bloodCtx.beginPath();
      bloodCtx.arc(pt.x - r * 0.2, pt.y - r * 0.2, r * 0.55, 0, Math.PI * 2);
      bloodCtx.fillStyle = 'rgba(255, 40, 55, 0.92)';
      bloodCtx.shadowBlur = 0;
      bloodCtx.fill();

      bloodCtx.beginPath();
      bloodCtx.arc(pt.x - r * 0.35, pt.y - r * 0.35, r * 0.22, 0, Math.PI * 2);
      bloodCtx.fillStyle = 'rgba(255, 240, 245, 0.95)';
      bloodCtx.fill();
      bloodCtx.restore();
    }

    drawPoolingBlood(anchors.tl.index, 6.0);
    drawPoolingBlood(anchors.tl.palm, 7.5);
    drawPoolingBlood(anchors.br.index, 6.2);
    drawPoolingBlood(anchors.br.palm, 8.0);
    drawPoolingBlood(anchors.br.middle, 5.5);

    // --- B. Continuous Outward 3D Streams (Flowing OUT of Hands) ---
    streamTimer++;
    if (streamTimer >= 3) {
      streamTimer = 0;
      emit3DStream(anchors.tl.index, 0.75, 0.60, 1.2);
      emit3DStream(anchors.tl.palm, 0.45, 0.85, 1.0);
      emit3DStream(anchors.br.index, -0.65, -0.55, 1.3);
      emit3DStream(anchors.br.palm, -0.45, -0.75, 1.1);
    }

    // --- C. Update & 3D Project Outward Blood Particles ---
    const projectedList = [];

    for (let i = particles3D.length - 1; i >= 0; i--) {
      const p = particles3D[i];
      p.update();

      if (p.life <= 0 || p.y > height + 100 || p.z > 360) {
        particles3D.splice(i, 1);
        continue;
      }

      const proj = project3D(p.x, p.y, p.z);
      projectedList.push({
        particle: p,
        proj: proj,
        depth: proj.z,
      });
    }

    projectedList.sort((a, b) => a.depth - b.depth);

    for (let i = 0; i < projectedList.length; i++) {
      const item = projectedList[i];
      const p = item.particle;
      const proj = item.proj;
      const scale = proj.scale;
      const r = Math.max(1.5, p.radius * scale);

      bloodCtx.save();

      if (p.history.length > 1) {
        bloodCtx.beginPath();
        const headProj = project3D(p.history[0].x, p.history[0].y, p.history[0].z);
        bloodCtx.moveTo(headProj.x, headProj.y);
        for (let h = 1; h < p.history.length; h++) {
          const hProj = project3D(p.history[h].x, p.history[h].y, p.history[h].z);
          bloodCtx.lineTo(hProj.x, hProj.y);
        }
        const trailAlpha = Math.min(0.7, p.life * 0.65 * (scale > 1.2 ? 1.0 : 0.6));
        bloodCtx.strokeStyle = `rgba(165, 8, 18, ${trailAlpha})`;
        bloodCtx.lineWidth = Math.max(1.8, r * 0.7);
        bloodCtx.lineCap = 'round';
        bloodCtx.stroke();
      }

      bloodCtx.translate(proj.x, proj.y);

      bloodCtx.beginPath();
      bloodCtx.arc(0, 0, r, 0, Math.PI * 2);
      const forwardIntensity = Math.min(1.0, 0.4 + (proj.z / 300) * 0.6);
      bloodCtx.fillStyle = `rgba(145, 8, 16, ${p.life * forwardIntensity})`;
      bloodCtx.shadowColor = 'rgba(240, 20, 35, 0.85)';
      bloodCtx.shadowBlur = Math.min(25, 8 * scale);
      bloodCtx.fill();

      bloodCtx.beginPath();
      bloodCtx.arc(0, 0, r * 0.72, 0, Math.PI * 2);
      bloodCtx.fillStyle = `rgba(230, 25, 40, ${p.life * forwardIntensity * 0.95})`;
      bloodCtx.fill();

      bloodCtx.beginPath();
      bloodCtx.arc(-r * 0.35, -r * 0.35, r * 0.32, 0, Math.PI * 2);
      bloodCtx.fillStyle = `rgba(255, 235, 240, ${p.life * 0.95})`;
      bloodCtx.shadowBlur = 0;
      bloodCtx.fill();

      bloodCtx.restore();
    }

    // 3. Render Suspended / Floating Blood Droplets across the screen
    for (let i = 0; i < floatingGlobules.length; i++) {
      const g = floatingGlobules[i];

      g.wobbleAngle += g.wobbleSpeed;
      g.y += g.vy;
      g.x += Math.sin(g.wobbleAngle) * g.wobbleAmp + g.vx;

      // Mouse gentle disturbance
      const dx = g.x - mouse.x;
      const dy = g.y - mouse.y;
      const dist = Math.hypot(dx, dy);
      if (dist < 100 && dist > 0) {
        const push = (100 - dist) / 100 * 0.8;
        g.x += (dx / dist) * push;
        g.y += (dy / dist) * push;
      }

      // Loop over screen
      if (g.y > height + 20) {
        g.y = -20;
        g.x = Math.random() * width;
      }

      // Draw floating blood globule
      bloodCtx.save();
      bloodCtx.translate(g.x, g.y);

      // Blood drop shadow & outer red glow
      bloodCtx.beginPath();
      bloodCtx.arc(0, 0, g.radius, 0, Math.PI * 2);
      bloodCtx.fillStyle = `rgba(130, 7, 15, ${g.opacity})`;
      bloodCtx.shadowColor = 'rgba(235, 20, 35, 0.75)';
      bloodCtx.shadowBlur = 12;
      bloodCtx.fill();

      // Translucent inner crimson core
      bloodCtx.beginPath();
      bloodCtx.arc(0, 0, g.radius * 0.72, 0, Math.PI * 2);
      bloodCtx.fillStyle = `rgba(205, 18, 30, ${g.opacity * 0.9})`;
      bloodCtx.fill();

      // Specular highlight dot (light reflection on glossy fluid)
      bloodCtx.beginPath();
      bloodCtx.arc(-g.radius * 0.35, -g.radius * 0.35, g.radius * 0.32, 0, Math.PI * 2);
      bloodCtx.fillStyle = `rgba(255, 220, 225, ${g.opacity * 0.95})`;
      bloodCtx.shadowBlur = 0;
      bloodCtx.fill();

      bloodCtx.restore();
    }
  }

  // --- 3D Parallax & Hand Transform Interpolation ---
  let currentTLX = 0, currentTLY = 0, currentTLRot = 0;
  let currentBRX = 0, currentBRY = 0, currentBRRot = 0;
  let currentTextX = 0, currentTextY = 0;

  function updateParallax() {
    // Lerp mouse coordinates
    mouse.x += (mouse.targetX - mouse.x) * 0.08;
    mouse.y += (mouse.targetY - mouse.y) * 0.08;

    mouse.speedX = mouse.x - mouse.lastX;
    mouse.speedY = mouse.y - mouse.lastY;
    mouse.lastX = mouse.x;
    mouse.lastY = mouse.y;

    mouse.normX = (mouse.x / width) * 2 - 1; // -1 to 1
    mouse.normY = (mouse.y / height) * 2 - 1;

    // Target transforms for Top-Left Hand
    const targetTLX = mouse.normX * 24;
    const targetTLY = mouse.normY * 18;
    const targetTLRot = mouse.normX * 2.2 - mouse.normY * 1.5;

    currentTLX += (targetTLX - currentTLX) * 0.06;
    currentTLY += (targetTLY - currentTLY) * 0.06;
    currentTLRot += (targetTLRot - currentTLRot) * 0.06;

    handTL.style.transform = `translate3d(${currentTLX}px, ${currentTLY}px, 0px) rotate(${currentTLRot}deg)`;

    // Target transforms for Bottom-Right Hand (opposite depth reaction)
    const targetBRX = -mouse.normX * 28;
    const targetBRY = -mouse.normY * 20;
    const targetBRRot = -mouse.normX * 2.5 + mouse.normY * 1.8;

    currentBRX += (targetBRX - currentBRX) * 0.06;
    currentBRY += (targetBRY - currentBRY) * 0.06;
    currentBRRot += (targetBRRot - currentBRRot) * 0.06;

    handBR.style.transform = `translate3d(${currentBRX}px, ${currentBRY}px, 0px) rotate(${currentBRRot}deg)`;

    // Target transforms for Hero Center Text (subtle counter-parallax)
    const targetTextX = -mouse.normX * 10;
    const targetTextY = -mouse.normY * 8;

    currentTextX += (targetTextX - currentTextX) * 0.08;
    currentTextY += (targetTextY - currentTextY) * 0.08;

    textBlock.style.transform = `translate(calc(-50% + ${currentTextX}px), calc(-50% + ${currentTextY}px))`;
  }

  // --- Realtime Clock Display ---
  function updateClock() {
    if (!liveClock) return;
    const now = new Date();
    let hours = now.getHours();
    const minutes = String(now.getMinutes()).padStart(2, '0');
    const ampm = hours >= 12 ? 'PM' : 'AM';
    hours = hours % 12 || 12;
    liveClock.textContent = `${hours}:${minutes} ${ampm}`;
  }
  updateClock();
  setInterval(updateClock, 30000);

  // --- Interactive Drawer Controls ---
  controlToggle.addEventListener('click', () => {
    controlDrawer.classList.toggle('open');
  });

  bloodIntensityInput.addEventListener('input', (e) => {
    config.dripRate = parseInt(e.target.value, 10);
  });

  floatingParticlesInput.addEventListener('input', (e) => {
    config.floatingCount = parseInt(e.target.value, 10);
    initFloatingGlobules();
  });

  modeBtns.forEach((btn) => {
    btn.addEventListener('click', () => {
      modeBtns.forEach((b) => b.classList.remove('active'));
      btn.classList.add('active');

      const style = btn.getAttribute('data-style');
      if (style === 'blood-saturated') {
        imgHandTL.classList.add('blood-saturated');
        imgHandBR.classList.add('blood-saturated');
      } else {
        imgHandTL.classList.remove('blood-saturated');
        imgHandBR.classList.remove('blood-saturated');
      }
    });
  });

  splashBtn.addEventListener('click', () => {
    const anchors = getHandAnchors();
    anchors.forEach((a) => spawnBloodBurst(a.x, a.y, 16));
  });

  // Clicking on hands directly triggers a splash of blood
  handTL.addEventListener('click', (e) => {
    e.stopPropagation();
    spawnBloodBurst(e.clientX, e.clientY, 30);
  });

  handBR.addEventListener('click', (e) => {
    e.stopPropagation();
    spawnBloodBurst(e.clientX, e.clientY, 30);
  });

  // --- Main Animation Loop ---
  initFloatingGlobules();

  function loop() {
    renderBackground();
    renderBlood();
    updateParallax();
    requestAnimationFrame(loop);
  }

  requestAnimationFrame(loop);
})();
