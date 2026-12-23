import { BrandLogo } from "@/components/shared/brand-logo";
import { GenieOrb } from "@/components/animations/genie-orb";
const experienceSteps = [
  { number: "01", title: "Speak your craving.", description: "Tell Genie your taste, budget and dietary needs in your own words." },
  { number: "02", title: "Discover your match.", description: "Explore restaurant and dish options with estimated delivery times." },
  { number: "03", title: "You make the call.", description: "Review your cart and approve your order before it is placed." },
];
export default function Home() {
  return <main className="landing"><header className="navigation"><BrandLogo/><a href="#experience" className="navigation-link">The experience <span aria-hidden="true">↗</span></a><span className="edition">FOOD, REIMAGINED.</span></header><section className="hero"><div className="hero-copy"><div className="eyebrow"><span className="signal"/> THE AI FOOD CONCIERGE</div><h1>Your wish.<br/><em>Your dish.</em></h1><p className="hero-description">Less scrolling. More savouring. Meet the food concierge that understands what you crave, what you can spend, and what matters to you.</p><a className="primary-action" href="#experience">Discover the experience <span aria-hidden="true">↘</span></a><div className="hero-footnote">BUILT AROUND YOU <span> / </span> POWERED BY INTELLIGENCE</div></div><GenieOrb/></section><section className="experience" id="experience"><div className="section-heading"><span className="eyebrow">THE GENIE METHOD</span><h2>From craving to cart.</h2></div><div className="step-grid">{experienceSteps.map((experienceStep)=><article className="experience-step" key={experienceStep.number}><span className="step-number">{experienceStep.number} /</span><h3>{experienceStep.title}</h3><p>{experienceStep.description}</p></article>)}</div></section><footer className="landing-footer"><BrandLogo/><span>Designed for the way you eat.</span></footer></main>;
}
