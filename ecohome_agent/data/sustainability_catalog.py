"""Household sustainability knowledge catalog (strictly synthetic educational data).

Covers all five target household domains:
1. Electronics (e-waste, standby power, lifespan extension)
2. Batteries & Cells (alkaline AA/AAA, rechargeable NiMH, lithium-ion, button cells)
3. Glass (bottles, food jars, broken glass safety)
4. Light Bulbs (incandescent, halogen, CFL fluorescent mercury lamps, LED)
5. Organic Waste (food scraps composting, coffee grounds, used cooking oil)

Emission factors are illustrative educational averages expressed in kg CO2e/year
per unit (or per kg/week for organic waste) to help families compare habits clearly.
"""

from __future__ import annotations

from dataclasses import dataclass

from ecohome_agent.schemas.models import HazardLevel, MaterialCategory


@dataclass(frozen=True)
class CatalogItemSpec:
    """Lifecycle carbon and safety profile for a household item subtype."""

    item_type: str
    category: MaterialCategory
    display_name_en: str
    display_name_pt: str
    default_unit: str
    annual_co2_kg_per_unit: float
    improved_co2_kg_per_unit: float
    hazard_level: HazardLevel
    requires_adult_supervision: bool
    recommended_alternative: str
    dropoff_channel_type: str
    never_do: tuple[str, ...]
    reuse_tips: tuple[str, ...]
    safe_disposal_steps: tuple[str, ...]
    child_safety_note: str
    senior_accessibility_note: str
    search_keywords: tuple[str, ...]


