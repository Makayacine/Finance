"""South African CPI categories for the ISM: the leaves of Stats SA's urban COICOP-2018 tree.

Each leaf is a published index, the finest level at which the workbook's children add up to
their parent. Rentals and owners' equivalent rent use the house / flat / townhouse split;
vehicles use new / used. Codes are the workbook's H03 codes without the 'CPS' prefix.
"""

LEAVES = {
    "01110": "Cereal products", "01120": "Meat", "01130": "Fish and other seafood",
    "01140": "Milk, other dairy products and eggs", "01150": "Oils and fats",
    "01160": "Fruits and nuts", "01170": "Vegetables", "01180": "Sugar, confectionery and desserts",
    "01190": "Other food", "01210": "Hot beverages", "01220": "Cold beverages",
    "02110": "Spirits and liqueurs", "02120": "Wine", "02130": "Beer", "02200": "Tobacco",
    "03100": "Clothing", "03200": "Footwear",
    "04101": "Actual rentals: houses", "04102": "Actual rentals: flats",
    "04103": "Actual rentals: townhouses",
    "04201": "Owners' equivalent rent: houses", "04202": "Owners' equivalent rent: flats",
    "04203": "Owners' equivalent rent: townhouses",
    "04300": "Maintenance and repair of dwellings", "04400": "Water and other municipal services",
    "04500": "Electricity, gas and other fuels",
    "05100": "Furniture and furnishings", "05300": "Household textiles, appliances and equipment",
    "05600": "Routine household maintenance",
    "06100": "Medicines and health products", "06200": "Health services",
    "07101": "New vehicles", "07102": "Used vehicles", "07221": "Fuel",
    "07222": "Vehicle parts, servicing and licences", "07300": "Passenger transport services",
    "07400": "Transport services of goods",
    "08100": "Information and communication equipment",
    "08300": "Information and communication services",
    "09100": "Recreational goods", "09400": "Recreational and cultural services",
    "09500": "Newspapers, books and stationery", "09600": "Package holidays",
    "10100": "Primary and secondary education", "10400": "Tertiary education",
    "11100": "Restaurants", "11200": "Accommodation services",
    "12100": "Insurance", "12200": "Financial services",
    "13100": "Personal care", "13900": "Other services",
}

# Categories Stats SA prices only in fixed months (found from the data: 100% of their price
# changes fall in these months). Everything else is read monthly with month-of-year dummies.
PERIODIC = {
    **{c: [3, 6, 9, 12] for c in ("04101", "04102", "04103", "04201", "04202", "04203")},
    "10100": [3], "10400": [3],
    "13900": [1, 4, 7, 10],
}

FOOD_NAB = {c for c in LEAVES if c.startswith("01")}
ENERGY = {"04500", "07221"}          # electricity, gas and other fuels; fuel
HOUSING = {"04101", "04102", "04103", "04201", "04202", "04203"}

# Goods vs services follows COICOP's type of product, at leaf level. Mixed leaves go to their
# larger part by 2025 basket weight: 04300 (repair materials) and 13100 (toiletries, personal
# effects) to goods; 04400 (refuse, sewerage, rates outweigh water) and 05600 (domestic
# workers are 83% of it) to services. 07222 (parts, lubricants, servicing, licences) is close
# to even and goes to goods because that reproduces Stats SA's goods and services indices more
# closely (mean error over Jan 2025 - Sep 2026: 0.09 index points either way, vs 0.13).
GOODS = (FOOD_NAB | {"02110", "02120", "02130", "02200", "03100", "03200", "04300", "04500",
                     "05100", "05300", "06100", "07101", "07102", "07221", "07222",
                     "08100", "09100", "09500", "13100"})
SERVICES = set(LEAVES) - GOODS

# Administered prices: the leaf set that best rebuilds Stats SA's administered-price index
# (CPS51000) from the 2025 weights, largest gap 0.13 index points over Jan 2025 - Sep 2026: water
# and municipal services, electricity and other energy, fuel, university fees, postal and
# courier. Stats SA defines the index at product level, so this is a leaf-level approximation.
# Postal (07400) only starts in Dec 2024, so it has no momentum reading yet.
ADMINISTERED = {"04400", "04500", "07221", "10400", "07400"}

GROUPS = {
    "headline": set(LEAVES),
    "core": set(LEAVES) - FOOD_NAB - ENERGY,
    "goods": GOODS,
    "services": SERVICES - HOUSING,
    "housing": HOUSING,
    "coregoods": GOODS - FOOD_NAB - ENERGY,
    "administered": ADMINISTERED,
    "market": set(LEAVES) - ADMINISTERED,
}
