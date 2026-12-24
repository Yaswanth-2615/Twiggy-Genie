import {FoodArt} from './food-art';
import {Clock, Flame, Plus, Star} from 'lucide-react';

export type DiscoveryDish = {id:string; name:string; restaurant:string; price:number; rating:number; spice:number; minutes:number; diet:string; allergens:string[]};
function record(value:unknown): Record<string,unknown> | null {
 return value !== null && typeof value === 'object' && !Array.isArray(value) ? value as Record<string,unknown> : null;
}
export function extractDiscoveryDishes(toolName:string,result:unknown):DiscoveryDish[] {
 const envelope=record(result); const data=record(envelope?.data);
 if(envelope?.success!==true || !data) return [];
 const restaurants=toolName==='search_restaurants' && Array.isArray(data.restaurants)?data.restaurants:toolName==='get_menu'?[{name:data.restaurant_name,is_open:data.is_open,matching_dishes:data.menu}]:[];
 const dishes:DiscoveryDish[]=[];
 for(const entry of restaurants){
  const restaurant=record(entry);
  if(!restaurant || restaurant.is_open!==true || typeof restaurant.name!=='string' || !Array.isArray(restaurant.matching_dishes))continue;
  for(const item of restaurant.matching_dishes){
   const dish=record(item);
   if(!dish || typeof dish.id!=='string'||!/^D\d+$/.test(dish.id)||typeof dish.name!=='string'||typeof dish.price!=='number'||!Number.isFinite(dish.price)||dish.price<0||typeof dish.rating!=='number'||typeof dish.spice_level!=='number'||typeof dish.eta_minutes!=='number'||typeof dish.veg_type!=='string'||!Array.isArray(dish.allergens)||!dish.allergens.every(allergen=>typeof allergen==='string'))continue;
   dishes.push({id:dish.id,name:dish.name,restaurant:restaurant.name,price:dish.price,rating:dish.rating,spice:dish.spice_level,minutes:dish.eta_minutes,diet:dish.veg_type,allergens:dish.allergens});
  }
 }
 return Array.from(new Map(dishes.map(dish=>[dish.id,dish])).values());
}
export function DiscoveryCards({dishes,disabled,onAdd}:{dishes:DiscoveryDish[];disabled:boolean;onAdd:(dish:DiscoveryDish)=>void}){
 if(!dishes.length)return null;
 return <section className="discovery-section" aria-label="Catalog matches"><div className="discovery-heading"><strong>Explore the matches</strong><small>{dishes.length} catalog matches · representative food images</small></div><div className="discovery-strip">{dishes.map(dish=><article className="discovery-card" key={dish.id}><FoodArt name={dish.name} identity={dish.id}/><div className="discovery-top"><span className="discovery-diet">{dish.diet}</span><span><Star size={14}/>{dish.rating.toFixed(1)}</span></div><h3>{dish.name}</h3><p>{dish.restaurant}</p><div className="discovery-meta"><span><Flame size={15}/> {dish.spice}/5</span><span><Clock size={15}/> est. {dish.minutes} min</span></div><small>Listed allergens: {dish.allergens.length?dish.allergens.join(', '):'none recorded'}</small><div className="discovery-bottom"><strong>₹{dish.price.toFixed(2)}</strong><button disabled={disabled} onClick={()=>onAdd(dish)} aria-label={`Add ${dish.name} from ${dish.restaurant}`}><Plus size={16}/> Add</button></div></article>)}</div><small>Catalog information only. The server validates cart updates.</small></section>;
}
