import { NavLink, Link, Outlet, useLocation } from "react-router-dom";
import { useEffect } from "react";

const BrandMark = () => (
  <svg width="26" height="26" viewBox="0 0 26 26" fill="none" aria-hidden="true">
    <circle cx="13" cy="13" r="6" fill="currentColor" />
    <circle cx="13" cy="13" r="10" stroke="currentColor" strokeWidth="1.5" opacity=".55" />
  </svg>
);

export function Shell() {
  const { pathname } = useLocation();
  useEffect(() => { window.scrollTo(0, 0); document.getElementById("main")?.focus({ preventScroll: true }); }, [pathname]);
  const stage = pathname.startsWith("/session") || pathname.startsWith("/replay");
  return (
    <div className={`shell${stage ? " is-stage" : ""}`}>
      <a className="skip" href="#main">Skip to content</a>
      <header className="top">
        <div className="top-in">
          <Link to="/" className="brand"><BrandMark />Say It Back</Link>
          <nav className="nav" aria-label="Main">
            <NavLink to="/replay">Watch</NavLink>
            <NavLink to="/plans">Try it</NavLink>
            <NavLink to="/evaluation">Evaluation</NavLink>
          </nav>
        </div>
      </header>
      <main id="main" tabIndex={-1} style={{ outline: "none" }}><div className="screen" key={pathname}><Outlet /></div></main>
      <footer className="foot"><div className="foot-in">Not a medical device. A prompt for a nurse conversation, not a sign off.</div></footer>
    </div>
  );
}
