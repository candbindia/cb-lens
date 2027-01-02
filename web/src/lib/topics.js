// “What they do”: a word such as “textile” becomes the tags and the words in a company's name that mean it.
// Each line: what people type | the tags (sectors and sub-sectors, spelled as in the data) | words in the name.
// In the name, a star stands for any ending: spinn* finds Spinning and Spinners. Without a star, only the word itself and its plural.
import { D } from './store.js'

const LIST = `
textile, cotton, fabric, cloth, weaving, knitting, knitwear, hosiery | Textile Yarn, Apparel Brands | textile, tex, *tex, spinn*, spintex*, yarn, fabric, weav*, knit*, cotton, garment, apparel, clothing, hosier*, sizing, loom, fashion
spinning, yarn, spinning mill | Textile Yarn | spinn*, spintex*, yarn, cotton mill
garment, apparel, clothing, readymade | Apparel Brands | garment, apparel, clothing, knitwear*, hosier*, readymade, fashion
food, food processing, food maker, snack, bakery | Food & Beverage Products, Food Processing, Food Distributors, Food Packaging | food, snack, bake*, bakery, masala, spice, rice, flour, sweets, dairy, milk, sago, edible, pickle, noodle, beverage
rice, rice mill | | rice, modern rice, paddy
dairy, milk | | dairy, milk, dairies, ghee
poultry, egg, chicken | | poultry, egg, hatcher*, broiler, chicken, feed
agriculture, agri, farming, farm, farmer | Crop Farming, Livestock Farming, Services for Crop Farming, Crop Inputs, Crop Trading, Crop Tech, Crop Equipment | agri*, agro*, farm*, seed, organic farm
oil, edible oil | | oil, edible oil
sugar | | sugar
sago, starch | | sago, starch
silk, saree | | silk, saree, sari
tea, coffee, plantation | | tea, coffee, plantation, estate tea
seafood, fish, fishery, aquaculture, shrimp | Aquaculture Farming, Aquaculture Tech | aqua farm, aqua culture, aquaculture, aqua feed, aqua product, sea food, seafood, marine product, fisher*, shrimp
auto, automobile, automotive, vehicle, auto component, car, two wheeler | Auto Components, Auto Retail & Aftersales, Auto Brands, Auto E-Commerce & Content, Electric Vehicles | auto, automobile, automotive, motor, car
electric vehicle, ev | Electric Vehicles | ev, e mobility, electric vehicle
pump, motor pump | | pump
valve | | valve
engineering, machinery, machine, equipment, tool | Industrial Automation Equipment, Construction Equipment and Machinery, Industrial Robotics, Contract Manufacturers | engineering, engineer, machin*, equipment, tool, precision, hydraulic, gear
foundry, casting, forging | | casting, foundr*, forging, forge, alloy casting
steel, iron, iron and steel, tmt | | steel, iron, ispat, tmt
metal, alloy, metal trading | Metals and Alloys | steel, iron, metal, alloy, ispat, aluminium, aluminum, copper, brass
aluminium, aluminum | | aluminium, aluminum
chemical | Diversified Chemicals, Chemical Distributors, Agrochemicals, Paints and Coatings, Dyes Pigments and Inks | chemical, chem, paint, dye, coating
plastic, polymer | Polymers | plastic, polymer, plast, *plast, polypack*
rubber, tyre | | rubber, tyre, tread
printing, print, printer, printing press | Print Services | printer, printing, print, offset, graphics
packaging, package, packing, carton | Packaging Products, Food Packaging, Packaging and Labeling Services, Transport Packaging, Packaging Tech | packag*, packing, carton, corrugat*, polypack*
paper, paper mill, paper board | | paper, paper board, kraft
medical equipment, medical device, surgical | Medical Device Distributors, Traditional Medical Devices, Medical Supplies and Consumables, Diversified Medical Devices | medical device, medical equipment, medical system, surgical*, medi equip*, bio medical, biomedical
pharma, pharmaceutical, medicine, drug | Traditional Pharmaceuticals, Pharmaceutical Distributors, Diversified Pharmaceuticals, Biopharma Outsourcing, Pharmacies | pharma*, drug, medicine, laborator*, remedies
hospital, clinic, nursing home, medical centre, medical center | Hospitals, Hospital Chains, Clinics, Clinic Chains | hospital, clinic, nursing home, medical centre, medical center, eye care, dental care
diagnostic, laboratory, lab, scan centre, scan center | Clinical Laboratories | diagnostic, scan, clinical lab, clinical laboratory, medical lab, medical laboratory
healthcare, health care, health, medical | Hospitals, Hospital Chains, Clinics, Clinic Chains, Clinical Laboratories, Medical Device Distributors, Traditional Medical Devices, Medical Supplies and Consumables | hospital, health*, clinic, medical, medicare, dental, eye care, diagnostic
school, matriculation school, cbse school | K-12 Schools | school, vidyalaya, matriculation
college, engineering college, arts college, university, higher education | Higher Education Institutions | college, university, polytechnic
training, coaching, academy, institute, training centre, training center | Continuing Education Centres, Continued Learning | training, coaching, academy, institut*, skill
education, educational institution, educational | Educational Support Services, Continuing Education Centres, Higher Education Institutions, K-12 Schools, Continued Learning | education*, school, college, academy, institut*, learning, training, edu*
software, it, it services, information technology, tech | IT Services, IT Operations, IT Support Services, Application Development Tools, Software Testing Tools, Enterprise Resource Planning, Digital Transformation Services | software, infotech, softech, it solution, it service, infosystem, computer
construction, contractor, civil, builder, infrastructure | Construction Contractors, Construction Management Services | construction, builder, contractor, infra, infrastructure, infratech
real estate, property, realty, developer, housing, promoter | Real Estate & Infrastructure Developers, Real Estate Brokers | real estate, realt*, propert*, estate, promoter, housing, homes, shelter, developer
building material, cement, brick, tile, concrete | Building Materials | cement, brick, tile, concrete, building material, ready mix
granite, stone, marble | | granite, stone, marble, blue metal
mining, quarry, mineral | Mining Companies | mine, mining, mineral, quarr*
hotel, resort, hospitality | Hotels | hotel, resort, hospitality, residency
restaurant, cafe, catering | Restaurants, Food Service Chains | restaurant, cafe, catering, caterer, biryani, kitchen
travel, tourism, tour | Travel Agencies, Tour Operators, Online Travel | travel, tour, touris*, holiday
logistics, transport, shipping, freight, warehouse, courier | Freight Forwarders, Trucking, Warehousing, Maritime Shipping, Logistics Tech | logistic*, transport*, shipping, freight, cargo, warehous*, courier, roadways, carrier
finance, nbfc, loan, lending | Consumer and SME Loans, Asset Finance, Microfinance, Digital Lending | finance, financ*, leasing, capital, credit, microfinance, fincorp
chit fund, chit | | chit
nidhi | | nidhi, benefit fund
insurance | Insurance Distribution | insurance, assurance
jewellery, jewelry, jewel, gold, silver, diamond, gem | | jewel*, gold, silver, diamond, gem, bullion
leather, footwear, shoe | Footwear Brands | leather, footwear, shoe, tanner*
retail, shop, supermarket, store | Retailers, Retail Chains, Food Retailers | retail, supermarket, super market, mart, store, departmental
wholesale, trading, distributor, trader, dealer | Wholesalers, Food Distributors, Materials Distributors, Chemical Distributors | trading, trader, wholesale*, distributor, agencies, merchant
export, exporter, import | | export, exporter, exim, impex, overseas, import
solar, solar energy, solar power | Solar Energy | solar, sun power
wind, windmill, wind mill, wind energy, wind power | Wind Energy | wind, windmill, wind mill, wind farm
energy, power, renewable, renewable energy | Solar Energy, Wind Energy, Renewable Energy Tech, Hydro Power, Bioenergy, Energy Storage, Non- Renewable Power Generation, Electricity Transmission & Distribution Project Developer | energy, energies, power, solar, wind, renewable
electrical | Electricity Transmission & Distribution Equipment | electrical, switchgear, transformer, cable, electric
electronics, semiconductor | Electronic Components, Semiconductors | electronic, semiconductor, circuit
furniture, interior, home furnishing | Home Furnishing Products, Interior Designers | furniture, interior, furnish*, decor, modular
wood, timber, plywood | | wood, timber, plywood, ply, saw mill
coir, coconut | | coir, coconut, coco, copra
match, fireworks, cracker | | match works, match industries, matches, firework, pyrotech*, cracker
glass, ceramic | | glass, ceramic
beauty, cosmetic, personal care, salon | Beauty & Personal Care Products, Beauty Tech | beauty, cosmetic, herbal, salon, spa
advertising, advertisement, advertiser, ad agency, marketing agency | Marketing Services | advertis*, ads, branding
film, cinema, movie, film production | Film & TV Studios | film, cinema*, movie, pictures, talkies
media, entertainment | Film & TV Studios, Marketing Services, Digital Publishing Platforms | media, film, cinema*, entertainment, studio, advertis*, pictures
consulting, consultancy, consultant | Management Consulting Services, Engineering Consulting | consult*, advisor*
staffing, manpower, hr, recruitment, security service | HR Services, Physical Security Services, Facility Management Services | manpower, staffing, hr, recruit*, placement, security, facility
waste, recycling, water treatment, environment | Waste & Water Management, Water and Wastewater Management Tech, Solid Waste Management Tech | recycl*, waste, enviro*, water treatment, scrap
water, drinking water | Waste & Water Management, Water and Wastewater Management Tech | water, aqua mineral
drone, aerospace, defence, defense | Drones, Aerospace Tech | drone, aero*, aviation, defence, defense
telecom | Telecom Operators, Telecom Infrastructure, Telecom Infrastructure Tech | telecom*, tele, broadband, cable network`

