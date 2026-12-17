"use client";

import { useEffect, useRef, useState } from "react";
import { RotateCcw, ZoomIn, ZoomOut } from "lucide-react";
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
  const resetTriggerRef = useRef<number>(0);
  const zoomTargetRef = useRef<number>(6.2);

  const targetHeightsRef = useRef<Record<Platform, { base: number; cap: number }>>({
    blinkit: { base: 0.7, cap: 0.15 },
    zepto: { base: 0.7, cap: 0.15 },
    swiggy: { base: 0.7, cap: 0.15 },
  });
  const activePlatformRef = useRef<"all" | Platform>(activePlatform);

  useEffect(() => {
    activePlatformRef.current = activePlatform;
  }, [activePlatform]);

  useEffect(() => {
    const maxSpend = Math.max(...data.map((d) => d.spend), 1);
    const maxFees = Math.max(...data.map((d) => d.fees), 1);

    const next: Record<Platform, { base: number; cap: number }> = {
      blinkit: { base: 0.45, cap: 0.08 },
      zepto: { base: 0.45, cap: 0.08 },
      swiggy: { base: 0.45, cap: 0.08 },
    };

    for (const row of data) {
      if (metric === "spend") {
        const base =
          row.spend > 0 ? 0.55 + (row.spend / maxSpend) * 1.95 : 0.4;
        const cap =
          row.spend > 0
            ? Math.max(0.14, Math.min(0.85, (row.fees / row.spend) * 2.4))
            : 0.08;
        next[row.platform] = { base, cap };
      } else {
        const base =
          row.fees > 0 ? 0.55 + (row.fees / maxFees) * 1.95 : 0.35;
        const cap = row.fees > 0 ? 0.3 : 0.08;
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
        '<div class="flex h-full items-center justify-center font-mono text-xs text-[#78716c]">WebGL unavailable in this browser</div>';
      return;
    }

    const scene = new THREE.Scene();
    const width = container.clientWidth || 480;
    const height = container.clientHeight || 280;
    const camera = new THREE.PerspectiveCamera(36, width / height, 0.1, 100);
    camera.position.set(0, 2.7, 6.2);
    camera.lookAt(0, 1.05, 0);

    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    renderer.setSize(width, height);
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    container.innerHTML = "";
    container.appendChild(renderer.domElement);

    // Subtle warm architectural grid floor on white stage
    const grid = new THREE.GridHelper(10, 20, 0xdfd8cb, 0xefeae0);
    grid.position.y = 0;
    scene.add(grid);

    // 3-point studio lighting for crisp 3D face shading on light canvas
    scene.add(new THREE.HemisphereLight(0xffffff, 0xd6cfc2, 1.15));
    const keyLight = new THREE.DirectionalLight(0xffffff, 1.35);
    keyLight.position.set(4.5, 8, 5.5);
    scene.add(keyLight);
    const rimLight = new THREE.DirectionalLight(0xfaf8f4, 0.65);
    rimLight.position.set(-5, 4, -4);
    scene.add(rimLight);

    const platforms: Platform[] = ["blinkit", "zepto", "swiggy"];
    const xPositions: Record<Platform, number> = {
      blinkit: -1.85,
      zepto: 0,
      swiggy: 1.85,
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
    const disposableGeos: THREE.BufferGeometry[] = [];
    const disposableMats: THREE.Material[] = [];

    for (const plat of platforms) {
      const hex = new THREE.Color(PLATFORM_META[plat].hex);
      const group = new THREE.Group();
      group.position.set(xPositions[plat], 0, 0);

      // Architectural pedestal base plate
      const plinthGeo = new THREE.BoxGeometry(1.26, 0.08, 1.26);
      const plinthMat = new THREE.MeshStandardMaterial({
        color: 0x181615,
        roughness: 0.6,
        metalness: 0.1,
      });
      const plinthMesh = new THREE.Mesh(plinthGeo, plinthMat);
      plinthMesh.position.y = 0.04;
      const plinthEdgeGeo = new THREE.EdgesGeometry(plinthGeo);
      const plinthEdgeMat = new THREE.LineBasicMaterial({ color: 0x44403c });
      plinthMesh.add(new THREE.LineSegments(plinthEdgeGeo, plinthEdgeMat));
      group.add(plinthMesh);

      // Solid Spend Column
      const baseGeo = new THREE.BoxGeometry(0.96, 1, 0.96);
      const baseMat = new THREE.MeshStandardMaterial({
        color: hex,
        roughness: 0.35,
        metalness: 0.08,
        transparent: true,
        opacity: 0.92,
      });
      const baseMesh = new THREE.Mesh(baseGeo, baseMat);
      baseMesh.userData = { platform: plat };

      const baseEdgesGeo = new THREE.EdgesGeometry(baseGeo);
      const baseEdgesMat = new THREE.LineBasicMaterial({
        color: 0x181615,
        transparent: true,
        opacity: 0.45,
      });
      baseMesh.add(new THREE.LineSegments(baseEdgesGeo, baseEdgesMat));

      // Solid Hidden-Fee Cap
      const capGeo = new THREE.BoxGeometry(0.96, 1, 0.96);
      const capMat = new THREE.MeshStandardMaterial({
        color: 0xb91c1c,
        roughness: 0.3,
        metalness: 0.1,
        transparent: true,
        opacity: 0.95,
      });
      const capMesh = new THREE.Mesh(capGeo, capMat);
      capMesh.userData = { platform: plat };

      const capEdgesGeo = new THREE.EdgesGeometry(capGeo);
      const capEdgesMat = new THREE.LineBasicMaterial({
        color: 0x181615,
        transparent: true,
        opacity: 0.55,
      });
      capMesh.add(new THREE.LineSegments(capEdgesGeo, capEdgesMat));

      group.add(baseMesh);
      group.add(capMesh);
      scene.add(group);

      hitTargets.push(baseMesh, capMesh);
      disposableGeos.push(
        plinthGeo,
        plinthEdgeGeo,
        baseGeo,
        baseEdgesGeo,
        capGeo,
        capEdgesGeo
      );
      disposableMats.push(
        plinthMat,
        plinthEdgeMat,
        baseMat,
        baseEdgesMat,
        capMat,
        capEdgesMat
      );

      columnGroups[plat] = {
        group,
        baseMesh,
        capMesh,
        currentBase: 0.5,
        currentCap: 0.12,
      };
    }

    const pointer = new THREE.Vector2(0, 0);
    const raycaster = new THREE.Raycaster();
    let dragX = 0;
    let isPointerDown = false;
    let lastClientX = 0;
    let movedDuringDrag = false;
    let hovered: Platform | null = null;
    let lastResetSignal = resetTriggerRef.current;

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

    const onWheel = (e: WheelEvent) => {
      e.preventDefault();
      zoomTargetRef.current = Math.min(
        9.2,
        Math.max(4.2, zoomTargetRef.current + e.deltaY * 0.004)
      );
    };

    const domEl = renderer.domElement;
    domEl.addEventListener("pointermove", onPointerMove);
    domEl.addEventListener("pointerdown", onPointerDown);
    domEl.addEventListener("wheel", onWheel, { passive: false });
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

      if (resetTriggerRef.current !== lastResetSignal) {
        lastResetSignal = resetTriggerRef.current;
        dragX = 0;
        zoomTargetRef.current = 6.2;
      }

      const selected = activePlatformRef.current;
      const focusX = selected === "all" ? 0 : xPositions[selected] * 0.3;
      const targetCamX = focusX + pointer.x * 0.55 + Math.sin(dragX) * 1.3;
      const targetCamY = 2.65 + pointer.y * 0.25;

      camera.position.x += (targetCamX - camera.position.x) * 0.07;
      camera.position.y += (targetCamY - camera.position.y) * 0.07;
      camera.position.z += (zoomTargetRef.current - camera.position.z) * 0.1;
      camera.lookAt(focusX * 0.4, 1.05, 0);

      for (const plat of platforms) {
        const col = columnGroups[plat];
        const target = targetHeightsRef.current[plat];
        col.currentBase += (target.base - col.currentBase) * 0.1;
        col.currentCap += (target.cap - col.currentCap) * 0.1;

        col.baseMesh.scale.y = col.currentBase;
        col.baseMesh.position.y = 0.08 + col.currentBase / 2;

        col.capMesh.scale.y = col.currentCap;
        col.capMesh.position.y =
          0.08 + col.currentBase + col.currentCap / 2 + 0.02;

        const isHighlighted =
          selected === "all" || selected === plat || hovered === plat;
        const baseMat = col.baseMesh.material as THREE.MeshStandardMaterial;
        const capMat = col.capMesh.material as THREE.MeshStandardMaterial;
        baseMat.opacity = isHighlighted ? 0.92 : 0.35;
        capMat.opacity = isHighlighted ? 0.95 : 0.35;

        const targetScale = hovered === plat || selected === plat ? 1.07 : 1.0;
        col.group.scale.x += (targetScale - col.group.scale.x) * 0.12;
        col.group.scale.z += (targetScale - col.group.scale.z) * 0.12;

        if (!prefersReducedMotion) {
          col.group.rotation.y =
            Math.sin(clockTime * 0.45 + xPositions[plat]) * 0.05;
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
      domEl.removeEventListener("wheel", onWheel);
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
    <div className="relative flex h-full flex-col justify-between border border-[#e4ddd0] bg-white">
      {/* Stage Top HUD */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#e4ddd0] bg-[#faf8f4] px-4 py-2.5">
        <div className="flex items-center gap-2">
          <span className="h-2 w-2 bg-[#047857] animate-pulse" />
          <span className="font-mono text-[11px] font-semibold uppercase tracking-widest text-[#181615]">
            Spend &amp; Fees by App
          </span>
        </div>

        <div className="flex items-center gap-1.5">
          <div className="flex items-center border border-[#e4ddd0] bg-[#faf8f4] p-0.5">
            <button
              type="button"
              onClick={() => setMetric("spend")}
              className={`px-2 py-0.5 font-mono text-[10px] uppercase tracking-wider transition-colors ${
                metric === "spend"
                  ? "bg-[#047857] font-semibold text-white"
                  : "text-[#78716c] hover:text-[#181615]"
              }`}
            >
              Spend
            </button>
            <button
              type="button"
              onClick={() => setMetric("fees")}
              className={`px-2 py-0.5 font-mono text-[10px] uppercase tracking-wider transition-colors ${
                metric === "fees"
                  ? "bg-[#C2410C] font-semibold text-white"
                  : "text-[#78716c] hover:text-[#181615]"
              }`}
            >
              Fees
            </button>
          </div>
          <button
            type="button"
            title="Zoom in"
            aria-label="Zoom in"
            onClick={() => {
              zoomTargetRef.current = Math.max(4.2, zoomTargetRef.current - 0.7);
            }}
            className="border border-[#e4ddd0] bg-[#faf8f4] p-1 text-[#78716c] hover:border-[#181615] hover:text-[#181615]"
          >
            <ZoomIn className="h-3 w-3" />
          </button>
          <button
            type="button"
            title="Zoom out"
            aria-label="Zoom out"
            onClick={() => {
              zoomTargetRef.current = Math.min(9.2, zoomTargetRef.current + 0.7);
            }}
            className="border border-[#e4ddd0] bg-[#faf8f4] p-1 text-[#78716c] hover:border-[#181615] hover:text-[#181615]"
          >
            <ZoomOut className="h-3 w-3" />
          </button>
          <button
            type="button"
            title="Reset 3D camera & filter"
            aria-label="Reset 3D camera and filter"
            onClick={() => {
              resetTriggerRef.current += 1;
              onSelectPlatform("all");
            }}
            className="border border-[#e4ddd0] bg-[#faf8f4] p-1 text-[#78716c] hover:border-[#181615] hover:text-[#181615]"
          >
            <RotateCcw className="h-3 w-3" />
          </button>
        </div>
      </div>

      {/* Interactive WebGL Viewport */}
      <div className="relative h-64 w-full sm:h-72">
        <div ref={containerRef} className="h-full w-full" />

        {/* Live Telemetry Overlay HUD */}
        <div className="pointer-events-none absolute left-3 top-3 border border-[#e4ddd0] bg-white/95 px-2.5 py-1.5 font-mono text-[10px] text-[#181615]">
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
              <p className="text-[#C2410C] tabular-nums">
                Fee Cap: {formatINR(activeInfo.fees)}
              </p>
            </div>
          ) : (
            <span className="text-[#78716c]">
              Drag to orbit; click column to filter
            </span>
          )}
        </div>

        {/* Color Legend Pill */}
        <div className="pointer-events-none absolute right-3 top-3 border border-[#e4ddd0] bg-white/95 px-2 py-1 font-mono text-[10px] text-[#78716c] flex items-center gap-2">
          <span className="inline-flex items-center gap-1">
            <span className="inline-block h-2 w-2 bg-[#B91C1C]" />
            Fee Cap
          </span>
        </div>
      </div>

      {/* Platform Quick-Select Footer */}
      <div className="grid grid-cols-3 divide-x divide-[#e4ddd0] border-t border-[#e4ddd0] bg-white">
        {data.map((row) => {
          const isSelected = activePlatform === row.platform;
          return (
            <button
              key={row.platform}
              type="button"
              onClick={() =>
                onSelectPlatform(isSelected ? "all" : row.platform)
              }
              className={`px-3 py-2.5 text-left transition-colors ${
                isSelected ? "bg-[#f2ede4]" : "hover:bg-[#faf8f4]"
              }`}
            >
              <div className="flex items-center justify-between">
                <span
                  className="inline-flex items-center gap-1.5 font-mono text-[10px] font-semibold uppercase tracking-wider"
                  style={{ color: PLATFORM_META[row.platform].hex }}
                >
                  <span
                    className="inline-block h-2 w-2"
                    style={{ backgroundColor: PLATFORM_META[row.platform].hex }}
                  />
                  {PLATFORM_META[row.platform].label}
                </span>
                <span className="font-mono text-[10px] text-[#78716c] tabular-nums">
                  {row.count}
                </span>
              </div>
              <p className="mt-1 font-mono text-xs font-semibold text-[#181615] tabular-nums">
                {formatINR(metric === "spend" ? row.spend : row.fees)}
              </p>
              <p className="mt-0.5 font-mono text-[10px] text-[#C2410C] tabular-nums">
                {formatINR(row.fees)} fees ({row.spend > 0 ? ((row.fees / row.spend) * 100).toFixed(1) : "0.0"}%)
              </p>
            </button>
          );
        })}
      </div>
    </div>
  );
}
