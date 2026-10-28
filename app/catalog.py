"""DALC-derived catalogue references. Listings are inspiration/inventory candidates, not confirmed suppliers."""
from __future__ import annotations
from dataclasses import dataclass, asdict
import os
import re, unicodedata

BASE = '/static/media' if os.environ.get('TPO_ASSET_MODE','remote') == 'local' else 'https://raw.githubusercontent.com/mansa-s-projects/DALC_OFFICIAL/master/public/images'

VENUE_GROUPS = {
    'restaurants': '1920 Amazonico Amelia Bagatelle Bar_de_Pres Ce_La_Vi Clap CouCou Coya Gal Hakkasan Il_Gattopardo Jumeirah Krasota La_Mar La_Ni_a Ling_Ling Mambaella Nahate Nammos Nazcaa Nobu Opa Ram___Roll Salvaje Sexy_Fish Shanghai_Me Sushi_Samba Tang Tattu Urla Verde Villa_Coconut Woohoo'.split(),
    'nightclubs': 'Avenue Babylon Blume_Lounge Code Epik Iris Litt Ly-La Nyx Ongaku Ora Palm_Jumeirah Paraiso_Rooftop Rasputine Secret_Room Shanghai_Me Socialista Soho_Garden'.split(),
    'beach_clubs': 'African_Queen BCH Baoli CasaBlanca_Beach Casa_Amor Drift_Beach Gallery_7_40 Gigi Gitano Ina Kyma Lucky_Fish Maison_De_La_Plage Maison_Revka Nikki_Beach Ninive_Beach Nobu_by_the_beach Playa Sakhalin Surf Terra_Solis Verde_Beach'.split(),
    'dining_entertainment': 'Adaline Aretha Babylon Billionaire Dream Gatsby Theater'.split(),
}
RESTAURANT_DETAILS={
 'Nobu':('Japanese','Atlantis The Palm','Iconic Japanese-Peruvian cuisine in an intimate setting.'),
 'Sexy_Fish':('Asian','DIFC','An elaborate dining room with contemporary Asian cuisine.'),
 'Krasota':('Immersive dining','DIFC','A theatrical culinary experience with striking visual storytelling.'),
 'Gal':('Mediterranean','Palazzo Versace','Mediterranean dining and striking architecture.'),
 'Hakkasan':('Cantonese','Atlantis The Palm','Sophisticated Cantonese dining at an iconic resort.'),
 'Nazcaa':('Peruvian-Japanese','FIVE Palm Jumeirah','A contemporary Nikkei experience with a dramatic setting.'),
 'Bagatelle':('French Mediterranean','Dubai','An animated evening of French Mediterranean dining.'),
 'Coya':('Peruvian','Dubai','Contemporary Peruvian dining and lively atmosphere.'),
 'Amazonico':('Latin American','DIFC','Tropical-inspired dining in the heart of DIFC.'),
}

