import type {DiscoveryDish} from './discovery-cards';
export function normalizeBrowseQuery(query:string){
 const q=query.trim().toLowerCase().replace(/\s+/g,' ');
 if(/^(?:vegetarian|vegeterian|veg)(?: meals)?$/.test(q))return 'vegetarian meals';
 if(/^(?:food )?under\s*(?:₹|rs\.?|inr)?\s*200$/.test(q))return 'food under ₹200';
 return q;
}
export function filterDishes(dishes:DiscoveryDish[],query:string){
 const q=normalizeBrowseQuery(query);
 const matches=dishes.filter(d=>{const n=d.name.toLowerCase();switch(q){
 case 'spicy food':return d.spice>=3;
 case 'vegetarian meals':return d.diet.toLowerCase()==='veg';
 case 'food under ₹200':return d.price<200;
 case 'quick delivery':case 'top rated dishes':case '':return true;
 case 'dosa':return /\bdosa\b/.test(n);
 case 'pizza':return /\bpizzas?\b/.test(n);
 case 'biryani':return /\bbiryani\b/.test(n);
 case 'burgers':return /burger/.test(n);
 case 'curries':return /curry|crab masala|butter chicken|rogan josh|chettinad|dal makhani|kadai paneer|paneer butter masala/.test(n);
 case 'desserts':return /brownie|custard|gulab jamun|rasmalai|chikki|ice cream/.test(n);
 default:return n.includes(q);
 }});
 return matches.sort((a,b)=>q==='quick delivery'?a.minutes-b.minutes:q==='top rated dishes'?b.rating-a.rating:b.rating-a.rating||a.minutes-b.minutes);
}
