export type Diet = 'veg' | 'jain' | 'eggetarian' | 'nonveg';
export type Profile = { user_id: string; city: string; address: string; diet: Diet; allergens: string[]; budget: number; lat: number | null; lng: number | null };
export type Signup = Omit<Profile, 'user_id'> & {name:string; email:string; password:string};
const apiBase = process.env.NEXT_PUBLIC_API_BASE_URL || 'http://127.0.0.1:8000';
const tokenKey = 'twiggy-session';
export function getToken(){return sessionStorage.getItem(tokenKey);}
export function saveToken(token:string){sessionStorage.setItem(tokenKey,token);}
export function clearToken(){sessionStorage.removeItem(tokenKey);sessionStorage.removeItem('twiggy-welcome-pending');sessionStorage.removeItem('twiggy-voice-opt-in');}
export async function requestApi<Result>(path:string, method='GET', body?:unknown, token?:string):Promise<Result>{
 const response = await fetch(`${apiBase}${path}`, {method, headers:{'Content-Type':'application/json', ...(token?{Authorization:`Bearer ${token}`}:{})}, ...(body===undefined?{}:{body:JSON.stringify(body)}), cache:'no-store'});
 const payload = await response.json().catch(()=>null);
 if(!response.ok){throw new Error(typeof payload?.detail==='string'?payload.detail:Array.isArray(payload?.detail)?payload.detail.map((issue:{msg:string})=>issue.msg).join('; '):`Request failed (${response.status})`);}
 return payload as Result;
}
