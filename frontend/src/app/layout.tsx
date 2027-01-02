import type { Metadata } from "next";
import Link from "next/link";
import PlayerSearch from "@/components/PlayerSearch";
import "./globals.css";

export const metadata: Metadata = {
  title: { default: "The 22 Yard Lab", template: "%s | The 22 Yard Lab" },
  description: "Explore IPL statistics and original cricket research.",
};
export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en">
      <body>
        <a href="#main-content" className="skip-link">Skip to content</a>
        <header className="site-header">
          <div className="site-shell header-inner">
            <Link href="/" className="brand"><span className="brand-mark" aria-hidden="true">22</span><span>THE 22 YARD<span className="brand-lab"> LAB</span></span></Link>
            <nav aria-label="Main navigation"><Link href="/">Home</Link><Link href="/explore">Stats Explorer</Link><Link href="/research">Research &amp; Analysis</Link></nav>
            <PlayerSearch/>
          </div>
        </header>
        <main id="main-content">{children}</main>
        <footer className="site-shell site-footer"><span>The 22 Yard Lab · Independent cricket analytics · <Link href="/methodology">Data &amp; methodology</Link></span><span>Ball-by-ball data: <a href="https://cricsheet.org/" target="_blank" rel="noreferrer">Cricsheet</a> · <a href="https://opendatacommons.org/licenses/by/1-0/" target="_blank" rel="noreferrer">ODC-By</a></span></footer>
      </body>
    </html>
  );
}
