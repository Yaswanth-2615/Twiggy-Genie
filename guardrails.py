"""Pure domain rules, independent of the LLM and transport."""
import math

def eligible(dish, restaurant, profile):
    if not restaurant['is_open'] or restaurant['city'] != profile['city']:
        return False
    diet = profile['diet']
    allowed = {'veg': {'veg'}, 'jain': {'veg'}, 'eggetarian': {'veg','egg'}, 'nonveg': {'veg','egg','nonveg'}}
    if dish['veg_type'] not in allowed.get(diet, set()):
        return False
    if diet == 'jain' and not dish['jain_friendly']:
        return False
    def normalize(s):
        s = s.strip().casefold()
        return {'peanuts':'peanut','groundnut':'peanut','groundnuts':'peanut'}.get(s,s)
    return not ({normalize(a) for a in profile['allergens']} & {normalize(a) for a in dish['allergens']})

def eta(dish, restaurant, lat, lng):
    a,b,c,d = map(math.radians, (lat,lng,restaurant['lat'],restaurant['lng']))
    h = math.sin((c-a)/2)**2 + math.cos(a)*math.cos(c)*math.sin((d-b)/2)**2
    km = 6371*2*math.asin(math.sqrt(min(1,h)))
    return dish['prep_minutes'] + math.ceil(km*1.3/20*60)
