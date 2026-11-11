"use client";
import { useEffect } from "react";
import { usePathname } from "next/navigation";

/** Page motion, in one place: scroll reveals ([data-reveal]) and the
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
    if (reduce || !("IntersectionObserver" in window)) {
      els.forEach((e) => e.classList.add("shown"));
      return () => window.removeEventListener("scroll", onScroll);
    }
    const io = new IntersectionObserver((entries) => {
      for (const en of entries) {
        if (!en.isIntersecting) continue;
        const el = en.target as HTMLElement;
        el.classList.add("shown");
        io.unobserve(el);
      }
    }, { threshold: 0.12, rootMargin: "0px 0px -6% 0px" });
    els.forEach((e) => io.observe(e));
    return () => { io.disconnect(); window.removeEventListener("scroll", onScroll); };
  }, [path]);
  return null;
}
