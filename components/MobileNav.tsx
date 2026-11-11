"use client";
import { useEffect, useState } from "react";
import { createPortal } from "react-dom";
import { usePathname } from "next/navigation";
import { Link } from "next-view-transitions";
import UserChip from "./UserChip";

/** Phone navigation: a menu button in the top bar and a full-screen sheet. */
export default function MobileNav({ items, active }: { items: { href: string; label: string }[]; active: string }) {
  const [open, setOpen] = useState(false);
  const [mounted, setMounted] = useState(false);
  const path = usePathname();
  useEffect(() => setMounted(true), []);
  useEffect(() => setOpen(false), [path]);
  useEffect(() => {
    document.documentElement.classList.toggle("nav-open", open);
    const esc = (e: KeyboardEvent) => e.key === "Escape" && setOpen(false);
    window.addEventListener("keydown", esc);
    return () => { document.documentElement.classList.remove("nav-open"); window.removeEventListener("keydown", esc); };
  }, [open]);
  return (
    <>
      <button type="button" className={`nav-btn${open ? " open" : ""}`} aria-label={open ? "Close menu" : "Open menu"} aria-expanded={open} onClick={() => setOpen(!open)}>
        <i /><i />
      </button>
      {mounted && createPortal(
        <div className={`nav-sheet${open ? " open" : ""}`} aria-hidden={!open}>
          <nav>
            {items.map((n, k) => (
              <Link key={n.href} href={n.href} tabIndex={open ? 0 : -1} className={active === n.label ? "active" : ""}
                style={{ ["--i" as any]: k }} onClick={() => setOpen(false)}>{n.label}</Link>
            ))}
          </nav>
          <div className="nav-sheet-foot" onClick={() => setOpen(false)}><UserChip /></div>
        </div>, document.body)}
    </>
  );
}
