"use client";
import { useEffect } from "react";
import { usePathname } from "next/navigation";

/** Page motion, in one place: scroll reveals ([data-reveal]) and the compact top bar. Pages stay
 *  server-rendered; without JavaScript or with reduced motion everything is simply visible.
 *  Elements added after load (a view switched in, a filtered list) are picked up as they appear. */
export default function Motion() {
  const path = usePathname();
  useEffect(() => {
    const root = document.documentElement;
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const onScroll = () => root.classList.toggle("scrolled", window.scrollY > 24);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });

    const plain = reduce || !("IntersectionObserver" in window);
    const io = plain ? null : new IntersectionObserver((entries) => {
      for (const en of entries) {
        if (!en.isIntersecting) continue;
        (en.target as HTMLElement).classList.add("shown");
        io!.unobserve(en.target);
      }
    }, { threshold: 0.12, rootMargin: "0px 0px -6% 0px" });
    // Tracked per effect run, not on the element: after a client-side navigation the previous run's observer is
    // gone, and anything it had claimed must be observed again or it would stay invisible.
    const seen = new WeakSet<Element>();
    const pick = () => {
      document.querySelectorAll<HTMLElement>("[data-reveal]:not(.shown)").forEach((e) => {
        if (seen.has(e)) return;
        seen.add(e);
        if (io) io.observe(e); else e.classList.add("shown");
      });
    };
    pick();
    const mo = new MutationObserver(pick);
    mo.observe(document.body, { childList: true, subtree: true });
    return () => { mo.disconnect(); io?.disconnect(); window.removeEventListener("scroll", onScroll); };
  }, [path]);
  return null;
}
