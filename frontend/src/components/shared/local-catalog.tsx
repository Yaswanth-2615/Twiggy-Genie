'use client';
import {useEffect,useState} from 'react';
import {getToken,requestApi,type Profile} from '@/lib/auth';
import {DiscoveryCards,extractDiscoveryDishes} from './discovery-cards';
type Restaurant={id:string;name:string;cuisine:string;rating:number;distance_km:number;eta_minutes:number;matching_dishes:unknown[];is_open:boolean};
export function LocalCatalog({profile,disabled,onAdd}:{profile:Profile;disabled:boolean;onAdd:(id:string)=>void}){
 const [restaurants,setRestaurants]=useState<Restaurant[]>([]);const [status,setStatus]=useState('Loading local restaurants…');const [selected,setSelected]=useState<string|null>(null);
 useEffect(()=>{let active=true;const token=getToken();if(token)requestApi<{restaurants:Restaurant[]}>('/api/restaurants?maximum_results=100','GET',undefined,token).then(result=>{if(active){setRestaurants(result.restaurants);setStatus(result.restaurants.length?'':'No matching open restaurants for this location and dietary profile.');}}).catch(()=>{if(active)setStatus('Unable to load restaurants. Refresh to retry.');});return()=>{active=false;};},[]);
 const dishes=extractDiscoveryDishes('search_restaurants',{success:true,data:{restaurants:selected?restaurants.filter(r=>r.id===selected):restaurants}});
 return <section className="local-catalog"><h2>Restaurants in {profile.city}</h2><p>{profile.lat===null||profile.lng===null?'City-wide results · select GPS location for nearby results':'Within prototype 5 km delivery radius'}</p>{status&&<p role="status">{status}</p>}<div className="local-restaurant-grid">{restaurants.map(r=><button key={r.id} aria-pressed={selected===r.id} onClick={()=>setSelected(old=>old===r.id?null:r.id)}><strong>{r.name}</strong><span>{r.cuisine}</span><span>★ {r.rating.toFixed(1)} · {r.distance_km} km · est. {r.eta_minutes} min</span></button>)}</div>{dishes.length>0&&<><h2>{selected?'Matching dishes from selected restaurant':'Discover local dishes'}</h2><DiscoveryCards dishes={dishes.slice(0,24)} disabled={disabled} onAdd={dish=>onAdd(dish.id)}/></>}</section>;
}
