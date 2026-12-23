'use client';
import {useEffect,useRef} from 'react';

export function QuantumOrb({state}:{state:'idle'|'listening'|'thinking'|'speaking'|'confirmation'}) {
 const canvasReference=useRef<HTMLCanvasElement>(null);
 useEffect(()=>{
  const canvas=canvasReference.current;
  if(!canvas)return;
  const context=canvas.getContext('2d');
  if(!context)return;
  const motionPreference=window.matchMedia('(prefers-reduced-motion: reduce)');
  let animationFrame=0;
  const speed=state==='thinking'?1.8:state==='listening'?1.4:state==='speaking'?1.2:.55;
  function draw(timestamp:number){
   if(!context||!canvas)return;
   const time=motionPreference.matches?0:timestamp*.001*speed;
   const center=180;
   const radius=124*(1+(state==='speaking'?.035:.012)*Math.sin(time*4));
   context.clearRect(0,0,360,360);
   const halo=context.createRadialGradient(center,center,radius*.65,center,center,radius*1.42);
   halo.addColorStop(0,'rgba(255,140,20,0)');halo.addColorStop(.46,'rgba(255,145,25,.18)');halo.addColorStop(1,'rgba(255,145,25,0)');
   context.fillStyle=halo;context.fillRect(0,0,360,360);
   context.save();context.beginPath();context.arc(center,center,radius,0,Math.PI*2);context.clip();
   const interior=context.createRadialGradient(145,135,8,180,180,radius);
   interior.addColorStop(0,'#2a1609');interior.addColorStop(.7,'#120b06');interior.addColorStop(1,'#472109');context.fillStyle=interior;context.fillRect(0,0,360,360);
   context.globalCompositeOperation='screen';
   for(let membrane=0;membrane<3;membrane++){
    const tilt=.7+membrane*1.04+time*.13;
    for(let latitude=0;latitude<=66;latitude++){
     const polar=Math.PI*latitude/66;
     for(let longitude=0;longitude<112;longitude++){
      const azimuth=longitude*Math.PI*2/112;
      const distortion=1+.13*Math.sin(azimuth*3+polar*4+time*.8+membrane*2);
      const shell=radius*(.79+membrane*.065)*distortion;
      const horizontal=shell*Math.sin(polar)*Math.cos(azimuth);
      const vertical=shell*Math.cos(polar);
      const depth=shell*Math.sin(polar)*Math.sin(azimuth);
      const rotatedHorizontal=horizontal*Math.cos(tilt)-depth*Math.sin(tilt);
      const rotatedDepth=horizontal*Math.sin(tilt)+depth*Math.cos(tilt);
      const twist=.65*Math.sin(polar*2+time*.32+membrane);
      const projectedHorizontal=rotatedHorizontal*Math.cos(twist)-vertical*Math.sin(twist);
      const projectedVertical=rotatedHorizontal*Math.sin(twist)+vertical*Math.cos(twist);
      const brightness=Math.max(.025,.10+.19*(rotatedDepth/radius)+.20*Math.pow(Math.abs(Math.sin(azimuth+polar*2+time*.35)),12));
      context.fillStyle=`rgba(255,${membrane===1?188:132},${membrane===1?86:35},${brightness})`;
      context.fillRect(center+projectedHorizontal,center+projectedVertical,.85,.85);
     }
    }
   }
   const rim=context.createRadialGradient(center,center,radius*.79,center,center,radius);
   rim.addColorStop(0,'rgba(255,170,65,0)');rim.addColorStop(.87,'rgba(255,165,65,.12)');rim.addColorStop(1,'rgba(255,211,140,.78)');context.fillStyle=rim;context.fillRect(0,0,360,360);
   context.restore();context.strokeStyle='#ffb85b';context.lineWidth=1.2;context.beginPath();context.arc(center,center,radius,0,Math.PI*2);context.stroke();
   if(!motionPreference.matches)animationFrame=requestAnimationFrame(draw);
  }
  draw(performance.now());
  return ()=>cancelAnimationFrame(animationFrame);
 },[state]);
 return <canvas ref={canvasReference} width={360} height={360} className="quantum-orb" aria-hidden="true"/>;
}