CATALOG_ITEMS: dict[str, CatalogItemSpec] = {
    # ------------------------------------------------------------------
    # 1. ELECTRONICS
    # ------------------------------------------------------------------
    "smartphone": CatalogItemSpec(
        item_type="smartphone",
        category=MaterialCategory.ELECTRONICS,
        display_name_en="Smartphone",
        display_name_pt="Smartphone / Celular",
        default_unit="units",
        annual_co2_kg_per_unit=24.0,
        improved_co2_kg_per_unit=14.0,
        hazard_level=HazardLevel.MODERATE,
        requires_adult_supervision=False,
        recommended_alternative="Keep smartphone 1-2 extra years via battery replacement + smart charging (80% cap)",
        dropoff_channel_type="Authorized e-waste drop-off point, electronics retailer take-back, or manufacturer recycling bin",
        never_do=(
            "Never throw smartphones or old phones into regular household trash.",
            "Never puncture or incinerate a phone with a swollen battery.",
        ),
        reuse_tips=(
            "Replace a worn battery instead of replacing the entire phone — extends device life by 2+ years.",
            "Repurpose working older phones as a home music player, baby monitor, or e-reader.",
            "Unplug chargers when not in use and enable battery-care / dark mode.",
        ),
        safe_disposal_steps=(
            "Back up photos and contacts, then sign out of accounts and perform a factory reset.",
            "Remove SIM and SD cards.",
            "Store in a cool, dry box until taking it to an e-waste recycling drop-off point or donation center.",
        ),
        child_safety_note="Ask an adult before opening any device or recycling an old phone — it has a lithium battery inside!",
        senior_accessibility_note="Write down your cloud backup checklist before resetting; many phone stores help wipe and recycle old phones for free.",
        search_keywords=("phone", "celular", "smartphone", "mobile", "iphone", "android", "eletronico"),
    ),
    "laptop_computer": CatalogItemSpec(
        item_type="laptop_computer",
        category=MaterialCategory.ELECTRONICS,
        display_name_en="Laptop / Computer",
        display_name_pt="Notebook / Computador",
        default_unit="units",
        annual_co2_kg_per_unit=85.0,
        improved_co2_kg_per_unit=48.0,
        hazard_level=HazardLevel.MODERATE,
        requires_adult_supervision=True,
        recommended_alternative="Extend lifespan to 6+ years (SSD/RAM upgrade), enable sleep mode after 10 min, unplug peripherals on power strip",
        dropoff_channel_type="Certified e-waste recycler, school/NGO refurbishment program, or municipal e-waste collection point",
        never_do=(
            "Never dispose of laptops, monitors, or circuit boards in regular municipal trash.",
            "Never leave desktop/monitors running 24/7 when idle.",
        ),
        reuse_tips=(
            "Upgrading RAM or installing an SSD revives slow computers at a fraction of new manufacturing CO2.",
            "Use a switchable power strip to cut phantom standby energy overnight.",
            "Donate functional older laptops to community centers or students after wiping data.",
        ),
        safe_disposal_steps=(
            "Back up personal files and run a secure disk wipe / factory reset.",
            "Bundle the matching power adapter together so refurbishers can reuse it.",
            "Deliver to a certified e-waste drop-off bin or community refurbishment NGO.",
        ),
        child_safety_note="Always ask an adult to help unplug power strips or handle broken screens and computer batteries.",
        senior_accessibility_note="Ask a family member or trusted technician to back up files before donating; many municipalities offer doorstep e-waste pickup.",
        search_keywords=("laptop", "notebook", "computer", "pc", "computador", "desktop", "monitor", "eletronico"),
    ),
    "chargers_and_cables": CatalogItemSpec(
        item_type="chargers_and_cables",
        category=MaterialCategory.ELECTRONICS,
        display_name_en="Chargers, Cables & Small Electronics",
        display_name_pt="Carregadores, Cabos e Pequenos Eletrônicos",
        default_unit="units",
        annual_co2_kg_per_unit=4.5,
        improved_co2_kg_per_unit=1.5,
        hazard_level=HazardLevel.LOW,
        requires_adult_supervision=False,
        recommended_alternative="Standardize on durable shared USB-C chargers and unplug idle adapters from wall sockets",
        dropoff_channel_type="Electronics store recycling bin or municipal e-waste collection point (copper & plastic recovery)",
        never_do=(
            "Never use frayed, exposed, or overheating power cables (fire/shock hazard).",
            "Never toss copper cables into regular landfill trash when e-waste bins exist.",
        ),
        reuse_tips=(
            "Label working cables with masking tape so you do not buy duplicates.",
            "Share one multi-port USB-C charger across phone, tablet, and headphones.",
            "Coil cables loosely (avoid tight bends) to double cable lifespan.",
        ),
        safe_disposal_steps=(
            "Sort working spares (keep/donate) from broken cables.",
            "Tie broken cables neatly with twine or a paper band.",
            "Drop off in an electronics recycling bin so copper and metals are recovered.",
        ),
        child_safety_note="Never pull a charger by the cord — hold the plastic plug, and tell an adult immediately if a wire looks torn.",
        senior_accessibility_note="Use brightly colored tape labels on cords so you can easily tell which charger belongs to each device without unplugging the wrong one.",
        search_keywords=("charger", "cable", "carregador", "cabo", "fio", "usb", "fone", "headphones", "router"),
    ),
    "standby_appliance": CatalogItemSpec(
        item_type="standby_appliance",
        category=MaterialCategory.ELECTRONICS,
        display_name_en="TV / Home Appliance on Standby",
        display_name_pt="TV / Eletrodoméstico em Standby",
        default_unit="units",
        annual_co2_kg_per_unit=42.0,
        improved_co2_kg_per_unit=18.0,
        hazard_level=HazardLevel.MODERATE,
        requires_adult_supervision=True,
        recommended_alternative="Use smart power strip to eliminate vampire standby load + repair before replacing",
        dropoff_channel_type="Appliance retailer reverse-logistics program or municipal bulky e-waste collection",
        never_do=(
            "Never abandon old TVs, microwaves, or refrigerators on sidewalks or regular trash.",
            "Never open CRT monitors or microwave capacitors (high-voltage shock hazard).",
        ),
        reuse_tips=(
            "Group TV, set-top box, and game console on one switchable power strip to kill overnight phantom load.",
            "Clean refrigerator coils and door seals once a year to cut energy consumption by 10-15%.",
            "Check local repair shops before replacing small appliances.",
        ),
        safe_disposal_steps=(
            "Unplug the appliance and secure the power cord.",
            "Check manufacturer or retailer reverse-logistics haul-away when upgrading.",
            "Schedule municipal bulky e-waste collection for heavy appliances (do not lift alone).",
        ),
        child_safety_note="You can help turn off the TV power strip at night (with an adult showing you which switch is safe!).",
        senior_accessibility_note="Place switchable power strips at waist height rather than behind heavy furniture, and always use pickup services for heavy appliances.",
        search_keywords=("tv", "television", "televisao", "appliance", "eletrodomestico", "microondas", "geladeira", "standby"),
    ),
    # ------------------------------------------------------------------
    # 2. BATTERIES & CELLS (PILHAS E BATERIAS)
    # ------------------------------------------------------------------
    "alkaline_aa_aaa": CatalogItemSpec(
        item_type="alkaline_aa_aaa",
        category=MaterialCategory.BATTERIES,
        display_name_en="Single-Use Alkaline Batteries (AA/AAA)",
        display_name_pt="Pilhas Comuns Alcalinas (AA/AAA)",
        default_unit="units",
        annual_co2_kg_per_unit=0.35,
        improved_co2_kg_per_unit=0.05,
        hazard_level=HazardLevel.HIGH,
        requires_adult_supervision=True,
        recommended_alternative="Switch to NiMH rechargeable AA/AAA batteries (replaces up to 500 single-use cells)",
        dropoff_channel_type="Supermarket, pharmacy, bank, or municipal battery collection bin (papa-pilhas)",
        never_do=(
            "Never throw batteries/cells into regular household trash (leaches heavy metals into soil and groundwater).",
            "Never mix old and new batteries in the same device, and never try to recharge non-rechargeable alkaline cells.",
        ),
        reuse_tips=(
            "Replace AA/AAA batteries in remote controls, toys, and flashlights with NiMH rechargeables.",
            "Test 'dead' toy batteries in low-drain devices like wall clocks before recycling them.",
            "Store a small dedicated dry jar labeled 'Used Batteries' away from children and heat.",
        ),
        safe_disposal_steps=(
            "Inspect cells for white/crusty leakage (if leaking, wear gloves and seal inside a small bag).",
            "Place a strip of tape over terminals if mixing different battery types.",
            "Keep in a dry, non-metal container until dropping them at a battery collection bin (papa-pilhas).",
        ),
        child_safety_note="Ask an adult to swap batteries and NEVER touch a battery that has white crusty powder leaking out!",
        senior_accessibility_note="Keep one clearly labeled plastic jar near your front door so you can take used batteries along on your next pharmacy or supermarket trip.",
        search_keywords=("pilha", "pilhas", "aa", "aaa", "alkaline", "alcalina", "battery", "bateria", "controle"),
    ),
    "lithium_ion_battery": CatalogItemSpec(
        item_type="lithium_ion_battery",
        category=MaterialCategory.BATTERIES,
        display_name_en="Lithium-Ion Battery / Power Bank",
        display_name_pt="Bateria de Íon-Lítio / Power Bank",
        default_unit="units",
        annual_co2_kg_per_unit=6.5,
        improved_co2_kg_per_unit=2.2,
        hazard_level=HazardLevel.CRITICAL,
        requires_adult_supervision=True,
        recommended_alternative="Keep charge between 20%-80%, avoid extreme heat, and recycle through hazardous battery drop-off",
        dropoff_channel_type="Hazardous battery collection point or certified electronics recycling depot (NEVER curbside recycling)",
        never_do=(
            "CRITICAL: Never throw lithium-ion batteries into regular trash or curbside recycling bins — garbage truck compaction causes fires!",
            "Never puncture, crush, expose to heat, or continue charging a swollen/bloated battery.",
        ),
        reuse_tips=(
            "Avoid leaving power banks or devices in hot cars or direct sunlight.",
            "Keeping charge between 20% and 80% roughly doubles lithium battery cycle life.",
        ),
        safe_disposal_steps=(
            "Cover exposed metal terminals with electrical or clear packing tape to prevent short circuits.",
            "Place each lithium battery in its own small bag or non-conductive container.",
            "If swollen or damaged, place it in a cool, fire-safe spot (like a metal/ceramic container with sand) outdoors/ventilated and take promptly to a hazardous e-waste depot.",
        ),
        child_safety_note="STOP AND CALL AN ADULT! Lithium batteries can get very hot or catch fire if damaged or squeezed.",
        senior_accessibility_note="Never try to pry out a swollen battery yourself. Place the whole device in a dry box away from heat and bring it to an electronics store recycling desk.",
        search_keywords=("lithium", "litio", "powerbank", "power_bank", "bateria", "swollen", "inchada", "recarregavel"),
    ),
    "button_coin_battery": CatalogItemSpec(
        item_type="button_coin_battery",
        category=MaterialCategory.BATTERIES,
        display_name_en="Button / Coin Cell Battery (CR2032, Watch/Hearing Aid)",
        display_name_pt="Bateria Botão / Moeda (Relógio, Controle, Aparelho Auditivo)",
        default_unit="units",
        annual_co2_kg_per_unit=0.45,
        improved_co2_kg_per_unit=0.15,
        hazard_level=HazardLevel.CRITICAL,
        requires_adult_supervision=True,
        recommended_alternative="Store safely out of reach of small children/pets, tape both sides before recycling at pharmacy/watch shop",
        dropoff_channel_type="Pharmacy, optical/watch shop, hearing-aid clinic, or hazardous battery bin",
        never_do=(
            "CRITICAL: Never leave loose button batteries on tables — severe ingestion hazard for young children and pets!",
            "Never toss button cells into regular trash (often contain lithium, silver oxide, or trace metals).",
        ),
        reuse_tips=(
            "Choose devices with rechargeable batteries or solar-powered watches/calculators when replacing.",
            "Buy only the pack size you need so spares do not expire in drawers.",
        ),
        safe_disposal_steps=(
            "Immediately sandwich used button cells between two pieces of clear tape (prevents short circuits and accidental swallowing).",
            "Store in a child-proof bottle or high shelf until drop-off.",
            "Deliver to a pharmacy, watch repair shop, or battery collection bin.",
        ),
        child_safety_note="Button batteries look like shiny coins or candy, but they are VERY dangerous — always hand them straight to an adult!",
        senior_accessibility_note="If you use hearing-aid or kitchen-scale button batteries, keep a strip of clear tape next to your spare pack so you can tape used cells immediately.",
        search_keywords=("button", "coin", "botao", "moeda", "cr2032", "relogio", "watch", "auditivo"),
    ),
    # ------------------------------------------------------------------
    # 3. GLASS (VIDROS)
    # ------------------------------------------------------------------
    "glass_containers": CatalogItemSpec(
        item_type="glass_containers",
        category=MaterialCategory.GLASS,
        display_name_en="Glass Bottles & Food Jars",
        display_name_pt="Garrafas e Potes de Vidro",
        default_unit="units",
        annual_co2_kg_per_unit=0.48,
        improved_co2_kg_per_unit=0.12,
        hazard_level=HazardLevel.LOW,
        requires_adult_supervision=False,
        recommended_alternative="Reuse food jars for pantry storage/leftovers, buy returnable bottles, and recycle clean glass (100% infinitely recyclable)",
        dropoff_channel_type="Curbside glass recycling bin, neighborhood eco-point (PEV), or returnable bottle deposit station",
        never_do=(
            "Never mix mirrors, tempered ovenware (Pyrex), crystal, or ceramic dishes into glass bottle recycling (different melting points contaminate the batch!).",
            "Never throw intact glass bottles into landfill trash when recycling or reuse is possible.",
        ),
        reuse_tips=(
            "Wash and reuse jam, sauce, and olive jars to store grains, spices, homemade sauces, or cold drinks.",
            "Prefer returnable glass bottles — reusing a bottle saves far more CO2 than melting and remaking it.",
            "Remove plastic/metal lids (recycle lids separately in metal/plastic bins) and rinse lightly with leftover dishwater.",
        ),
        safe_disposal_steps=(
            "Empty contents and give a quick rinse using minimal water.",
            "Separate metal or plastic caps into their respective recycling streams.",
            "Place whole bottles and jars gently in the glass recycling bin or neighborhood eco-point.",
        ),
        child_safety_note="Jars make awesome pencil holders or mini-terrariums! Hold glass with both dry hands so it doesn't slip.",
        senior_accessibility_note="Reuse lightweight smaller jars for spices and dry goods; carry only a few glass bottles per bag to avoid heavy lifting.",
        search_keywords=("glass", "vidro", "garrafa", "pote", "jar", "bottle", "conserva"),
    ),
    "broken_glass_and_mirrors": CatalogItemSpec(
        item_type="broken_glass_and_mirrors",
        category=MaterialCategory.GLASS,
        display_name_en="Broken Glass, Mirrors & Tempered Glassware",
        display_name_pt="Vidro Quebrado, Espelhos e Travessas Temperadas",
        default_unit="units",
        annual_co2_kg_per_unit=0.60,
        improved_co2_kg_per_unit=0.25,
        hazard_level=HazardLevel.HIGH,
        requires_adult_supervision=True,
        recommended_alternative="Safely wrap shards in rigid cardboard or cut PET bottle to protect waste workers; separate mirrors/Pyrex from bottle recycling",
        dropoff_channel_type="Clearly labeled rigid safety box for municipal collection (check local eco-point rules for non-recyclable flat/mirror glass)",
        never_do=(
            "CRITICAL: Never place loose glass shards inside a thin plastic trash bag — this causes severe injuries to sanitation and recycling workers!",
            "Never sweep tiny splinters with bare hands.",
        ),
        reuse_tips=(
            "Prevent breakage by using silicone sleeves or non-slip placemats for everyday glassware.",
            "Chipped ceramic mugs can be reused as plant pots or desk organizers instead of discarded.",
        ),
        safe_disposal_steps=(
            "Wear closed-toe shoes and protective gloves; sweep large pieces with broom and dustpan, then pick up micro-slivers using damp paper towel.",
            "Place shards inside a sturdy cardboard box, milk carton, or cut-and-taped PET bottle.",
            "Tape the package shut firmly and write 'CAUTION: BROKEN GLASS / CUIDADO: VIDRO QUEBRADO' in bold letters on all sides.",
        ),
        child_safety_note="STOP! Step back slowly (keep shoes on) and call an adult immediately — never try to pick up broken glass yourself.",
        senior_accessibility_note="Take your time, sit or steady yourself before sweeping, wear sturdy shoes, and use a thick milk carton or cardboard box so no shard can poke through.",
        search_keywords=("broken", "quebrado", "caco", "espelho", "mirror", "pyrex", "temperado", "vidro_quebrado"),
    ),
    # ------------------------------------------------------------------
    # 4. LIGHT BULBS (LÂMPADAS)
    # ------------------------------------------------------------------
    "incandescent_bulb": CatalogItemSpec(
        item_type="incandescent_bulb",
        category=MaterialCategory.LIGHT_BULBS,
        display_name_en="Incandescent / Halogen Light Bulb (60W)",
        display_name_pt="Lâmpada Incandescente / Halógena (60W)",
        default_unit="units",
        annual_co2_kg_per_unit=26.0,
        improved_co2_kg_per_unit=3.9,
        hazard_level=HazardLevel.MODERATE,
        requires_adult_supervision=True,
        recommended_alternative="Replace immediately with an 8-9W LED bulb (cuts lighting energy & CO2 by ~85% and lasts 15x longer)",
        dropoff_channel_type="Protected packaging in municipal non-recyclable waste (or local bulb specialty bin; do not mix with bottle glass)",
        never_do=(
            "Never put burnt-out incandescent bulbs in regular bottle-glass recycling (filament metals & bulb glass contaminate recycling).",
            "Never touch a hot halogen or incandescent bulb right after switching it off.",
        ),
        reuse_tips=(
            "Replacing just 5 high-use incandescent bulbs with LEDs immediately cuts lighting electricity by over 80%.",
            "Maximize natural daylight and turn off lights when leaving a room for more than 5 minutes.",
        ),
        safe_disposal_steps=(
            "Turn off the switch and wait at least 15 minutes for the bulb to cool completely.",
            "Wrap the burnt-out bulb in newspaper or the new LED bulb's cardboard box so it will not shatter.",
            "Dispose of according to municipal guidelines (outside bottle glass recycling).",
        ),
        child_safety_note="Never climb on chairs or unscrew light bulbs yourself — ask an adult to do the LED swap while you track the CO2 saved!",
        senior_accessibility_note="Avoid climbing unstable stools or ladders to change ceiling bulbs; ask a family member or handyperson to swap them all to long-life LEDs in one visit.",
        search_keywords=("incandescent", "incandescente", "halogen", "halogena", "lampada", "bulb", "luz"),
    ),
    "cfl_fluorescent_bulb": CatalogItemSpec(
        item_type="cfl_fluorescent_bulb",
        category=MaterialCategory.LIGHT_BULBS,
        display_name_en="Fluorescent / CFL Light Bulb (Contains Mercury)",
        display_name_pt="Lâmpada Fluorescente / Compacta (Contém Mercúrio)",
        default_unit="units",
        annual_co2_kg_per_unit=7.2,
        improved_co2_kg_per_unit=3.9,
        hazard_level=HazardLevel.CRITICAL,
        requires_adult_supervision=True,
        recommended_alternative="When it burns out, replace with mercury-free LED and drop off the CFL intact at a reverse-logistics bulb bin",
        dropoff_channel_type="Hardware store, supermarket, or authorized lamp reverse-logistics collection bin (e.g., Reciclus / municipal hazardous waste)",
        never_do=(
            "CRITICAL: Never throw fluorescent or CFL bulbs into regular household trash — they contain toxic mercury vapor!",
            "Never vacuum a broken fluorescent bulb (vacuuming spreads mercury vapor into the air).",
        ),
        reuse_tips=(
            "Keep working CFLs until end of life (switching too early wastes embodied energy), then upgrade to mercury-free LEDs.",
            "Store intact burnt-out CFLs in the cardboard sleeve from your replacement LED bulb.",
        ),
        safe_disposal_steps=(
            "Handle gently by the plastic base (not the glass tube) after turning off power and letting it cool.",
            "Slide the intact bulb into a rigid cardboard sleeve or original box so it cannot break.",
            "If a fluorescent bulb breaks: leave and ventilate the room for 15 minutes, turn off AC/fans, scoop pieces with stiff cardboard (no vacuum!), seal in a double bag or glass jar with lid, and label as hazardous mercury waste.",
            "Drop off at a hardware store or supermarket lamp recycling bin.",
        ),
        child_safety_note="STOP AND CALL AN ADULT! Fluorescent bulbs contain mercury inside — never touch or play with them, especially if one breaks.",
        senior_accessibility_note="Keep burnt-out fluorescent bulbs inside the new LED bulb box and bring them to a hardware store or large supermarket collection bin; never climb to change high tubes alone.",
        search_keywords=("cfl", "fluorescent", "fluorescente", "mercurio", "mercury", "tubular", "lampada"),
    ),
    "led_bulb": CatalogItemSpec(
        item_type="led_bulb",
        category=MaterialCategory.LIGHT_BULBS,
        display_name_en="LED Light Bulb (8-10W)",
        display_name_pt="Lâmpada de LED (8-10W)",
        default_unit="units",
        annual_co2_kg_per_unit=3.9,
        improved_co2_kg_per_unit=2.8,
        hazard_level=HazardLevel.MODERATE,
        requires_adult_supervision=False,
        recommended_alternative="Keep using LEDs (already best-in-class!), add motion/daylight habits, and recycle burnt-out LEDs as e-waste",
        dropoff_channel_type="Lamp recycling bin or electronics e-waste drop-off point (contains recyclable LED driver electronics)",
        never_do=(
            "Never place burnt-out LED bulbs in bottle-glass recycling — they contain small electronic circuit boards.",
        ),
        reuse_tips=(
            "Great choice! LEDs have no mercury and use ~85% less energy than incandescent bulbs.",
            "Use warm-white dimmable or lower-wattage LEDs in lamps where full brightness isn't needed.",
        ),
        safe_disposal_steps=(
            "Wait until the bulb cools and unscrew gently.",
            "Collect burnt-out LEDs with small e-waste or take them to a supermarket/hardware store lamp bin.",
        ),
        child_safety_note="Awesome eco-choice! You can be the 'Light Captain' at home and switch off LEDs whenever a room is empty.",
        senior_accessibility_note="LED bulbs last 10+ years, meaning far fewer bulb changes and safer home maintenance; drop old ones in the same store lamp bin as fluorescents.",
        search_keywords=("led", "lampada_led", "bulb", "lampada", "eficiente"),
    ),
    # ------------------------------------------------------------------
    # 5. ORGANIC WASTE (LIXO ORGÂNICO)
    # ------------------------------------------------------------------
    "food_scraps_weekly_kg": CatalogItemSpec(
        item_type="food_scraps_weekly_kg",
        category=MaterialCategory.ORGANIC_WASTE,
        display_name_en="Organic Food Scraps (kg/week)",
        display_name_pt="Restos Orgânicos de Cozinha (kg/semana)",
        default_unit="kg_per_week",
        annual_co2_kg_per_unit=68.0,
        improved_co2_kg_per_unit=14.0,
        hazard_level=HazardLevel.LOW,
        requires_adult_supervision=False,
        recommended_alternative="Meal-plan leftovers + home vermicomposter / Bokashi bucket (prevents landfill methane emissions by ~80%)",
        dropoff_channel_type="Home composter (vermicompost/Bokashi), community garden compost drop-off, or municipal organics collection",
        never_do=(
            "Never seal wet food scraps in plastic bags for landfill if composting or organics pickup is available (anaerobic decay creates methane, a potent greenhouse gas).",
            "Never put meat, dairy, or oily foods into an open worm bin (use Bokashi fermentation for cooked/mixed scraps).",
        ),
        reuse_tips=(
            "Save onion skins, carrot tops, celery ends, and herb stems in a freezer bag to simmer into zero-waste vegetable broth!",
            "Plan weekly meals around 'use-first' fridge bins to cut food waste before it even becomes scraps.",
            "Set up a compact odor-free apartment worm composter or Bokashi bucket to make rich fertilizer for houseplants.",
        ),
        safe_disposal_steps=(
            "Keep a small lidded countertop caddy lined with paper (no plastic) for fruit/veggie peels.",
            "Add peels and coffee grounds to a home composter or local community compost drop-off.",
            "Balance wet 'green' food scraps with dry 'brown' carbon material (sawdust, dry leaves, shredded cardboard) to keep compost odor-free.",
        ),
        child_safety_note="Kids make great 'Compost Chefs'! You can sort fruit peels, eggshells, and dry leaves (just wash hands after gardening!).",
        senior_accessibility_note="A lightweight countertop Bokashi or small caddy avoids carrying heavy wet garbage bags; freeze scraps until compost day to keep zero odor or fruit flies.",
        search_keywords=("organic", "organico", "compost", "compostagem", "food", "comida", "casca", "peels", "lixo_organico"),
    ),
    "coffee_grounds_and_tea": CatalogItemSpec(
        item_type="coffee_grounds_and_tea",
        category=MaterialCategory.ORGANIC_WASTE,
        display_name_en="Coffee Grounds & Tea Leaves (kg/week)",
        display_name_pt="Borra de Café e Folhas de Chá (kg/semana)",
        default_unit="kg_per_week",
        annual_co2_kg_per_unit=34.0,
        improved_co2_kg_per_unit=6.0,
        hazard_level=HazardLevel.LOW,
        requires_adult_supervision=False,
        recommended_alternative="Use washable cloth/steel filter + compost grounds or reuse as natural fridge deodorizer and plant soil booster",
        dropoff_channel_type="Home compost bin, houseplant soil mix (in moderation), or municipal organic collection",
        never_do=(
            "Never rinse large amounts of coffee grounds down the kitchen sink drain (causes plumbing clogs).",
            "Never compost nylon/plastic pyramid tea bags — check for plastic-free paper filters or loose-leaf tea.",
        ),
        reuse_tips=(
            "Dry spent coffee grounds in a small open bowl inside the fridge to absorb odors naturally.",
            "Mix small amounts of dried coffee grounds into compost as nitrogen-rich 'green' material.",
            "Switch from disposable plastic pods to reusable pods, French press, or washable cloth filters.",
        ),
        safe_disposal_steps=(
            "Tap used coffee grounds and paper filter straight into your organic compost caddy.",
            "Let grounds dry on a tray if saving them for deodorizing or garden mulch (prevents mold).",
        ),
        child_safety_note="Wait until the coffee filter cools down before touching it — cooled coffee grounds are great worm food for a compost box!",
        senior_accessibility_note="Keep a small bowl next to the coffee maker to empty filters right away with one easy motion, avoiding wet drips.",
        search_keywords=("coffee", "cafe", "borra", "tea", "cha", "capsula", "filter"),
    ),
    "used_cooking_oil": CatalogItemSpec(
        item_type="used_cooking_oil",
        category=MaterialCategory.ORGANIC_WASTE,
        display_name_en="Used Cooking Oil (liters/month)",
        display_name_pt="Óleo de Cozinha Usado (litros/mês)",
        default_unit="liters_per_month",
        annual_co2_kg_per_unit=18.0,
        improved_co2_kg_per_unit=3.0,
        hazard_level=HazardLevel.MODERATE,
        requires_adult_supervision=True,
        recommended_alternative="Cool, strain into a sealed plastic bottle, and drop off for biodiesel/soap recycling (1L poured in sink pollutes up to 25,000L of water!)",
        dropoff_channel_type="Supermarket, school, condominium, or municipal used-cooking-oil recycling point (biodiesel/soap)",
        never_do=(
            "CRITICAL: Never pour used cooking oil down the kitchen sink, toilet, or storm drain — it clogs pipes and severely contaminates rivers!",
            "Never pour hot oil into a plastic PET bottle (the bottle will melt and cause burns).",
        ),
        reuse_tips=(
            "Switch to baking, steaming, or air-frying to cut cooking oil consumption and save energy.",
            "Strain lightly used frying oil through a paper towel if reusing once more safely before recycling.",
        ),
        safe_disposal_steps=(
            "Wait until the cooking oil cools completely to room temperature.",
            "Use a funnel to pour cooled oil into a clean, dry PET bottle with a tight screw cap.",
            "Wipe remaining grease from pans with a paper napkin (compostable/trash) before washing.",
            "Deliver the full sealed bottle to a supermarket or community oil recycling drop-off point.",
        ),
        child_safety_note="Stay clear of the stove when oil is hot — once it is completely cold, you can help remind the family to put it in the recycling bottle!",
        senior_accessibility_note="Use a wide-mouth funnel seated firmly in a sturdy bottle on the countertop after the pan has cooled overnight, preventing spills or burns.",
        search_keywords=("oil", "oleo", "fritura", "cozinha", "cooking_oil", "gordura"),
    ),
}