SERVICE_GROUPS={
 'hotels': ['Burj Al Arab Jumeirah','Atlantis The Palm','Armani Hotel Dubai','Bulgari Resort Dubai','One&Only The Palm','The Lana Dubai','Park Hyatt Dubai','Raffles Dubai','Four Seasons DIFC','Address Downtown Dubai','The Ritz-Carlton DIFC'],
 'villas': ['Palm Jumeirah Signature Villa','Emirates Hills Private Estate','Jumeirah Islands Modern Villa','Dubai Hills Fairway Villa','Private Southern Coast Villa Sri Lanka','Oceanfront Galle Residence','Private Marrakech Riad'],
 'cars': ['Rolls-Royce Ghost','Range Rover Autobiography','Mercedes-Benz G63','Nissan Sunny','Toyota Yaris','Kia Picanto','Hyundai Accent','Mitsubishi Attrage','Chevrolet Spark','Renault Symbol','Suzuki Ciaz','Toyota Corolla','Honda Civic','Hyundai Elantra','Kia Cerato','Mazda 3','Nissan Altima','VW Jetta','Mercedes C200','BMW 520i','Audi A6','Lexus ES350','Genesis G80','Volvo S90','Mercedes E300','BMW 730Li','Audi A8','Lexus LS500','Lamborghini Huracan','Ferrari F8','McLaren 720S','Porsche 911 Turbo','Tesla Model 3','Tesla Model Y','Tesla Model S','BMW i4','Mercedes EQE','Toyota Land Cruiser','Nissan Patrol'],
 'yachts': ['Blue Yonder','Azimut SP','Volare','Java Sunseeker 64','Caliente','Baia 100 Astro','Fazimut Sky 52','Azimut Sky 62','Azimut 63','Azimut 65','San Lorenzo 82','Astra 76','Babbar II','Babbar','Thunder','Sunseeker 116','Nedship 107','AK Yacht','Sunseeker Manhattan Yacht','Azimut Magellano Yacht','Azimut Magellano','Sanlorenzo Yacht','Princess Yacht','Azimut Amie Yacht','Kona Yacht','Lana','Black Pearl','Tiberias'],
 'jets': ['Cessna Citation M2','Embraer Phenom 300E','Hawker 900XP','Cessna Citation XLS+','Bombardier Challenger 350','Embraer Legacy 650E','Gulfstream G600','Bombardier Global 7500','Gulfstream G700','Airbus ACJ320neo'],
 'desert': ['Private Desert Safari','Evening Desert Safari','Can-Am Maverick R','Polaris RZR Dune Buggy','Yamaha Raptor Quad','Hot Air Balloon Sunrise','Camel & Horse Riding','Sandboarding Adventure'],
 'water': ['Yamaha VX Deluxe Jet Ski','Yamaha JetBlaster','Yamaha GP HO Jet Ski','Yamaha FX SVHO Jet Ski','Jetcar Experience','Scuba Diving','Snorkelling Charter','Luxury Speedboat'],
 'air': ['Dubai Skyline Helicopter Tour','Palm Skydiving Experience','Gyrocopter Flight','Seaplane Scenic Tour','Marina Zipline','Indoor Skydiving'],
 'wellness': ['Royal Hammam Ritual','Luxury Spa Retreat','Sound Healing Session','Private Yoga Session','Wellness Weekend','Private Fitness Coach'],
 'culture': ['Museum of the Future','Louvre Abu Dhabi','Sheikh Zayed Grand Mosque','Old Dubai Private Tour','Alserkal Art Tour','Private City Guide'],
 'events': ['Private Celebration','Corporate Gala','Yacht Event','Wedding Planning','Brand Launch','VIP Hospitality'],
 'business': ['Business Incorporation','Free Zone Setup','Golden Visa Coordination','Residency Administration','Corporate Concierge','Private Client Introductions'],
 'flights': ['Commercial Flights','Business Class Travel','First Class Travel','Multi-city Journeys','Group Air Travel','Flight Concierge'],
 'chauffeurs': ['Airport Transfer','Executive Chauffeur','Full-day Private Driver','VIP Airport Meet & Greet','Family Transfer','Luxury Roadshow'],
}

CATEGORY_LABELS = {
 'restaurants':'Restaurants','nightclubs':'Nightlife','beach_clubs':'Beach Clubs','dining_entertainment':'Dinner & Shows',
 'hotels':'Hotels & Resorts','villas':'Private Villas','cars':'Car Rentals','yachts':'Yachts & Charters','jets':'Private Aviation',
 'desert':'Desert Adventures','water':'Water Sports','air':'Sky Experiences','wellness':'Wellness','culture':'Culture & Discovery',
 'events':'Events','business':'Business & Relocation','flights':'Flights','chauffeurs':'Chauffeur & Transfers'
}
CATEGORY_COPY = {
 'restaurants':'Private tables, unforgettable kitchens, and considered dining.',
 'nightclubs':'Private tables, distinguished venues and after-dark access.',
 'beach_clubs':'The finest addresses for slow afternoons by the water.',
 'dining_entertainment':'Dinner experiences designed to become stories.',
 'hotels':'Find your next remarkable address.',
 'villas':'Time, privacy and space, entirely your own.',
 'cars':'From purposeful arrivals to extraordinary drives.',
 'yachts':'The sea, on your own terms.',
 'jets':'Private aviation with an accountable charter coordinator.',
 'desert':'The landscape beyond the city.',
 'water':'Adventure along the water.',
 'air':'Experience the world from another perspective.',
 'wellness':'A quieter kind of luxury.',
 'culture':'Places worth knowing, experiences worth keeping.',
 'events':'Your occasions, precisely considered.',
 'business':'A private office for your commercial ambitions.',
 'flights':'Every journey should begin beautifully.',
 'chauffeurs':'Every arrival deserves attention.'
}

