"use client";

import Link from "next/link";
import { useState } from "react";
import { motion, useReducedMotion } from "motion/react";
import { BrandLogo } from "@/components/shared/brand-logo";
import { GenieOrb } from "@/components/animations/genie-orb";

const cravingExamples = ["Spicy vegetarian food under ₹300", "A Jain dinner for two", "Comfort food without peanuts"];

export default function Home() {
  const [craving, setCraving] = useState("");
  const [preview, setPreview] = useState("");
  const [budget, setBudget] = useState(300);
  const [lightTheme, setLightTheme] = useState(false);
  const reducedMotion = useReducedMotion();
  const exampleTotal = 228;
  return (
    <main className={`landing cinematic ${lightTheme ? "light-theme" : ""}`}>
      <header className="navigation">
        <BrandLogo />
        <div className="auth-nav"><Link href="/login">Log in</Link><Link className="auth-primary" href="/signup">Get started</Link></div>
        <button className="theme-button" onClick={() => setLightTheme(!lightTheme)} aria-pressed={lightTheme}>{lightTheme ? "☾ Dark" : "☀ Light"}</button>
      </header>
      <section className="hero">
        <div className="hero-copy">
          <div className="eyebrow"><span className="signal" /> THE AI FOOD CONCIERGE</div>
          <h1>Your wish.<br/><em>Your dish.</em></h1>
          <p className="hero-description">One conversation. Endless cravings. Food that fits your taste, time and budget.</p>
          <form className="craving-composer" onSubmit={(event) => { event.preventDefault(); setPreview(craving.trim()); }}>
            <label htmlFor="craving">What are you craving?</label>
            <div className="composer-row"><input id="craving" value={craving} onChange={(event) => { setCraving(event.target.value); setPreview(""); }} placeholder="Something spicy under ₹300…" maxLength={4000} required/><motion.button whileTap={reducedMotion ? undefined : {scale: 0.92}} type="submit" disabled={!craving.trim()} aria-label="Preview craving">↗</motion.button></div>
            <div className="suggestions">{cravingExamples.map((example) => <button type="button" key={example} onClick={() => {setCraving(example); setPreview("");}}>{example}</button>)}</div>
            <p className="demo-note" aria-live="polite">{preview ? `Preview request: ${preview}. Live Genie chat will be connected after authentication.` : "Interactive preview · No order is placed."}</p>
          </form>
          <a className="navigation-link" href="#experience">Explore the experience ↓</a>
        </div>
        <GenieOrb />
      </section>
      <section className="experience" id="experience">
        <div className="section-heading"><span className="eyebrow">INTELLIGENCE YOU CAN TASTE</span><h2>From craving to cart.</h2><p className="demo-note">Illustrative feature previews — not live restaurant or order data.</p></div>
        <div className="bento-grid">
          <motion.article className="experience-step bento-wide" whileHover={reducedMotion ? undefined : {y:-4}}><span className="step-number">01 / CONVERSATION</span><h3>Less searching. More savouring.</h3><p>Tell Genie what matters in your own words.</p><div className="sample-chat"><span>You</span><p>Vegetarian, spicy, under ₹300.</p><span>Genie · example</span><p>I&apos;ll look for matching dishes and check your preferences before suggesting a cart.</p></div></motion.article>
          <motion.article className="experience-step" whileHover={reducedMotion ? undefined : {y:-4}}><span className="step-number">02 / BUDGET</span><h3>Stay in control.</h3><div className="budget-value">₹{exampleTotal}<small> / ₹{budget}</small></div><div className="budget-track"><motion.div animate={{width:`${Math.min(100,exampleTotal/budget*100)}%`}} transition={{duration:reducedMotion?0:0.35}} style={{background:exampleTotal>budget?"#e66b66":"#25c98a"}}/></div><label htmlFor="budget">Example budget: ₹{budget}</label><input id="budget" type="range" min={100} max={1000} step={25} value={budget} onChange={(event)=>setBudget(Number(event.target.value))}/><p aria-live="polite">{exampleTotal>budget?`₹${exampleTotal-budget} over budget`:`₹${budget-exampleTotal} remaining`}</p></motion.article>
          <article className="experience-step"><span className="step-number">03 / PREFERENCES</span><h3>Your dietary shield.</h3><p>Diet and listed allergen checks before checkout.</p><div className="diet-tags"><span>Vegetarian</span><span>Jain</span><span>Allergen aware</span></div><p className="demo-note">Ingredient and cross-contact risks still need checking.</p></article>
          <article className="experience-step bento-wide"><span className="step-number">04 / CONTROL</span><h3>You make the call.</h3><p>Review your cart and explicitly approve an order before placement.</p><div className="journey">{["Discover", "Review", "Approve", "Track"].map((stage,index)=><div key={stage}><span>{String(index+1).padStart(2,"0")}</span>{stage}</div>)}</div></article>
        </div>
      </section>
      <footer className="landing-footer"><BrandLogo/><span>Designed for the way you eat.</span></footer>
    </main>
  );
}
