import Link from "next/link";
export function BrandLogo() {
  return <Link href="/" className="brand" aria-label="Twiggy Genie home"><span className="brand-symbol" aria-hidden="true">✦</span><span>twiggy<span className="accent">genie.</span></span></Link>;
}
