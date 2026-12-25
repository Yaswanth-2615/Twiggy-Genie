'use client';
import {useCallback,useEffect,useRef,useState} from 'react';
import {createPortal} from 'react-dom';
import {QuantumOrb} from '@/components/animations/quantum-orb';
import {DiscoveryCards,type DiscoveryDish} from './discovery-cards';
import {Mic,MicOff,Volume2,Square,X} from 'lucide-react';
type RecognitionResult={isFinal:boolean;0:{transcript:string}};
type Recognition={onstart?:(()=>void)|null;lang:string;continuous:boolean;interimResults:boolean;onresult:((event:{resultIndex:number;results:ArrayLike<RecognitionResult>})=>void)|null;onerror:((event:{error:string})=>void)|null;onend:(()=>void)|null;start:()=>void;abort:()=>void;stop:()=>void};
type SpeechWindow=Window & {SpeechRecognition?:new()=>Recognition;webkitSpeechRecognition?:new()=>Recognition};
const normalize=(text:string)=>text.toLowerCase().replace(/[.!?,।]/g,' ').replace(/\s+/g,' ').trim();
const farewell=new Set(['goodbye','bye','thank you goodbye','thanks goodbye',"that's all",'that is all','thats all','end conversation','close voice','बस इतना ही','अलविदा','bas itna hi']);
export function VoiceControls({busy,confirmation,reply,replySequence,onSend,onFinish,onOpenChat,error,dishes,compact,navigationReply}:{navigationReply:boolean;compact:boolean;busy:boolean;confirmation:boolean;reply:string;replySequence:number;onSend:(text:string)=>void;onFinish:(text:string,answer:string)=>void;onOpenChat:()=>void;error:string;dishes:DiscoveryDish[]}){
 const sendRef=useRef(onSend);
 const replySequenceRef=useRef(replySequence);
 useEffect(()=>{replySequenceRef.current=replySequence;},[replySequence]);
 useEffect(()=>{sendRef.current=onSend;},[onSend]);
 const [immersive,setImmersive]=useState(false);
 const [typed,setTyped]=useState('');
 const [settingsOpen,setSettingsOpen]=useState(false);
 const [standby,setStandby]=useState(false);
 const [welcoming,setWelcoming]=useState(false);
 const [welcomeFallback,setWelcomeFallback]=useState(false);
 const welcomeStarted=useRef(false);
 const standbyEnabled=useRef(false);
 const [wakeCycle,setWakeCycle]=useState(0);
 const [micStatus,setMicStatus]=useState("Idle");
 const micLog=useCallback((message:string)=>{console.info("[Genie voice]",message);setMicStatus(message);},[]);
 const [interruptEnabled,setInterruptEnabled]=useState(true);
 const [language,setLanguage]=useState('en-IN');
 const [listening,setListening]=useState(false);
 const [speaking,setSpeaking]=useState(false);
 const [transcript,setTranscript]=useState('');
 const [notice,setNotice]=useState('');
 const [awaiting,setAwaiting]=useState(false);
 const [resumeTurn,setResumeTurn]=useState(0);
 const silentTurns=useRef(0);
 const consumedResume=useRef(0);
 const listeningTimer=useRef<number|undefined>(undefined);
 const recognition=useRef<Recognition|null>(null);
 const standbyRecognition=useRef<Recognition|null>(null);
 const shutdown=useRef(false);
 const watcherTimer=useRef<number|undefined>(undefined);
 const activeUtterance=useRef<SpeechSynthesisUtterance|null>(null);
 const playbackTimer=useRef<number|undefined>(undefined);
 const sessionOpen=useRef(false);
 const lastSpokenSequence=useRef(0);
 const exitAfterSpeech=useRef(false);
 const launchButton=useRef<HTMLButtonElement>(null);
 const closeButton=useRef<HTMLButtonElement>(null);
 const stopWatcher=useCallback(()=>{window.clearTimeout(watcherTimer.current);const watcher=standbyRecognition.current;standbyRecognition.current=null;if(watcher){watcher.onstart=null;watcher.onend=null;watcher.onresult=null;watcher.onerror=null;try{watcher.abort();}catch{/* Already stopped. */}}},[]);
 const stopAudio=useCallback(()=>{window.clearTimeout(playbackTimer.current);activeUtterance.current=null;window.speechSynthesis?.cancel();setSpeaking(false);},[]);
 const closeVoice=useCallback(()=>{stopWatcher();exitAfterSpeech.current=false;sessionOpen.current=false;window.clearTimeout(listeningTimer.current);const session=recognition.current;recognition.current=null;if(session){session.onend=null;session.onerror=null;session.onresult=null;try{session.abort();}catch{/* Already stopped. */}}stopAudio();setListening(false);setAwaiting(false);setImmersive(false);launchButton.current?.focus();if(standbyEnabled.current&&!shutdown.current){setStandby(true);setNotice("Ready. Say Genie whenever you need me.");setWakeCycle(previous=>previous+1);}},[stopWatcher,stopAudio]);
 useEffect(()=>{shutdown.current=false;function signout(){shutdown.current=true;standbyEnabled.current=false;setStandby(false);setWelcoming(false);closeVoice();}window.addEventListener("twiggy-voice-shutdown",signout);window.addEventListener("pagehide",signout);return()=>{window.removeEventListener("twiggy-voice-shutdown",signout);window.removeEventListener("pagehide",signout);shutdown.current=true;stopWatcher();sessionOpen.current=false;window.clearTimeout(listeningTimer.current);const session=recognition.current;recognition.current=null;if(session){session.onend=null;session.onerror=null;session.onresult=null;try{session.abort();}catch{/* Already stopped. */}}window.clearTimeout(playbackTimer.current);activeUtterance.current=null;window.speechSynthesis?.cancel();};},[closeVoice,stopWatcher]);

 function speak(text:string,returnToChat:boolean){
  if(shutdown.current)return;
  stopWatcher();stopAudio();exitAfterSpeech.current=returnToChat;setSpeaking(true);
  if(!window.speechSynthesis||!window.SpeechSynthesisUtterance){setSpeaking(false);setNotice('Audio unavailable. Read the reply in chat.');if(returnToChat)closeVoice();else setResumeTurn(previous=>previous+1);return;}
  const cleaned=text.replace(/[*#`]/g,'').replace(/₹/g,' rupees ').replace(/\s+/g,' ').trim();
  const chunks=cleaned.match(/.{1,180}(?:\s|$)|\S{1,180}/g)??[cleaned];
  let index=0;
  function finish(failure?:string){window.clearTimeout(playbackTimer.current);activeUtterance.current=null;window.speechSynthesis.cancel();setSpeaking(false);if(returnToChat){closeVoice();return;}setNotice(failure??'Ready for your next request…');setResumeTurn(previous=>previous+1);}
  function next(){if(!sessionOpen.current)return;if(index>=chunks.length){finish();return;}const utterance=new SpeechSynthesisUtterance(chunks[index++]);utterance.lang=/[\u0900-\u097f]/.test(text)?'hi-IN':language;const voices=window.speechSynthesis.getVoices();const voice=voices.find(item=>item.lang===utterance.lang)??voices.find(item=>item.lang.startsWith(utterance.lang.slice(0,2)));if(voice)utterance.voice=voice;activeUtterance.current=utterance;utterance.onstart=()=>{if(activeUtterance.current===utterance){setSpeaking(true);setNotice('Genie is speaking… Say “Hey Genie stop” to interrupt.');}};utterance.onend=()=>{if(activeUtterance.current===utterance){window.clearTimeout(playbackTimer.current);next();}};utterance.onerror=event=>{if(activeUtterance.current===utterance)finish(`Playback failed: ${event.error}. Tap Replay or return to chat.`);};playbackTimer.current=window.setTimeout(()=>{if(activeUtterance.current===utterance)finish('Audio playback timed out. Tap Replay or return to chat.');},30000);window.speechSynthesis.resume();window.speechSynthesis.speak(utterance);}
  next();
 }
 // A successful authentication sets a one-time welcome marker.
 function welcome(){
  if(shutdown.current)return;
  if(!window.speechSynthesis||!window.SpeechSynthesisUtterance){setNotice('Welcome to Twiggy Genie! Audio is unavailable.');return;}
  stopAudio();setWelcoming(true);setWelcomeFallback(false);
  const utterance=new SpeechSynthesisUtterance('Welcome to Twiggy Genie! I am your personal AI food concierge. What are you craving today?');
  utterance.lang=language;activeUtterance.current=utterance;
  function finish(failed=false){if(activeUtterance.current!==utterance)return;window.clearTimeout(playbackTimer.current);activeUtterance.current=null;setWelcoming(false);setWakeCycle(previous=>previous+1);setWelcomeFallback(failed);if(failed)window.speechSynthesis.cancel();setNotice(failed?'Welcome! Browser blocked audio. Use Play welcome to hear the greeting.':standbyEnabled.current?'Ready. Say Genie whenever you need me.':'Welcome! Enable wake standby to call me by voice.');}
  utterance.onend=()=>finish();utterance.onerror=()=>finish(true);playbackTimer.current=window.setTimeout(()=>finish(true),15000);window.speechSynthesis.resume();window.speechSynthesis.speak(utterance);
 }
 useEffect(()=>{
  const enabled=sessionStorage.getItem('twiggy-voice-opt-in')==='1';standbyEnabled.current=enabled;
  const standbyTimer=window.setTimeout(()=>{if(!shutdown.current)setStandby(enabled);},0);
  if(sessionStorage.getItem('twiggy-welcome-pending')!=='1'||welcomeStarted.current)return()=>window.clearTimeout(standbyTimer);
  const timer=window.setTimeout(()=>{welcomeStarted.current=true;sessionStorage.removeItem('twiggy-welcome-pending');welcome();},100);
  return()=>{window.clearTimeout(timer);window.clearTimeout(standbyTimer);};
 // Initialize only when the authenticated workspace mounts.
 // eslint-disable-next-line react-hooks/exhaustive-deps
 },[]);
 // Only a new completed server reply is eligible for automatic narration.
 useEffect(()=>{if(shutdown.current||!immersive||busy||!reply||replySequence===lastSpokenSequence.current)return;lastSpokenSequence.current=replySequenceRef.current;const timer=window.setTimeout(()=>{setAwaiting(false);speak(reply,confirmation||navigationReply);},0);return()=>window.clearTimeout(timer);
 // The sequence identifies the response; playback must not restart on render.
 // eslint-disable-next-line react-hooks/exhaustive-deps
 },[immersive,busy,reply,replySequence,confirmation,navigationReply]);
 function startListening(automatic=false){
  if(shutdown.current||busy||confirmation||awaiting||speaking||activeUtterance.current||(automatic&&!sessionOpen.current))return;
  if(recognition.current){recognition.current.stop();return;}
  const browser=window as SpeechWindow;const RecognitionConstructor=browser.SpeechRecognition??browser.webkitSpeechRecognition;
  if(!RecognitionConstructor){setNotice('Speech recognition unavailable. Try Chrome or Edge.');return;}
  stopWatcher();stopAudio();window.speechSynthesis?.resume();if(!automatic)silentTurns.current=0;sessionOpen.current=true;setImmersive(true);setTranscript('');lastSpokenSequence.current=replySequenceRef.current;
  const session=new RecognitionConstructor();session.lang=language;session.continuous=false;session.interimResults=false;let finalText='';let failed=false;
  session.onresult=event=>{if(recognition.current!==session)return;finalText=Array.from(event.results).filter(result=>result.isFinal).map(result=>result[0].transcript).join(' ').trim().slice(0,4000);if(finalText)setTranscript(finalText);};
  session.onerror=event=>{failed=event.error!=='no-speech';if(recognition.current===session)setNotice(`Microphone: ${event.error}. Check permissions and try again.`);};
  session.onend=()=>{if(recognition.current!==session)return;recognition.current=null;window.clearTimeout(listeningTimer.current);setListening(false);if(!sessionOpen.current)return;if(failed){closeVoice();return;}if(!finalText){silentTurns.current+=1;if(silentTurns.current>=3){closeVoice();return;}setNotice('Still listening…');setResumeTurn(previous=>previous+1);return;}silentTurns.current=0;if(/^(hey |hi |hello )?genie$/.test(normalize(finalText))){const answer=language==='hi-IN'?'बताइए, क्या खाना चाहेंगे?':'I am here! What are you craving today?';onFinish(finalText,answer);speak(answer,false);return;}if(farewell.has(normalize(finalText))||/^(?:(?:hey )?genie )?(?:that[’']?s all|that is all|thank you|thanks|goodbye|bye)(?: (?:goodbye|bye|genie|thank you|thanks|for now))*$/.test(normalize(finalText))){const answer=language==='hi-IN'?'धन्यवाद! फिर मिलेंगे।':'Thanks for chatting with Genie. See you soon!';onFinish(finalText,answer);speak(answer,true);return;}setAwaiting(true);setNotice('Sending your request…');sendRef.current(finalText);};
  recognition.current=session;try{session.start();listeningTimer.current=window.setTimeout(()=>{if(recognition.current===session)session.stop();},20000);setListening(true);setNotice('Listening…');}catch{recognition.current=null;setListening(false);setNotice('Unable to start microphone. Check browser permissions.');}
 }
 useEffect(()=>{if(shutdown.current||resumeTurn===consumedResume.current||!immersive||busy||confirmation||awaiting||speaking||listening||error)return;const timer=window.setTimeout(()=>{consumedResume.current=resumeTurn;startListening(true);},450);return()=>window.clearTimeout(timer);
 // Resume only after playback or a bounded silence retry, using current render state.
 // eslint-disable-next-line react-hooks/exhaustive-deps
 },[resumeTurn,immersive,busy,confirmation,awaiting,speaking,listening,error]);
 // Standby and interruption recognition never submit ambient speech to commerce.
 useEffect(()=>{
  if(shutdown.current||(!standby&&!immersive)||welcoming||busy||confirmation||(immersive&&(!speaking||!interruptEnabled||exitAfterSpeech.current)))return;
  const Constructor=(window as SpeechWindow).SpeechRecognition??(window as SpeechWindow).webkitSpeechRecognition;
  if(!Constructor)return;
  let disposed=false;let watcher:Recognition|null=null;
  const schedule=(delay:number)=>{window.clearTimeout(watcherTimer.current);watcherTimer.current=window.setTimeout(begin,delay);};
  function begin(){
   if(disposed||shutdown.current||(!standbyEnabled.current&&!immersive)||!Constructor)return;
   if(recognition.current||standbyRecognition.current||(!immersive&&activeUtterance.current)){schedule(250);return;}
   const session=new Constructor();watcher=session;standbyRecognition.current=session;session.lang=language;session.continuous=true;session.interimResults=true;
   let matched=false;let fatal=false;
   session.onstart=()=>{if(!disposed&&!shutdown.current&&standbyRecognition.current===session)micLog(immersive?"Interruption microphone active":"Wake microphone active");};
   session.onresult=event=>{
    if(disposed||shutdown.current||matched||standbyRecognition.current!==session)return;
    const words=normalize(Array.from(event.results).slice(event.resultIndex).map(result=>result[0].transcript).join(' '));
    const trigger=immersive?/^(?:(?:hey|hi|hello) )?(?:genie|gine|jeannie|geni|jenny|geniee) (?:stop|wait|listen|pause)\b/:/^(?:(?:hey|hi|hello) )?(?:genie|gine|jeannie|geni|jenny|geniee)\b/;
    if(!trigger.test(words))return;
    if(!immersive&&words.replace(trigger,'').trim()&&!Array.from(event.results).slice(event.resultIndex).every(result=>result.isFinal))return;
    matched=true;micLog(immersive?"Interruption detected":"Wake word detected");stopWatcher();stopAudio();silentTurns.current=0;setAwaiting(false);
    if(immersive){setNotice('Interrupted. Listening for your request…');setResumeTurn(previous=>previous+1);}
    else {sessionOpen.current=true;setImmersive(true);lastSpokenSequence.current=replySequenceRef.current;const command=words.replace(trigger,'').trim();if(command&&Array.from(event.results).slice(event.resultIndex).every(result=>result.isFinal)){setTranscript(command);setAwaiting(true);sendRef.current(command);}else{setNotice('I am here. Listening…');setResumeTurn(previous=>previous+1);}}
   };
   session.onerror=event=>{if(disposed||shutdown.current||standbyRecognition.current!==session)return;micLog(`Recognition error: ${event.error}`);if(['not-allowed','service-not-allowed'].includes(event.error)){fatal=true;standbyEnabled.current=false;sessionStorage.setItem('twiggy-voice-opt-in','0');setStandby(false);setNotice('Standby microphone unavailable. Enable it again after checking permissions.');}};
   session.onend=()=>{if(standbyRecognition.current===session)standbyRecognition.current=null;if(!disposed&&!shutdown.current&&!matched&&!fatal)schedule(350);};
   try{session.start();micLog(immersive?"Interruption recognition requested":"Wake recognition requested");}catch{standbyRecognition.current=null;micLog("Microphone busy; retrying");schedule(700);}
  }
  schedule(immersive?100:350);
  return()=>{disposed=true;window.clearTimeout(watcherTimer.current);if(watcher&&standbyRecognition.current===watcher)stopWatcher();};
 // Recognition is scoped to this mode; callbacks use the current render.
 // eslint-disable-next-line react-hooks/exhaustive-deps
 },[standby,welcoming,wakeCycle,immersive,speaking,interruptEnabled,confirmation,busy,language,micLog]);
 useEffect(()=>{if(!error||busy||!awaiting)return;const timer=window.setTimeout(()=>{setAwaiting(false);closeVoice();},0);return()=>window.clearTimeout(timer);
 // eslint-disable-next-line react-hooks/exhaustive-deps
 },[error,busy,awaiting]);
 useEffect(()=>{if(!confirmation||!immersive)return;const timer=window.setTimeout(closeVoice,0);return()=>window.clearTimeout(timer);},[confirmation,immersive,closeVoice]);
 const requestFailed=Boolean(error)&&!busy;
 const status=requestFailed?'Request failed':listening?'Listening…':speaking?'Genie is speaking…':busy||awaiting?'Thinking…':confirmation?'Review your confirmation':'Ready for your next wish';
 const state=requestFailed?'idle':listening?'listening':speaking?'speaking':busy||awaiting?'thinking':confirmation?'confirmation':'idle';
 return <div className="voice-controls"><div className="genie-launcher"><button type="button" className="genie-orb-launch" aria-label="Open Genie voice conversation" disabled={busy||confirmation||welcoming||immersive} onClick={()=>{standbyEnabled.current=true;sessionStorage.setItem('twiggy-voice-opt-in','1');setStandby(true);startListening();}}><QuantumOrb state={state}/></button><span>{standby?'Say Genie':'Talk to Genie'}</span>{!standby&&<button type="button" className="genie-settings-toggle" onClick={()=>{standbyEnabled.current=true;sessionStorage.setItem('twiggy-voice-opt-in','1');setStandby(true);}}>Enable hands-free</button>}<button type="button" className="genie-settings-toggle" aria-expanded={settingsOpen} onClick={()=>setSettingsOpen(v=>!v)}>Settings</button></div><div className="genie-settings" hidden={!settingsOpen}><div className="voice-actions"><button ref={launchButton} type="button" disabled={busy||confirmation||welcoming} onClick={()=>{standbyEnabled.current=true;sessionStorage.setItem('twiggy-voice-opt-in','1');setStandby(true);startListening();}}><Mic size={17}/> Start voice conversation</button><select aria-label="Speech recognition language" value={language} onChange={event=>setLanguage(event.target.value)}><option value="en-IN">English / Hinglish</option><option value="hi-IN">Hindi</option></select><button type="button" onClick={()=>{standbyEnabled.current=!standby;sessionStorage.setItem('twiggy-voice-opt-in',standby?'0':'1');setStandby(!standby);if(standby)closeVoice();}}>{standby?"Disable wake standby":"Enable wake standby"}</button><small>{standby?"Microphone standby enabled — say Genie":"Wake standby off"}</small><small role="status">Voice diagnostic: {standby?micStatus:"Off"}</small></div>{welcomeFallback&&<button type="button" onClick={welcome}>Play welcome</button>}<small>{confirmation?'Review and explicitly approve or decline in chat.':'Voice requests send automatically. Browser speech services may process audio remotely.'}</small>{!immersive&&notice&&<small role="status">{notice}</small>}</div>{immersive&&createPortal(<div className="voice-overlay voice-compact genie-assistant-panel" role="dialog" aria-modal={false} aria-label="Genie voice conversation" onKeyDown={event=>{if(event.key==='Escape')closeVoice();}}><button ref={closeButton} type="button" className="voice-close" onClick={closeVoice}><X size={24}/> End voice session</button><div className={`voice-center ${dishes.length?"voice-with-results":""}`}><p className="workspace-kicker">TWIGGY GENIE / AI ASSISTANT</p><QuantumOrb state={state}/><h2>{status}</h2>{transcript&&<p className="voice-transcript">You: {transcript}</p>}{reply&&!busy&&<p className="voice-reply">{reply}</p>}{!compact&&!busy&&!confirmation&&dishes.length>0&&<div className="voice-discovery"><DiscoveryCards dishes={dishes} disabled={busy||listening||speaking||awaiting} onAdd={dish=>{setAwaiting(true);onSend(`Add exactly one dish with ID ${dish.id} to my cart. Do not place an order.`);}}/></div>}{error&&<p role="alert">{error}</p>}<p role="status">{requestFailed?'Reset the request or return to chat.':notice}</p><form className="genie-panel-input" onSubmit={event=>{event.preventDefault();if(!typed.trim()||busy||confirmation||awaiting)return;stopWatcher();stopAudio();const active=recognition.current;recognition.current=null;if(active){active.onend=null;active.onresult=null;active.onerror=null;active.abort();}window.clearTimeout(listeningTimer.current);setListening(false);setTranscript(typed);setAwaiting(true);onSend(typed.trim());setTyped('');}}><input aria-label="Message Genie" placeholder="Ask Genie…" value={typed} onChange={event=>setTyped(event.target.value)} disabled={confirmation}/><button disabled={busy||confirmation||awaiting||!typed.trim()}>Send</button></form><button type="button" onClick={()=>{closeVoice();onOpenChat();}}>Open chat & history</button><div className="voice-actions"><button type="button" disabled={busy||confirmation||speaking||(awaiting&&!error)} onClick={()=>{if(error)setAwaiting(false);else startListening();}}>{listening?<MicOff/>:<Mic/>}{listening?'Finish listening':error&&awaiting?'Reset voice request':'Speak again'}</button><button type="button" disabled={!reply||busy||listening||speaking} onClick={()=>speak(reply,confirmation)}><Volume2 size={18}/> Replay</button><button type="button" onClick={()=>{stopAudio();if(exitAfterSpeech.current)closeVoice();else {setNotice('Playback stopped. Ready to listen.');setResumeTurn(previous=>previous+1);}}}><Square size={16}/> Stop speaking</button></div><label><input type="checkbox" checked={interruptEnabled} onChange={event=>setInterruptEnabled(event.target.checked)}/> Enable voice interruption (headphones recommended)</label><small>Say “Hey Genie stop” while Genie speaks. Then speak your request.</small><small>Say “goodbye” or “that’s all” to return to chat. Orders require explicit approval in chat.</small></div></div>,document.body)}</div>;
}
