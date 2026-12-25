export type NavigationIntent = 'discovery'|'search'|'cart'|'orders'|'tracking'|'profile'|'chat'|'chat-page'|'home'|'back';
// Explicit read-only navigation; never treat a page request as order approval.
export function navigationIntent(message:string):NavigationIntent {
 const text=message.toLowerCase().replace(/[.!?,।]/g,' ').replace(/\s+/g,' ').trim().replace(/^(?:(?:hey|hi|hello) )?(?:genie|gine|jeannie|geni|jenny|geniee|chinni|chini|jeanie|jini|jinny|jeeni|geenie|gini)\b\s*/, '').replace(/^(?:please |can you |could you )+/, '').replace(/\s+please$/, '');
 const open='(?:show(?: me)?|open|display|take me to|back(?: to)?|go(?: back)?(?: to)?|return(?: back)?(?: to)?|view|let me see|navigate to)';
 const match=(target:string)=>new RegExp(`^(?:(?:${open}|to) )?(?:my |the )?${target}$`).test(text);
 if(match('(?:current |shopping )?(?:cart|card|basket|bag)(?: page)?')||/^(cart dikhao|मेरा कार्ट दिखाओ)$/.test(text))return 'cart';
 if(match('(?:previous |past |recent )?(?:orders|order history|order page)(?: page)?')||/^(orders dikhao|मेरे ऑर्डर दिखाओ)$/.test(text))return 'orders';
 if(match('(?:tracking|order tracking)(?: page)?'))return 'orders';
 if(/^(where is my (latest )?order|track (my |the )?(latest )?order|track order [\w-]+|order kahan hai)$/.test(text))return 'tracking';
 if(match('(?:delivery )?(?:profile|account|settings|address)(?: page)?')||/^(change my (delivery )?address|edit (my )?(delivery )?address|delivery settings|address badlo|पता बदलो)$/.test(text))return 'profile';
 if(match('(?:discover dishes|dishes|results|options|matches)(?: page)?')||/^(dishes dikhao|options dikhao|व्यंजन दिखाओ)$/.test(text))return 'discovery';
 if(match('(?:home(?: ?page)?|main page|dashboard)')||/^(?:interaction )?(?:go|return)(?: back)?(?: to)? (?:the )?home(?: ?page)?$/.test(text))return 'home';
 if(match('(?:chat|genie chat|chat history|conversation|conversation history)(?: page)?')||/^return to chat$/.test(text))return 'chat-page';
 if(/^(go back|back|previous page)$/.test(text))return 'back';
 if(/^(find|search(?: for)?|suggest|recommend|show(?: me)?)\b/.test(text)&&/\b(food|dishes|dish|menu|restaurants?|biryani|pizza|dinner|lunch|breakfast|options|meals?)\b/.test(text))return 'search';
 return 'chat';
}