UNSPLASH = {
 'jets':'https://images.unsplash.com/photo-1540962351504-03099e0a754b?w=1100&q=85',
 'cars':'https://images.unsplash.com/photo-1503376780353-7e6692767b70?w=1100&q=85',
 'yachts':'https://images.unsplash.com/photo-1544551763-46a013bb70d5?w=1100&q=85',
 'villas':'https://images.unsplash.com/photo-1613490493576-7fde63acd811?w=1100&q=85',
 'flights':'https://images.unsplash.com/photo-1436491865332-7a61a109cc05?w=1100&q=85',
 'chauffeurs':'https://images.unsplash.com/photo-1563720223185-11003d516935?w=1100&q=85',
 'business':'https://images.unsplash.com/photo-1486406146926-c627a92ad1ab?w=1100&q=85',
 'air':'https://images.unsplash.com/photo-1530229538613-4a6d59db0248?w=1100&q=85',
 'desert':BASE+'/desert-adventures/Aristodesert/image1.png',
 'water':'https://images.unsplash.com/photo-1500375592092-40eb2168fd21?w=1100&q=85',
 'culture':'https://images.unsplash.com/photo-1518684079-3c830dcef090?w=1100&q=85',
 'events':'https://images.unsplash.com/photo-1511795409834-ef04bbd61622?w=1100&q=85',
 'wellness':'https://images.unsplash.com/photo-1540555700478-4be289fbecef?w=1100&q=85',
}
HOTEL_IMAGES={
'Burj Al Arab Jumeirah':'burj-al-arab.jpg','Atlantis The Palm':'atlantis-the-palm.jpg','Armani Hotel Dubai':'armani-hotel-dubai.jpg',
'Bulgari Resort Dubai':'bvlgari-resort-dubai.jpg','The Lana Dubai':'the-lana-dubai.jpg','Park Hyatt Dubai':'park-hyatt-dubai.jpg',
'Raffles Dubai':'raffles-dubai.jpg','Four Seasons DIFC':'four-seasons-difc.jpg','Address Downtown Dubai':'address-downtown.jpg','The Ritz-Carlton DIFC':'the-ritz-carlton-difc.jpg',
}

def slug(x):
 x=unicodedata.normalize('NFKD',x).encode('ascii','ignore').decode().lower()
 return re.sub(r'[^a-z0-9]+','-',x).strip('-')

def humanize(s):
 replace={'Ce_La_Vi':'CÉ LA VI','La_Ni_a':'La Niña','Ram___Roll':'Ram & Roll','CouCou':'CouCou','Nobu_by_the_beach':'Nobu by the Beach','Gallery_7_40':'Gallery 7/40','BCH':'BCH','Ongaku':'Ongaku'}
 return replace.get(s,s.replace('_',' ').replace('Ly-La','Ly-La'))

@dataclass
class Item:
 id:str; name:str; category:str; label:str; country:str; location:str; image:str; description:str; source:str; status:str='Enquire for availability'; image2:str=''; featured:bool=False
 def dict(self): return asdict(self)

