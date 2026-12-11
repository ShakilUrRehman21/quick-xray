"use client";

import { useEffect, useRef, useState } from "react";
import * as THREE from "three";
import { formatINR, PLATFORM_META } from "@/lib/format";
import type { Platform } from "@/lib/types";

export interface PlatformTelemetry {
  platform: Platform;
  count: number;
  spend: number;
  fees: number;
}

interface TelemetryStage3DProps {
  data: PlatformTelemetry[];
  activePlatform: "all" | Platform;
  onSelectPlatform: (plat: "all" | Platform) => void;
}

type StageMetric = "spend" | "fees";

export function TelemetryStage3D({
  data,
  activePlatform,
  onSelectPlatform,
}: TelemetryStage3DProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const [metric, setMetric] = useState<StageMetric>("spend");
  const [hoveredPlatform, setHoveredPlatform] = useState<Platform | null>(null);

  const targetHeightsRef = useRef<Record<Platform, { base: number; cap: number }>>({
    blinkit: { base: 0.8, cap: 0.2 },
    zepto: { base: 0.8, cap: 0.2 },
    swiggy: { base: 0.8, cap: 0.2 },
  });
  const activePlatformRef = useRef<"all" | Platform>(activePlatform);

  useEffect(() => {
    activePlatformRef.current = activePlatform;
  }, [activePlatform]);

  useEffect(() => {
    const maxSpend = Math.max(...data.map((d) => d.spend), 1);
    const maxFees = Math.max(...data.map((d) => d.fees), 1);

    const next: Record<Platform, { base: number; cap: number }> = {
      blinkit: { base: 0.35, cap: 0.08 },
      zepto: { base: 0.35, cap: 0.08 },
      swiggy: { base: 0.35, cap: 0.08 },
    };

    for (const row of data) {
      if (metric === "spend") {
        const base = row.spend > 0 ? 0.5 + (row.spend / maxSpend) * 2.4 : 0.35;
        const cap = row.spend > 0 ? Math.max(0.12, (row.fees / row.spend) * 2.2) : 0.06;
        next[row.platform] = { base, cap };
      } else {
        const base = row.fees > 0 ? 0.5 + (row.fees / maxFees) * 2.4 : 0.3;
        const cap = row.fees > 0 ? 0.35 : 0.06;
        next[row.platform] = { base, cap };
      }
    }
    targetHeightsRef.current = next;
  }, [data, metric]);

  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;

    let renderer: THREE.WebGLRenderer;
    try {
      renderer = new THREE.WebGLRenderer({
        antialias: true,
        alpha: true,
        powerPreference: "high-performance",
      });
    } catch {
      container.innerHTML =
        '<div class="flex h-full items-center justify-center font-mono text-xs text-zinc-500">WebGL unavailable in this browser</div>';
      return;
    }

    const scene = new THREE.Scene();
    const width = container.clientWidth || 480;
    const height = container.clientHeight || 300;
    const camera = new THREE.PerspectiveCamera(42, width / height, 0.1, 100);
    camera.position.set(0, 3.2, 7.0);
    camera.lookAt(0, 1.0, 0);

    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    renderer.setSize(width, height);
    container.innerHTML = "";
    container.appendChild(renderer.domElement);

    // Architectural grid floor
    const grid = new THREE.GridHelper(12, 24, 0x2e354a, 0x161a26);
    grid.position.y = 0;
    scene.add(grid);

    // Subtle floating particles
    const particleCount = 90;
    const particleGeo = new THREE.BufferGeometry();
    const positions = new Float32Array(particleCount * 3);
    for (let i = 0; i < particleCount; i += 1) {
      positions[i * 3] = (Math.random() - 0.5) * 11;
      positions[i * 3 + 1] = 0.2 + Math.random() * 4.2;
      positions[i * 3 + 2] = (Math.random() - 0.5) * 8;
    }
    particleGeo.setAttribute("position", new THREE.BufferAttribute(positions, 3));
    const particleMat = new THREE.PointsMaterial({
      color: 0x64748b,
      size: 0.045,
      transparent: true,
      opacity: 0.55,
    });
    const particles = new THREE.Points(particleGeo, particleMat);
    scene.add(particles);

    // Ambient + directional lights
    scene.add(new THREE.AmbientLight(0xffffff, 0.65));
    const dirLight = new THREE.DirectionalLight(0xffffff, 1.2);
    dirLight.position.set(4, 7, 5);
    scene.add(dirLight);

    const platforms: Platform[] = ["blinkit", "zepto", "swiggy"];
    const xPositions: Record<Platform, number> = {
      blinkit: -2.1,
      zepto: 0,
      swiggy: 2.1,
    };

    const columnGroups: Record<
      Platform,
      {
        group: THREE.Group;
        baseMesh: THREE.Mesh;
        capMesh: THREE.Mesh;
        currentBase: number;
        currentCap: number;
      }
    > = {} as never;

    const hitTargets: THREE.Object3D[] = [];
    const disposableGeos: THREE.BufferGeometry[] = [particleGeo];
    const disposableMats: THREE.Material[] = [particleMat];

    for (const plat of platforms) {
      const hex = new THREE.Color(PLATFORM_META[plat].hex);
      const group = new THREE.Group();
      group.position.set(xPositions[plat], 0, 0);

      const baseGeo = new THREE.BoxGeometry(1.05, 1, 1.05);
      const baseMat = new THREE.MeshStandardMaterial({
        color: hex,
        roughness: 0.28,
        metalness: 0.35,
        transparent: true,
        opacity: 0.22,
      });
      const baseMesh = new THREE.Mesh(baseGeo, baseMat);
      baseMesh.userData = { platform: plat };

      const baseEdgesGeo = new THREE.EdgesGeometry(baseGeo);
      const baseEdgesMat = new THREE.LineBasicMaterial({
        color: hex,
        transparent: true,
        opacity: 0.9,
      });
      const baseEdges = new THREE.LineSegments(baseEdgesGeo, baseEdgesMat);
      baseMesh.add(baseEdges);

      const capGeo = new THREE.BoxGeometry(1.05, 1, 1.05);
      const capMat = new THREE.MeshStandardMaterial({
        color: 0xf43f5e,
        roughness: 0.25,
        metalness: 0.3,
        transparent: true,
        opacity: 0.36,
      });
      const capMesh = new THREE.Mesh(capGeo, capMat);
      capMesh.userData = { platform: plat };

      const capEdgesGeo = new THREE.EdgesGeometry(capGeo);
      const capEdgesMat = new THREE.LineBasicMaterial({
        color: 0xf43f5e,
        transparent: true,
        opacity: 0.95,
      });
      const capEdges = new THREE.LineSegments(capEdgesGeo, capEdgesMat);
      capMesh.add(capEdges);

      group.add(baseMesh);
      group.add(capMesh);
      scene.add(group);

      hitTargets.push(baseMesh, capMesh);
      disposableGeos.push(baseGeo, baseEdgesGeo, capGeo, capEdgesGeo);
      disposableMats.push(baseMat, baseEdgesMat, capMat, capEdgesMat);

      columnGroups[plat] = {
        group,
        baseMesh,
        capMesh,
        currentBase: 0.4,
        currentCap: 0.1,
      };
    }

    const pointer = new THREE.Vector2(0, 0);
    const raycaster = new THREE.Raycaster();
    let dragX = 0;
    let isPointerDown = false;
    let lastClientX = 0;
    let movedDuringDrag = false;
    let hovered: Platform | null = null;

    const onPointerMove = (e: PointerEvent) => {
      const rect = renderer.domElement.getBoundingClientRect();
      pointer.x = ((e.clientX - rect.left) / rect.width) * 2 - 1;
      pointer.y = -((e.clientY - rect.top) / rect.height) * 2 + 1;

      if (isPointerDown) {
        const delta = e.clientX - lastClientX;
        if (Math.abs(delta) > 2) movedDuringDrag = true;
        dragX += delta * 0.008;
        lastClientX = e.clientX;
      }

      raycaster.setFromCamera(pointer, camera);
      const hits = raycaster.intersectObjects(hitTargets, false);
      const hitPlat = (hits[0]?.object.userData?.platform as Platform) ?? null;
      if (hitPlat !== hovered) {
        hovered = hitPlat;
        setHoveredPlatform(hitPlat);
        renderer.domElement.style.cursor = hitPlat ? "pointer" : "grab";
      }
    };

    const onPointerDown = (e: PointerEvent) => {
      isPointerDown = true;
      lastClientX = e.clientX;
      movedDuringDrag = false;
      renderer.domElement.style.cursor = "grabbing";
    };

    const onPointerUp = () => {
      isPointerDown = false;
      renderer.domElement.style.cursor = hovered ? "pointer" : "grab";
      if (!movedDuringDrag && hovered) {
        onSelectPlatform(
          activePlatformRef.current === hovered ? "all" : hovered
        );
      }
    };

    const domEl = renderer.domElement;
    domEl.addEventListener("pointermove", onPointerMove);
    domEl.addEventListener("pointerdown", onPointerDown);
    window.addEventListener("pointerup", onPointerUp);

    const resizeObserver = new ResizeObserver((entries) => {
      for (const entry of entries) {
        const w = entry.contentRect.width;
        const h = entry.contentRect.height;
        if (w > 0 && h > 0) {
          camera.aspect = w / h;
          camera.updateProjectionMatrix();
          renderer.setSize(w, h);
        }
      }
    });
    resizeObserver.observe(container);

    const prefersReducedMotion = window.matchMedia(
      "(prefers-reduced-motion: reduce)"
    ).matches;

    let rafId = 0;
    let clockTime = 0;

    const renderFrame = () => {
      rafId = requestAnimationFrame(renderFrame);
      clockTime += 0.012;

      const selected = activePlatformRef.current;
      const focusX = selected === "all" ? 0 : xPositions[selected] * 0.35;
      const targetCamX = focusX + pointer.x * 0.65 + Math.sin(dragX) * 1.4;
      const targetCamY = 3.1 + pointer.y * 0.35;

      camera.position.x += (targetCamX - camera.position.x) * 0.06;
      camera.position.y += (targetCamY - camera.position.y) * 0.06;
      camera.lookAt(focusX * 0.5, 1.05, 0);

      if (!prefersReducedMotion) {
        particles.rotation.y = clockTime * 0.06;
      }

      for (const plat of platforms) {
        const col = columnGroups[plat];
        const target = targetHeightsRef.current[plat];
        col.currentBase += (target.base - col.currentBase) * 0.1;
        col.currentCap += (target.cap - col.currentCap) * 0.1;

        col.baseMesh.scale.y = col.currentBase;
        col.baseMesh.position.y = col.currentBase / 2;

        col.capMesh.scale.y = col.currentCap;
        col.capMesh.position.y = col.currentBase + col.currentCap / 2 + 0.03;

        const isHighlighted =
          selected === "all" || selected === plat || hovered === plat;
        const baseMat = col.baseMesh.material as THREE.MeshStandardMaterial;
        baseMat.opacity = isHighlighted ? 0.3 : 0.08;

        const targetScale = hovered === plat || selected === plat ? 1.08 : 1.0;
        col.group.scale.x += (targetScale - col.group.scale.x) * 0.12;
        col.group.scale.z += (targetScale - col.group.scale.z) * 0.12;

        if (!prefersReducedMotion) {
          col.group.rotation.y =
            Math.sin(clockTime * 0.5 + xPositions[plat]) * 0.06;
        }
      }

      renderer.render(scene, camera);
    };

    renderFrame();

    return () => {
      cancelAnimationFrame(rafId);
      resizeObserver.disconnect();
      domEl.removeEventListener("pointermove", onPointerMove);
      domEl.removeEventListener("pointerdown", onPointerDown);
      window.removeEventListener("pointerup", onPointerUp);
      for (const geo of disposableGeos) geo.dispose();
      for (const mat of disposableMats) mat.dispose();
      renderer.dispose();
    };
  }, [onSelectPlatform]);

  const activeInfo = hoveredPlatform
    ? data.find((d) => d.platform === hoveredPlatform)
    : activePlatform !== "all"
    ? data.find((d) => d.platform === activePlatform)
    : null;

  return (
    <div className="relative flex h-full flex-col justify-between border border-[#1e2230] bg-[#080a0f]">
      {/* Stage Top HUD */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#1e2230] px-4 py-2.5">
        <div className="flex items-center gap-2">
          <span className="h-2 w-2 bg-emerald-400 animate-pulse" />
          <span className="font-mono text-[11px] font-semibold uppercase tracking-widest text-zinc-200">
            3D Telemetry Stage
          </span>
        </div>

        <div className="flex items-center border border-[#262c3d] bg-[#0c0e14] p-0.5">
          <button
            type="button"
            onClick={() => setMetric("spend")}
            className={`px-2 py-0.5 font-mono text-[10px] uppercase tracking-wider transition-colors ${
              metric === "spend"
                ? "bg-zinc-100 font-semibold text-zinc-950"
                : "text-zinc-400 hover:text-white"
            }`}
          >
            Spend Scale
          </button>
          <button
            type="button"
            onClick={() => setMetric("fees")}
            className={`px-2 py-0.5 font-mono text-[10px] uppercase tracking-wider transition-colors ${
              metric === "fees"
                ? "bg-rose-500 font-semibold text-white"
                : "text-zinc-400 hover:text-white"
            }`}
          >
            Fee Scale
          </button>
        </div>
      </div>

      {/* Interactive WebGL Viewport */}
      <div className="relative h-64 w-full sm:h-72">
        <div ref={containerRef} className="h-full w-full" />

        {/* Live Telemetry Overlay HUD */}
        <div className="pointer-events-none absolute left-3 top-3 border border-[#262c3d] bg-[#06070a]/90 px-2.5 py-1.5 font-mono text-[10px] text-zinc-300">
          {activeInfo ? (
            <div className="space-y-0.5">
              <p
                className="font-semibold uppercase tracking-wider"
                style={{ color: PLATFORM_META[activeInfo.platform].hex }}
              >
                {PLATFORM_META[activeInfo.platform].label} ({activeInfo.count}{" "}
                orders)
              </p>
              <p className="tabular-nums">
                Spend: {formatINR(activeInfo.spend)}
              </p>
              <p className="text-rose-400 tabular-nums">
                Hidden Fees: {formatINR(activeInfo.fees)}
              </p>
            </div>
          ) : (
            <span className="text-zinc-400">
              Drag to orbit 3D columns; click to filter ledger
            </span>
          )}
        </div>
      </div>

      {/* Platform Quick-Select Footer */}
      <div className="grid grid-cols-3 divide-x divide-[#1e2230] border-t border-[#1e2230] bg-[#0c0e14]">
        {data.map((row) => {
          const isSelected = activePlatform === row.platform;
          return (
            <button
              key={row.platform}
              type="button"
              onClick={() =>
                onSelectPlatform(isSelected ? "all" : row.platform)
              }
              className={`px-3 py-2 text-left transition-colors ${
                isSelected
                  ? "bg-[#171b26]"
                  : "hover:bg-[#11141d]"
              }`}
            >
              <div className="flex items-center justify-between">
                <span
                  className="font-mono text-[10px] font-semibold uppercase tracking-wider"
                  style={{ color: PLATFORM_META[row.platform].hex }}
                >
                  {PLATFORM_META[row.platform].label}
                </span>
                <span className="font-mono text-[10px] text-zinc-500 tabular-nums">
                  {row.count}
                </span>
              </div>
              <p className="mt-0.5 font-mono text-xs font-medium text-zinc-100 tabular-nums">
                {formatINR(metric === "spend" ? row.spend : row.fees)}
              </p>
            </button>
          );
        })}
      </div>
    </div>
  );
}
