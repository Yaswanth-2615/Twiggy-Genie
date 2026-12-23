"use client";

import { motion, useMotionValue, useSpring, useReducedMotion } from "motion/react";

export function GenieOrb() {
  const horizontalPosition = useMotionValue(0);
  const verticalPosition = useMotionValue(0);
  const horizontalSpring = useSpring(horizontalPosition, { stiffness: 100, damping: 22 });
  const verticalSpring = useSpring(verticalPosition, { stiffness: 100, damping: 22 });
  const reducedMotion = useReducedMotion();
  return <div className="orb-stage" aria-hidden="true" onPointerMove={(event) => {
    if (reducedMotion || event.pointerType !== "mouse") return;
    const bounds = event.currentTarget.getBoundingClientRect();
    horizontalPosition.set(((event.clientX - bounds.left) / bounds.width - 0.5) * 30);
    verticalPosition.set(((event.clientY - bounds.top) / bounds.height - 0.5) * 30);
  }} onPointerLeave={() => { horizontalPosition.set(0); verticalPosition.set(0); }}>
    <div className="orb-halo"/><div className="orbit orbit-outer"/><div className="orbit orbit-inner"/>
    <motion.div className="orb-float" style={{x:horizontalSpring,y:verticalSpring}}><div className="orb-core"><span>✦</span></div></motion.div>
    <div className="orbit-label label-budget"><i/> Budget aware</div><div className="orbit-label label-diet"><i/> Your preferences</div><div className="orbit-label label-time"><i/> Delivery estimates</div><span className="orb-coordinate">GENIE / 02</span>
  </div>;
}
