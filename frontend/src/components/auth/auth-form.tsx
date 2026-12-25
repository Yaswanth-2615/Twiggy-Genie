'use client';
import {useState, type FormEvent} from 'react';
import {useRouter} from 'next/navigation';
import Link from 'next/link';
import {motion} from 'motion/react';
import {BrandLogo} from '@/components/shared/brand-logo';
import {requestApi,saveToken,clearToken,type Signup,type Diet} from '@/lib/auth';
const cities=['Bengaluru','Mumbai','Delhi','Hyderabad','Chennai','Pune'];
const diets: {value:Diet;label:string}[]=[{value:'veg',label:'Vegetarian'},{value:'jain',label:'Jain'},{value:'eggetarian',label:'Eggetarian'},{value:'nonveg',label:'Non-vegetarian'}];
const allergenOptions=['peanut','tree_nut','dairy','egg','gluten','soy','sesame','fish','shellfish'];
export function AuthForm({signup}:{signup:boolean}){
 const router=useRouter();
 const [step,setStep]=useState(0);
 const [registered,setRegistered]=useState(false);
 const [locating,setLocating]=useState(false);
 const [voiceOptIn,setVoiceOptIn]=useState(false);
 const [details,setDetails]=useState<Signup>({name:'',email:'',password:'',city:'Hyderabad',address:'',diet:'nonveg',allergens:[],budget:500,lat:null,lng:null});
 const [error,setError]=useState(''); const [busy,setBusy]=useState(false); const [locationStatus,setLocationStatus]=useState('');
 function update<Field extends keyof Signup>(field:Field,value:Signup[Field]){setDetails(previous=>({...previous,[field]:value}));}
 function locate(){
  if(locating)return;
  if(!navigator.geolocation){setLocationStatus('Location is unavailable. Enter your address manually.');return;}
  setLocating(true);
  setLocationStatus('Requesting location…');
  navigator.geolocation.getCurrentPosition(async position=>{
   const {latitude:lat,longitude:lng}=position.coords;
   setDetails(previous=>({...previous,lat,lng}));
   setLocationStatus('Coordinates captured. Finding your address…');
   try{
    const params=new URLSearchParams({format:'jsonv2',lat:String(lat),lon:String(lng)});
    const response=await fetch(`https://nominatim.openstreetmap.org/reverse?${params}`,{signal:AbortSignal.timeout(12000)});
    if(!response.ok)throw new Error('Address lookup unavailable');
    const data=await response.json();
    if(typeof data.display_name!=='string'||!data.display_name.trim())throw new Error('Address not found');
    setDetails(previous=>({...previous,address:data.display_name.trim()}));
    setLocationStatus('Address detected. Confirm your city and add your house or flat number if needed.');
   }catch{
    setLocationStatus('Coordinates captured, but address lookup is unavailable. Enter your address manually.');
   }finally{setLocating(false);}
  },()=>{setLocationStatus('Location unavailable. Enter your address manually.');setLocating(false);},{timeout:10000,maximumAge:0,enableHighAccuracy:true});
 }
 async function submit(event:FormEvent<HTMLFormElement>){event.preventDefault();if(locating)return;setError('');if(signup&&step<2){setStep(step+1);return;}setBusy(true);if(voiceOptIn&&typeof window.speechSynthesis!=='undefined'){window.speechSynthesis.resume();}try{if(signup){await requestApi('/api/auth/signup','POST',details);clearToken();setRegistered(true);return;}const result=await requestApi<{token:string}>('/api/auth/login','POST',{email:details.email,password:details.password});if(!result.token)throw new Error('Missing session token');saveToken(result.token);sessionStorage.setItem('twiggy-welcome-pending','1');sessionStorage.setItem('twiggy-voice-opt-in',voiceOptIn?'1':'0');router.replace('/genie');}catch(problem){setError(problem instanceof Error?problem.message:'Unable to connect');}finally{setBusy(false);}}
 if(registered)return <main className="auth-shell" style={{display:"grid",gridTemplateColumns:"minmax(0, 1fr)",minHeight:"100dvh",placeItems:"center"}}><section className="auth-panel" style={{width:"100%",maxWidth:640}}><div className="auth-card" style={{textAlign:"center"}}><BrandLogo/><h2>Account created successfully</h2><p role="status">Please log in with your email and password to continue.</p><button type="button" className="auth-primary" style={{color:"#171717",width:"100%",marginTop:16}} onClick={()=>router.replace("/login")}>Go to Login</button></div></section></main>;
 return <main className="auth-shell"><aside className="auth-story"><BrandLogo/><div><p className="eyebrow">YOUR PERSONAL FOOD CONCIERGE</p><h1>Good food.<br/><em>On your terms.</em></h1><p>Set your tastes, your budget and your boundaries. Genie takes it from there.</p></div><Link href="/">← Back to home</Link></aside><section className="auth-panel"><motion.div initial={{opacity:0,y:8}} animate={{opacity:1,y:0}} className="auth-card"><p className="eyebrow">{signup?`STEP ${step+1} OF 3`:'WELCOME BACK'}</p><h2>{signup?['Create your account','Where should we deliver?','Make Genie yours'][step]:'Sign in'}</h2>{signup&&<div className="auth-progress" aria-label={`Step ${step+1} of 3`}>{[0,1,2].map(index=><span key={index} className={index<=step?'active':''}/>)}</div>}<form onSubmit={submit}>
 {(!signup||step===0)&&<>{signup&&<label>Full name<input required maxLength={100} autoComplete="name" value={details.name} onChange={event=>update('name',event.target.value)}/></label>}<label>Email<input required type="email" autoComplete="email" value={details.email} onChange={event=>update('email',event.target.value)}/></label><label>Password<input required type="password" minLength={signup?8:undefined} maxLength={128} autoComplete={signup?'new-password':'current-password'} value={details.password} onChange={event=>update('password',event.target.value)}/></label></>}
 {signup&&step===1&&<><label>City<select disabled={locating} value={details.city} onChange={event=>setDetails(previous=>({...previous,city:event.target.value,lat:null,lng:null}))}>{cities.map(city=><option key={city}>{city}</option>)}</select></label><label>Delivery address<textarea required disabled={locating} value={details.address} onChange={event=>update('address',event.target.value)} placeholder="House, street, area and landmark"/></label><button type="button" className="auth-secondary" disabled={locating} onClick={locate}>{locating?'Finding location…':'◎ Use current location'}</button><small>Address lookup sends your coordinates to OpenStreetMap / Nominatim. <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">© OpenStreetMap contributors</a>.</small><p role="status">{locationStatus}</p>{details.lat!==null&&<button type="button" className="auth-secondary" disabled={locating} onClick={()=>{setDetails(previous=>({...previous,lat:null,lng:null}));setLocationStatus('Using city-based estimates.');}}>Clear coordinates</button>}</>}
 {signup&&step===2&&<><fieldset><legend>Dietary preference</legend><div className="auth-options">{diets.map(diet=><label key={diet.value}><input type="radio" name="diet" checked={details.diet===diet.value} onChange={()=>update('diet',diet.value)}/>{diet.label}</label>)}</div></fieldset><fieldset><legend>Allergens to avoid</legend><div className="auth-options">{allergenOptions.map(allergen=><label key={allergen}><input type="checkbox" checked={details.allergens.includes(allergen)} onChange={event=>update('allergens',event.target.checked?[...details.allergens,allergen]:details.allergens.filter(item=>item!==allergen))}/>{allergen.replaceAll('_',' ')}</label>)}</div></fieldset><label>Default budget (₹)<input required type="number" min={1} step={1} value={details.budget} onChange={event=>update('budget',Number(event.target.value))}/></label><p>Listed allergens are checked; cross-contact cannot be guaranteed.</p></>}
 {!signup&&<label style={{display:'flex',alignItems:'center',gap:8}}><input style={{width:'auto'}} type="checkbox" checked={voiceOptIn} onChange={event=>setVoiceOptIn(event.target.checked)}/> Enable hands-free Genie after sign-in (microphone stays active while on this site; browser speech services may process audio remotely).</label>}{error&&<p className="auth-error" role="alert">{error}</p>}<button className="auth-primary" disabled={busy||locating} type="submit">{busy?'Connecting…':signup?(step===2?'Create account':'Continue →'):'Sign in →'}</button>{signup&&step>0&&<button type="button" disabled={busy||locating} className="auth-secondary" onClick={()=>{setStep(step-1);setError('');}}>← Previous step</button>}</form><p>{signup?'Already registered?':'New to Genie?'} <Link href={signup?'/login':'/signup'}>{signup?'Sign in':'Create an account'}</Link></p></motion.div></section></main>;
}