ALL=[]
for category,names in VENUE_GROUPS.items():
 for i,n in enumerate(names):
  label,loc,description=RESTAURANT_DETAILS.get(n, ('Private venue','Dubai','Discover this address and request a privately coordinated reservation.'))
  if category=='nightclubs': label='After dark'; description='Explore private tables, guest lists and bespoke nightlife arrangements.'
  if category=='beach_clubs': label='Beach & pool'; description='Considered beachfront destinations and day-to-evening experiences.'
  if category=='dining_entertainment': label='Dinner & show'; description='An evening curated around exceptional food and entertainment.'
  ALL.append(Item(f'{category}-{slug(n)}',humanize(n),category,label,'Dubai',loc,f'{BASE}/{category}/{n}/image1.jpg',description,'DALC original venue asset',image2=f'{BASE}/{category}/{n}/image2.jpg',featured=n in ['Nobu','Sexy_Fish','Krasota','Gal','Hakkasan','Nazcaa','Nikki_Beach','Ora']))
for category,names in SERVICE_GROUPS.items():
 for n in names:
  country='Dubai'
  if 'Sri Lanka' in n or 'Galle' in n: country='Sri Lanka'
  if 'Marrakech' in n: country='Morocco'
  image=UNSPLASH.get(category,'')
  if category=='hotels': image=BASE+'/hotels/'+HOTEL_IMAGES.get(n,'one-only-royal-mirage.jpg')
  ALL.append(Item(f'{category}-{slug(n)}',n,category,CATEGORY_LABELS[category],country,country,image,CATEGORY_COPY[category],'DALC catalogue reference' if category not in ['business','events','flights','chauffeurs'] else 'Privilege Office proposed service'))
# Country-specific service concepts to validate with local partners before public booking.
REGIONAL_CANDIDATES = {
 'Sri Lanka': {
 'hotels':['Colombo Luxury Hotel','South Coast Boutique Resort','Tea Country Boutique Lodge','Sigiriya Heritage Stay'],
 'villas':['Galle Oceanfront Villa','Bentota Private Pool Residence','Ahangama Surf Villa','Mirissa Cliffside Villa'],
 'cars':['Premium SUV with Driver Sri Lanka','Private Coastal Road Trip'],
 'chauffeurs':['Bandaranaike Airport Meet & Greet','Colombo Executive Chauffeur','Private Island Transfer'],
 'water':['Mirissa Private Whale-Watching Charter','South Coast Surf Experience','Trincomalee Snorkeling'],
 'culture':['Galle Fort Private Guide','Sigiriya Cultural Experience','Kandy Heritage Tour','Tea Estate Private Visit'],
 'wellness':['Ayurvedic Wellness Retreat','Private Yoga by the Sea'],
 'events':['Beachside Private Celebration','Private Chef Villa Dining']},
 'Morocco': {
 'hotels':['Marrakech Private Riad Stay','Atlas Mountains Boutique Retreat'],
 'villas':['Marrakech Garden Villa'],
 'culture':['Marrakech Medina Private Guide','Fes Cultural Discovery','Atlas Mountains Scenic Journey'],
 'desert':['Agafay Private Dinner','Sahara Luxury Camp'],
 'wellness':['Traditional Moroccan Hammam Experience'],
 'chauffeurs':['Marrakech Airport Meet & Greet']}
}
REGIONAL_PHOTOS={
 'Sri Lanka':'https://images.unsplash.com/photo-1544735716-392fe2489ffa?w=1000&q=85',
 'Morocco':'https://images.unsplash.com/photo-1489749798305-4fea3ae63d43?w=1000&q=85',
}
for country, categories in REGIONAL_CANDIDATES.items():
 for category, names in categories.items():
  for name in names:
   if any(x.name==name and x.country==country for x in ALL): continue
   ALL.append(Item(f'{category}-{slug(country)}-{slug(name)}',name,category,CATEGORY_LABELS[category],country,country,REGIONAL_PHOTOS[country],
      'A private, individually quoted experience. Our office will verify suppliers, pricing and suitability before confirming any arrangement.',
      'The Privilege Office proposed destination concept', status='By enquiry / unverified supply'))
BY_ID={s.id:s for s in ALL}
GROUPS=[{'slug':c,'name':v,'description':CATEGORY_COPY[c],'count':sum(1 for x in ALL if x.category==c),'image':next((x.image for x in ALL if x.category==c),UNSPLASH.get(c,''))} for c,v in CATEGORY_LABELS.items()]
HOME_FEATURED=[x for x in ALL if x.featured and x.category=='restaurants'][:4]
