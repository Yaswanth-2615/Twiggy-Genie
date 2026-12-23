export type NavigationIntent = 'discovery'|'search'|'cart'|'orders'|'tracking'|'profile'|'chat';
// Only explicit display requests navigate. Never interpret a navigation request as approval.
export function navigationIntent(message:string):NavigationIntent {
 const text=message.toLowerCase().replace(/[.!?,।]/g,' ').replace(/\s+/g,' ').trim();
 if(/^(show (me )?(my |the )?(cart|basket)|cart dikhao|मेरा कार्ट दिखाओ)$/.test(text))return 'cart';
 if(/^(show (me )?(my |the )?(previous orders|past orders|orders|order history)|orders dikhao|मेरे ऑर्डर दिखाओ)$/.test(text))return 'orders';
 if(/^(where is my (latest )?order|track (my |the )?(latest )?order|order kahan hai)$/.test(text))return 'tracking';
 if(/^(change my (delivery )?address|edit (my )?(delivery )?address|delivery settings|address badlo|पता बदलो)$/.test(text))return 'profile';
 if(/^(show (me )?(the )?(dishes|results|options|matches)|dishes dikhao|options dikhao|व्यंजन दिखाओ)$/.test(text))return 'discovery';
 if(/^(show (me )?(more |spicy |vegetarian |jain )?(dishes|options|food)|show (me )?(the |restaurant )?menu|show (me )?the restaurant menu)$/.test(text))return 'search';
 return 'chat';
}
