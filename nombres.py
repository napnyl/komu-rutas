"""How the apps call each region: region id → (Spanish, English) names, and the id the apps see.

Parts of a big country carry its name first, so they stay together in the list and
"Georgia" (the country) is not confused with "EE. UU.: Georgia".
"""
# The apps refuse ids longer than 40 characters (they become folder names).
APP_IDS = {"saint-helena-ascension-and-tristan-da-cunha": "saint-helena"}

# Same name in both languages, the one the id spells.
_SAME = """andorra angola argentina armenia australia austria bolivia burundi chile
colombia costa-rica cuba ecuador el-salvador eritrea estonia ghana guatemala guinea guyana honduras
jamaica kiribati kosovo liberia malta mauritania mongolia montenegro nauru nepal nicaragua nigeria niue paraguay
samoa serbia somalia tokelau tonga tuvalu uganda uruguay vanuatu venezuela zambia"""

_NAMES = """
afghanistan|Afganistán|Afghanistan
albania|Albania|Albania
algeria|Argelia|Algeria
american-oceania|Oceanía estadounidense|American Oceania
antarctica|Antártida|Antarctica
azerbaijan|Azerbaiyán|Azerbaijan
azores|Azores|Azores
bahamas|Bahamas|Bahamas
bangladesh|Bangladés|Bangladesh
belarus|Bielorrusia|Belarus
belgium|Bélgica|Belgium
belize|Belice|Belize
benin|Benín|Benin
bhutan|Bután|Bhutan
bosnia-herzegovina|Bosnia y Herzegovina|Bosnia and Herzegovina
botswana|Botsuana|Botswana
brazil|Brasil|Brazil
bulgaria|Bulgaria|Bulgaria
burkina-faso|Burkina Faso|Burkina Faso
cambodia|Camboya|Cambodia
cameroon|Camerún|Cameroon
canada|Canadá|Canada
canary-islands|Islas Canarias|Canary Islands
cape-verde|Cabo Verde|Cape Verde
central-african-republic|República Centroafricana|Central African Republic
central-fed-district|Rusia: distrito Central|Russia: Central District
central-zone|India: zona central|India: Central Zone
chad|Chad|Chad
comores|Comoras|Comoros
congo-brazzaville|República del Congo|Republic of the Congo
congo-democratic-republic|República Democrática del Congo|Democratic Republic of the Congo
cook-islands|Islas Cook|Cook Islands
crimean-fed-district|Crimea|Crimea
croatia|Croacia|Croatia
cyprus|Chipre|Cyprus
czech-republic|República Checa|Czech Republic
denmark|Dinamarca|Denmark
djibouti|Yibuti|Djibouti
east-timor|Timor Oriental|East Timor
eastern-zone|India: zona este|India: Eastern Zone
egypt|Egipto|Egypt
equatorial-guinea|Guinea Ecuatorial|Equatorial Guinea
ethiopia|Etiopía|Ethiopia
far-eastern-fed-district|Rusia: distrito del Lejano Oriente|Russia: Far Eastern District
faroe-islands|Islas Feroe|Faroe Islands
fiji|Fiyi|Fiji
finland|Finlandia|Finland
france|Francia|France
gcc-states|Arabia Saudita y países del Golfo|Saudi Arabia and Gulf States
gabon|Gabón|Gabon
georgia|Georgia|Georgia
germany|Alemania|Germany
greece|Grecia|Greece
greenland|Groenlandia|Greenland
guernsey-jersey|Guernsey y Jersey|Guernsey and Jersey
guinea-bissau|Guinea-Bisáu|Guinea-Bissau
haiti-and-domrep|Haití y República Dominicana|Haiti and Dominican Republic
hungary|Hungría|Hungary
iceland|Islandia|Iceland
iran|Irán|Iran
iraq|Irak|Iraq
ireland-and-northern-ireland|Irlanda e Irlanda del Norte|Ireland and Northern Ireland
isle-of-man|Isla de Man|Isle of Man
israel-and-palestine|Israel y Palestina|Israel and Palestine
italy|Italia|Italy
ivory-coast|Costa de Marfil|Ivory Coast
japan|Japón|Japan
java|Indonesia: Java|Indonesia: Java
jordan|Jordania|Jordan
kalimantan|Indonesia: Kalimantan|Indonesia: Kalimantan
kazakhstan|Kazajistán|Kazakhstan
kenya|Kenia|Kenya
kyrgyzstan|Kirguistán|Kyrgyzstan
laos|Laos|Laos
latvia|Letonia|Latvia
lebanon|Líbano|Lebanon
lesotho|Lesoto|Lesotho
libya|Libia|Libya
liechtenstein|Liechtenstein|Liechtenstein
lithuania|Lituania|Lithuania
luxembourg|Luxemburgo|Luxembourg
macedonia|Macedonia del Norte|North Macedonia
madagascar|Madagascar|Madagascar
malawi|Malaui|Malawi
malaysia-singapore-brunei|Malasia, Singapur y Brunéi|Malaysia, Singapore and Brunei
maldives|Maldivas|Maldives
mali|Malí|Mali
maluku|Indonesia: Molucas|Indonesia: Maluku
marshall-islands|Islas Marshall|Marshall Islands
mauritius|Mauricio|Mauritius
mexico|México|Mexico
micronesia|Micronesia|Micronesia
moldova|Moldavia|Moldova
monaco|Mónaco|Monaco
morocco|Marruecos|Morocco
mozambique|Mozambique|Mozambique
myanmar|Birmania (Myanmar)|Myanmar (Burma)
namibia|Namibia|Namibia
netherlands|Países Bajos|Netherlands
new-caledonia|Nueva Caledonia|New Caledonia
new-zealand|Nueva Zelanda|New Zealand
niger|Níger|Niger
north-caucasus-fed-district|Rusia: distrito del Cáucaso Norte|Russia: North Caucasus District
north-eastern-zone|India: zona noreste|India: North-Eastern Zone
north-korea|Corea del Norte|North Korea
northern-zone|India: zona norte|India: Northern Zone
northwestern-fed-district|Rusia: distrito Noroeste|Russia: Northwestern District
norway|Noruega|Norway
nusa-tenggara|Indonesia: Bali y Nusa Tenggara|Indonesia: Bali and Nusa Tenggara
pakistan|Pakistán|Pakistan
palau|Palaos|Palau
panama|Panamá|Panama
papua|Indonesia: Papúa|Indonesia: Papua
papua-new-guinea|Papúa Nueva Guinea|Papua New Guinea
peru|Perú|Peru
philippines|Filipinas|Philippines
pitcairn-islands|Islas Pitcairn|Pitcairn Islands
poland|Polonia|Poland
polynesie-francaise|Polinesia Francesa|French Polynesia
portugal|Portugal|Portugal
romania|Rumania|Romania
rwanda|Ruanda|Rwanda
saint-helena|Santa Elena, Ascensión y Tristán de Acuña|Saint Helena, Ascension and Tristan da Cunha
sao-tome-and-principe|Santo Tomé y Príncipe|São Tomé and Príncipe
senegal-and-gambia|Senegal y Gambia|Senegal and Gambia
seychelles|Seychelles|Seychelles
siberian-fed-district|Rusia: distrito de Siberia|Russia: Siberian District
sierra-leone|Sierra Leona|Sierra Leone
slovakia|Eslovaquia|Slovakia
slovenia|Eslovenia|Slovenia
solomon-islands|Islas Salomón|Solomon Islands
south-africa|Sudáfrica|South Africa
south-fed-district|Rusia: distrito Sur|Russia: Southern District
south-korea|Corea del Sur|South Korea
south-sudan|Sudán del Sur|South Sudan
southern-zone|India: zona sur|India: Southern Zone
spain|España|Spain
sri-lanka|Sri Lanka|Sri Lanka
sudan|Sudán|Sudan
sulawesi|Indonesia: Célebes|Indonesia: Sulawesi
sumatra|Indonesia: Sumatra|Indonesia: Sumatra
suriname|Surinam|Suriname
swaziland|Esuatini|Eswatini
sweden|Suecia|Sweden
switzerland|Suiza|Switzerland
syria|Siria|Syria
taiwan|Taiwán|Taiwan
tajikistan|Tayikistán|Tajikistan
tanzania|Tanzania|Tanzania
thailand|Tailandia|Thailand
togo|Togo|Togo
tunisia|Túnez|Tunisia
turkey|Turquía|Turkey
turkmenistan|Turkmenistán|Turkmenistan
ukraine|Ucrania|Ukraine
united-kingdom|Reino Unido|United Kingdom
ural-fed-district|Rusia: distrito de los Urales|Russia: Ural District
us_puerto-rico|Puerto Rico|Puerto Rico
us_us-virgin-islands|Islas Vírgenes de EE. UU.|U.S. Virgin Islands
uzbekistan|Uzbekistán|Uzbekistan
vietnam|Vietnam|Vietnam
volga-fed-district|Rusia: distrito del Volga|Russia: Volga District
wallis-et-futuna|Wallis y Futuna|Wallis and Futuna
western-zone|India: zona oeste|India: Western Zone
yemen|Yemen|Yemen
zimbabwe|Zimbabue|Zimbabwe
"""