# Bilingual aliases mapping friendly user terms (EN & PT-BR) to canonical item_type keys
ITEM_ALIASES: dict[str, str] = {
    # Electronics
    "phone": "smartphone",
    "cellphone": "smartphone",
    "celular": "smartphone",
    "telefone": "smartphone",
    "laptop": "laptop_computer",
    "notebook": "laptop_computer",
    "computador": "laptop_computer",
    "computer": "laptop_computer",
    "pc": "laptop_computer",
    "desktop": "laptop_computer",
    "charger": "chargers_and_cables",
    "carregador": "chargers_and_cables",
    "cables": "chargers_and_cables",
    "cabos": "chargers_and_cables",
    "cabo": "chargers_and_cables",
    "eletronicos": "chargers_and_cables",
    "electronics": "chargers_and_cables",
    "tv": "standby_appliance",
    "television": "standby_appliance",
    "televisao": "standby_appliance",
    "appliance": "standby_appliance",
    "eletrodomestico": "standby_appliance",
    # Batteries
    "pilha": "alkaline_aa_aaa",
    "pilhas": "alkaline_aa_aaa",
    "aa": "alkaline_aa_aaa",
    "aaa": "alkaline_aa_aaa",
    "alkaline": "alkaline_aa_aaa",
    "pilha_alcalina": "alkaline_aa_aaa",
    "batteries": "alkaline_aa_aaa",
    "lithium": "lithium_ion_battery",
    "lithium_battery": "lithium_ion_battery",
    "bateria": "lithium_ion_battery",
    "baterias": "lithium_ion_battery",
    "bateria_litio": "lithium_ion_battery",
    "power_bank": "lithium_ion_battery",
    "powerbank": "lithium_ion_battery",
    "button_battery": "button_coin_battery",
    "coin_battery": "button_coin_battery",
    "bateria_botao": "button_coin_battery",
    "cr2032": "button_coin_battery",
    # Glass
    "glass": "glass_containers",
    "vidro": "glass_containers",
    "vidros": "glass_containers",
    "glass_jars": "glass_containers",
    "glass_bottles": "glass_containers",
    "garrafa_de_vidro": "glass_containers",
    "pote_de_vidro": "glass_containers",
    "broken_glass": "broken_glass_and_mirrors",
    "vidro_quebrado": "broken_glass_and_mirrors",
    "espelho": "broken_glass_and_mirrors",
    "mirror": "broken_glass_and_mirrors",
    # Light bulbs
    "incandescent": "incandescent_bulb",
    "lampada_incandescente": "incandescent_bulb",
    "halogen_bulb": "incandescent_bulb",
    "cfl": "cfl_fluorescent_bulb",
    "fluorescent": "cfl_fluorescent_bulb",
    "fluorescent_bulb": "cfl_fluorescent_bulb",
    "lampada_fluorescente": "cfl_fluorescent_bulb",
    "lampada": "cfl_fluorescent_bulb",
    "lampadas": "cfl_fluorescent_bulb",
    "led": "led_bulb",
    "lampada_led": "led_bulb",
    # Organic waste
    "organic": "food_scraps_weekly_kg",
    "organic_waste": "food_scraps_weekly_kg",
    "lixo_organico": "food_scraps_weekly_kg",
    "food_scraps": "food_scraps_weekly_kg",
    "restos_de_comida": "food_scraps_weekly_kg",
    "compost": "food_scraps_weekly_kg",
    "coffee": "coffee_grounds_and_tea",
    "borra_de_cafe": "coffee_grounds_and_tea",
    "coffee_grounds": "coffee_grounds_and_tea",
    "cooking_oil": "used_cooking_oil",
    "oleo_de_cozinha": "used_cooking_oil",
    "oleo": "used_cooking_oil",
}


def resolve_item_alias(raw_item_type: str) -> str:
    """Normalize a user-provided item subtype or bilingual alias to a canonical catalog key."""
    normalized = raw_item_type.strip().lower().replace(" ", "_").replace("-", "_")
    if normalized in CATALOG_ITEMS:
        return normalized
    return ITEM_ALIASES.get(normalized, normalized)


def find_catalog_item(raw_item_type: str) -> CatalogItemSpec | None:
    """Look up a CatalogItemSpec by canonical key or bilingual alias."""
    key = resolve_item_alias(raw_item_type)
    return CATALOG_ITEMS.get(key)


def list_valid_item_types(category: MaterialCategory | None = None) -> list[str]:
    """Return all valid canonical item_type identifiers, optionally filtered by category."""
    if category is None:
        return sorted(CATALOG_ITEMS.keys())
    return sorted(k for k, spec in CATALOG_ITEMS.items() if spec.category == category)


def list_catalog_items_by_category(category: MaterialCategory) -> list[CatalogItemSpec]:
    """Return all CatalogItemSpec entries belonging to a material category."""
    return [spec for spec in CATALOG_ITEMS.values() if spec.category == category]
