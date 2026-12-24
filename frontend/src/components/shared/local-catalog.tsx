'use client';
import {useEffect,useState} from 'react';
import {getToken,requestApi,type Profile} from '@/lib/auth';
import {DiscoveryCards,extractDiscoveryDishes,type DiscoveryDish} from './discovery-cards';
import {filterDishes,normalizeBrowseQuery} from './browse-filters';
import {FoodArt} from './food-art';
type Restaurant={id:string;name:string;cuisine:string;rating:number;distance_km:number;eta_minutes:number;matching_dishes:unknown[];is_open:boolean};
export function LocalCatalog({profile,disabled,onAdd,browseQuery}:{profile:Profile;disabled:boolean;onAdd:(id:string)=>void;browseQuery?:string}){
 const [restaurants,setRestaurants]=useState<Restaurant[]>([]);const [status,setStatus]=useState('Loading local restaurants…');const [selected,setSelected]=useState<Restaurant|null>(null);const [menu,setMenu]=useState<DiscoveryDish[]>([]);const [menuStatus,setMenuStatus]=useState('');const [query,setQuery]=useState('');const [allDishes,setAllDishes]=useState<DiscoveryDish[]>([]);const [browseStatus,setBrowseStatus]=useState('Loading matching dishes…');
 useEffect(()=>{let active=true;const token=getToken();if(token)requestApi<{restaurants:Restaurant[]}>('/api/restaurants?maximum_results=100&include_all_dishes=true','GET',undefined,token??undefined).then(result=>{if(active){setRestaurants(result.restaurants);setStatus(result.restaurants.length?'':'No matching open restaurants for this location and dietary profile.');}}).catch(()=>{if(active)setStatus('Unable to load restaurants. Refresh to retry.');});return()=>{active=false;};},[profile.city,profile.lat,profile.lng]);
 useEffect(()=>{
  if(browseQuery===undefined)return;
  let active=true;const token=getToken();if(!token)return;
  const q=normalizeBrowseQuery(browseQuery);
  const params=new URLSearchParams({maximum_results:'100',include_all_dishes:'true',dish_name_only:'true'});
  if(q==='spicy food')params.set('minimum_spice_level','3');
  else if(q==='vegetarian meals')params.set('vegetarian_only','true');
  else if(q==='food under ₹200')params.set('maximum_dish_price','199.99');
  else if(!['quick delivery','top rated dishes','curries','desserts',''].includes(q))params.set('search_query',q==='burgers'?'burger':q);
  async function load(){
   const result=await requestApi<{restaurants:Restaurant[];eligible_restaurants:number;delivery_radius_km:number|null}>(`/api/restaurants?${params.toString()}`,'GET',undefined,token??undefined);
   if(!active)return;
   const matches=extractDiscoveryDishes('search_restaurants',{success:true,data:result});
   setAllDishes(matches);
   setBrowseStatus(matches.length?'':`No matching compatible dishes at your selected location (${result.eligible_restaurants} open restaurants in your city${result.delivery_radius_km===null?'':`, ${result.delivery_radius_km} km radius`}). Try another dish or delivery address.`);
  }
  void load().catch(()=>{if(active){setAllDishes([]);setBrowseStatus('Unable to search the catalog. Refresh to retry.');}});
  return()=>{active=false;};
 },[browseQuery,profile.city,profile.lat,profile.lng,profile.diet,profile.allergens]);
 useEffect(()=>{if(!selected)return;let active=true;const token=getToken();if(token)requestApi<unknown>(`/api/restaurants/${encodeURIComponent(selected.id)}/menu`,'GET',undefined,token??undefined).then(result=>{if(active){const dishes=extractDiscoveryDishes('get_menu',{success:true,data:result});setMenu(dishes);setMenuStatus(dishes.length?'':'No compatible dishes currently available.');}}).catch(()=>{if(active)setMenuStatus('Menu unavailable. Return to restaurants and try again.');});return()=>{active=false;};},[selected]);
 const dishes=extractDiscoveryDishes('search_restaurants',{success:true,data:{restaurants}});
 const homeQuery=normalizeBrowseQuery(query);
 const homeMatches=filterDishes(dishes,homeQuery);
 const homeNames=new Set(homeMatches.map(d=>d.restaurant));
 const homeRestaurants=restaurants.filter(r=>!homeQuery||homeNames.has(r.name)||`${r.name} ${r.cuisine}`.toLowerCase().includes(homeQuery));
 const homeDishes=homeQuery?dishes.filter(d=>homeMatches.some(m=>m.id===d.id)||homeRestaurants.some(r=>r.name===d.restaurant&&`${r.name} ${r.cuisine}`.toLowerCase().includes(homeQuery))):dishes;
 const groups=new Map<string,DiscoveryDish[]>();for(const dish of homeDishes){const key=dish.restaurant;const group=groups.get(key)??[];group.push(dish);groups.set(key,group);}const diverse:DiscoveryDish[]=[];const seen=new Set<string>();const queues=Array.from(groups.values());while(queues.some(q=>q.length)&&diverse.length<24){for(const q of queues){const dish=q.shift();if(!dish)continue;const key=dish.restaurant+":"+dish.name.replace(/\s*\((Regular|Large|Combo|Special)\)$/i,"");if(!seen.has(key)){seen.add(key);diverse.push(dish);}}}
 const filtered=filterDishes(allDishes,browseQuery??'');
 const matchingNames=new Set(filtered.map(d=>d.restaurant));
 const visible=browseQuery===undefined?homeRestaurants:restaurants.filter(r=>(browseQuery===undefined||matchingNames.has(r.name)||(!["spicy food","vegetarian meals","food under ₹200","quick delivery","top rated dishes","biryani","pizza","burgers","dosa","curries","desserts"].includes(normalizeBrowseQuery(browseQuery))&&`${r.name} ${r.cuisine}`.toLowerCase().includes(normalizeBrowseQuery(browseQuery))))&&`${r.name} ${r.cuisine}`.toLowerCase().includes(query.trim().toLowerCase()));
 if(selected)return <section className="local-catalog cinematic-menu"><button className="workspace-outline" onClick={()=>{setSelected(null);setMenu([]);}}>← Back to results</button><div className="cinematic-menu-heading"><FoodArt name={selected.name} identity={selected.id} restaurant/><div><h2>{selected.name}</h2><p>{selected.cuisine} · ★ {selected.rating.toFixed(1)} · est. {selected.eta_minutes} min</p><small>Illustrative menu artwork · not an actual restaurant photograph</small></div></div>{menuStatus&&<p role="status">{menuStatus}</p>}<DiscoveryCards dishes={menu} disabled={disabled} onAdd={dish=>onAdd(dish.id)}/></section>;
 if(browseQuery!==undefined)return <section className="local-catalog"><h2>{browseQuery}</h2><p>City-wide simulated delivery · distance and ETA are estimates</p>{status&&<p role="status">{status}</p>}{browseStatus&&<p role="status">{browseStatus}</p>}{!browseStatus&&!filtered.length&&<p>No compatible dishes match this search. Try another food or filter.</p>}<DiscoveryCards dishes={filtered} disabled={disabled} onAdd={dish=>onAdd(dish.id)}/>{visible.length>0&&<><h2>Matching restaurants</h2><div className="local-restaurant-grid">{visible.map((r,i)=><button key={r.id} disabled={disabled} onClick={()=>{setMenu([]);setMenuStatus('Loading menu…');setSelected(r);}}><FoodArt name={r.name} identity={r.id} restaurant eager={i<2}/><strong>{r.name}</strong><span>{r.cuisine}</span><span>★ {r.rating.toFixed(1)} · {r.distance_km} km</span><span>View menu →</span></button>)}</div></>}</section>;
 return <section className="local-catalog"><div className="cinematic-section-heading"><div><h2>Restaurants in {profile.city}</h2><p>City-wide simulated delivery · distance and ETA are estimates</p></div><input aria-label="Filter local restaurants" placeholder="Filter restaurants or dishes" value={query} onChange={e=>setQuery(e.target.value)}/></div>{status&&<p role="status">{status}</p>}<small className="cinematic-note">Illustrative menu artwork · {visible.length} available restaurants</small><div className="local-restaurant-grid">{visible.map((r,i)=><button key={r.id} disabled={disabled} onClick={()=>{setMenu([]);setMenuStatus('Loading menu…');setSelected(r);}}><FoodArt name={r.name} identity={r.id} restaurant eager={i<3}/><strong>{r.name}</strong><span>{r.cuisine}</span><span>★ {r.rating.toFixed(1)} · {r.distance_km} km · est. {r.eta_minutes} min</span><span className="cinematic-menu-link">View menu →</span></button>)}</div>{!visible.length&&!status&&<p>No restaurants match your filter.</p>}{homeDishes.length>0&&<><h2>Discover local dishes</h2><DiscoveryCards dishes={diverse.slice(0,24)} disabled={disabled} onAdd={dish=>onAdd(dish.id)}/></>}</section>;
}