# US states whose Spanish name is different.
_STATES_ES = {"hawaii": "Hawái", "louisiana": "Luisiana", "mississippi": "Misisipi", "missouri": "Misuri",
              "new-hampshire": "Nuevo Hampshire", "new-jersey": "Nueva Jersey", "new-mexico": "Nuevo México",
              "new-york": "Nueva York", "north-carolina": "Carolina del Norte", "north-dakota": "Dakota del Norte",
              "oregon": "Oregón", "pennsylvania": "Pensilvania", "south-carolina": "Carolina del Sur",
              "south-dakota": "Dakota del Sur", "west-virginia": "Virginia Occidental",
              "district-of-columbia": "Washington D. C."}

NAMES = {line.split("|")[0]: tuple(line.split("|")[1:]) for line in _NAMES.split("\n") if line}


def _title(rid):
    return rid.replace("-", " ").title()


NAMES.update({rid: (_title(rid),) * 2 for rid in _SAME.split()})


def app_id(rid):
    """Geofabrik id ("us/texas") or folder name ("us_texas") → the id the apps use."""
    rid = rid.replace("/", "_")
    return APP_IDS.get(rid, rid)


def names(rid):
    rid = app_id(rid)
    if rid in NAMES:
        return NAMES[rid]
    if rid.startswith("us_"):
        state = rid[3:]
        en = "Washington, D.C." if state == "district-of-columbia" else _title(state)
        return f"EE. UU.: {_STATES_ES.get(state, _title(state))}", f"USA: {en}"
    return (_title(rid),) * 2
