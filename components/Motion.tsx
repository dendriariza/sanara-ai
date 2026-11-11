"use client";
import { useEffect } from "react";
import { usePathname } from "next/navigation";

/** Page motion, in one place: scroll reveals ([data-reveal]), count-up numbers ([data-count]) and the
 *  compact top bar. Pages stay server-rendered; without JavaScript or with reduced motion everything is
 *  simply visible. */
export default function Motion() {
  const path = usePathname();
  useEffect(() => {
    const root = document.documentElement;
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const onScroll = () => root.classList.toggle("scrolled", window.scrollY > 24);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });

    const els = Array.from(document.querySelectorAll<HTMLElement>("[data-reveal]:not(.shown)"));
    const nums = Array.from(document.querySelectorAll<HTMLElement>("[data-count]"));
    if (reduce || !("IntersectionObserver" in window)) {
      els.forEach((e) => e.classList.add("shown"));
      return () => window.removeEventListener("scroll", onScroll);
    }
    const count = (el: HTMLElement) => {
      const to = Number(el.dataset.count);
      if (!Number.isFinite(to) || to <= 0) return;
      const t0 = performance.now(), dur = 900 + Math.min(600, to * 8);
      const step = (t: number) => {
        const p = Math.min(1, (t - t0) / dur), e = 1 - Math.pow(1 - p, 3);
        el.textContent = Math.round(to * e).toLocaleString("en-US");
        if (p < 1) requestAnimationFrame(step);
      };
      el.textContent = "0";
      requestAnimationFrame(step);
    };
    const io = new IntersectionObserver((entries) => {
      for (const en of entries) {
        if (!en.isIntersecting) continue;
        const el = en.target as HTMLElement;
        if (el.dataset.count != null) count(el); else el.classList.add("shown");
        io.unobserve(el);
      }
    }, { threshold: 0.12, rootMargin: "0px 0px -6% 0px" });
    els.forEach((e) => io.observe(e));
    nums.forEach((e) => io.observe(e));
    return () => { io.disconnect(); window.removeEventListener("scroll", onScroll); };
  }, [path]);
  return null;
}