const parts = s => s.split(',').map(x => x.trim()).filter(Boolean)
// one form for one and many: mills and mill, dairies and dairy
export const stem = w => w.length > 4 && w.endsWith('ies') ? w.slice(0, -3) + 'y' : w.length > 4 && /(sh|ch|x|ss)es$/.test(w) ? w.slice(0, -2) : w.length > 3 && w.endsWith('s') && !w.endsWith('ss') ? w.slice(0, -1) : w
export const key = t => t.toLowerCase().split(/[^a-z0-9]+/).filter(Boolean).map(stem).join(' ')
export const TOPICS = new Map()
for (const line of LIST.trim().split('\n')) {
  const [ask, tags, words] = line.split('|'), t = { name: parts(ask)[0], tags: parts(tags), words: parts(words) }
  for (const a of parts(ask)) if (!TOPICS.has(key(a))) TOPICS.set(key(a), t)
}

const all = () => [...new Set([...D.sectors.d, ...D.subsectors.d])].filter(Boolean)
// what one word stands for. A word that is not in the list above is looked for as it is, in tags and names.
function one(text) {
  const k = key(text), t = TOPICS.get(k)
  if (t) return t
  if (k.length < 3) return { tags: [], words: [] }
  const w = k.split(' '), tags = all().filter(x => { const have = key(x).split(' '); return w.every(a => have.includes(a)) })
  return { tags, words: [w.join(' ')] }
}
export function expand(text) {
  const have = all(), out = { tags: [], words: [] }
  for (const p of text.split(/,| or | and /i).map(x => x.trim()).filter(Boolean)) {
    const o = one(p)
    for (const t of o.tags) if (have.includes(t) && !out.tags.includes(t)) out.tags.push(t)
    for (const w of o.words) if (!out.words.includes(w)) out.words.push(w)
  }
  return out
}
export const say = w => w.replaceAll('*', '…')

const esc = s => s.replace(/[.+?^${}()|[\]\\]/g, '\\$&')
const shape = w => esc(w).replace(/ /g, '[^a-z0-9]+').replace(/\*/g, '[a-z]*') + (w.endsWith('*') ? '' : w.endsWith('y') ? '' : '(?:e?s)?')
const finder = words => words.length ? new RegExp(`(?<![a-z0-9])(?:${words.map(shape).join('|')})(?![a-z])`, 'i') : null

// 1: a tag says so, 2: only the name does. Kept until the words, the unticked ones or the companies change.
let kept = null
export function hits(text, skip = []) {
  if (key(text).length < 3 && !TOPICS.has(key(text))) return null
  const id = [text, ...skip, D.dataset, D.version, D.n].join('|')
  if (kept?.id === id) return kept
  const e = expand(text), tags = e.tags.filter(t => !skip.includes('t:' + t)), re = finder(e.words.filter(w => !skip.includes('w:' + w))), at = new Uint8Array(D.n)
  for (const col of ['sectors', 'subsectors']) {
    const yes = new Uint8Array(D[col].d.length); D[col].d.forEach((v, j) => { if (tags.includes(v)) yes[j] = 1 })
    for (let i = 0; i < D.n; i++) if (!at[i]) for (const c of D[col].i[i]) if (yes[c]) { at[i] = 1; break }
  }
  if (re) for (let i = 0; i < D.n; i++) if (!at[i] && re.test(D.name[i])) at[i] = 2
  return kept = { id, at, re }
}
// the word in the name that found this company, or nothing when a tag did
export function byName(text, skip, i) { const h = hits(text, skip); return h?.at[i] === 2 ? D.name[i].match(h.re)[0] : '' }
