"""BEA PCE categories behind the FRBSF ISM index (Lansing and Shapiro 2026, WP 2026-10) series.

Codes are BEA nominal (U20405, ...RC / ...LA) series codes; the price series is the same
code with RG (U20404). Found by matching the published data/raw/frbsf/ism_data.csv, so
`goods` and `housing` are firm and `services` is a best fit (see the caveats below).

Rules, in words:
- goods: the 66 BEA goods nodes at the fourth level (indent 8 of the BEA table, or the
  shallower node where it has no children), "Net expenditures abroad" excluded.
- housing: the four housing nodes, indent 8: tenant-occupied, owner-occupied, farm
  dwellings, group housing. Matches the published series 100% for every AR order and k.
- services: housing (4) plus 55 other service nodes. Mostly the indent-8 nodes of household
  consumption for services, with these departures, each forced by the data:
    * utilities go one level deeper (water supply and sewage, garbage, electricity, gas);
    * Communication, Audio-video/photo/information processing, and the whole NPISH line
      (DNPIRC) enter as single aggregates, not split into children;
    * "Less:" lines, Net foreign travel, hotels, water transport, lotteries, casinos are out;
    * Individual and family services (DFAMRC, a child of Social assistance) is in. It is a
      proxy: some ~0.5% of services weight that the published denominator has from about
      1997 on is missing from the rest of the set, and this child fits it best (+8 points).
  Total categories: goods 66 + services 59 = 125 (the paper says 129; 4 unaccounted for).
- headline: goods + services (125 categories). No separate NPISH or housing term.
- core: headline excluding food and beverages for off-premises use (6 nodes), gasoline and
  other energy goods (4 nodes), electricity and natural gas (2 nodes).
- coregoods: goods excluding the same 10 food and energy nodes.
Weights are nominal spending at t-1, renormalised over the members with a momentum reading.
"""

GOODS = [
    'DNEARC', 'DNWTRC', 'DNPURC', 'DUTRRC', 'DTATRC', 'DPAARC', 'DFNRRC', 'DCLFRC', 'DFLRRC',
    'DWCTRC', 'DMHARC', 'DSEARC', 'DCHNRC', 'DNECRC', 'DHDWRC', 'DLWNRC', 'DVAARC', 'DCAMRC',
    'DIPERC', 'DSPGRC', 'DMCYRC', 'DBCYRC', 'DBARRC', 'DRBKRC', 'DMSCRC', 'DJLYRC', 'DWTCRC',
    'DTMERC', 'DEYERC', 'DEBKRC', 'DLUGRC', 'DTCERC', 'DFOFRC', 'DNBVRC', 'DLIQRC', 'DWINRC',
    'DMLTRC', 'DFFDRC', 'DWGCRC', 'DMBCRC', 'DCICRC', 'DCSMRC', 'DMICRC', 'DSHURC', 'DGASRC',
    'DLUBRC', 'DOILRC', 'DLPFRC', 'DPNPRC', 'DOMPRC', 'DDOLRC', 'DPRPRC', 'DFLORC', 'DFLMRC',
    'DCLERC', 'DPAPRC', 'DLINRC', 'DSEWRC', 'DMHPRC', 'DOPHRC', 'DCOSRC', 'DEAPRC', 'DTOBRC',
    'DMAGRC', 'DSTYRC', 'DABDRC']
FOOD = ['DFOFRC', 'DNBVRC', 'DLIQRC', 'DWINRC', 'DMLTRC', 'DFFDRC']
ENERGY_GOODS = ['DGASRC', 'DLUBRC', 'DOILRC', 'DLPFRC']
ENERGY_SERVICES = ['DELCRC', 'DGHERC']
HOUSING = ['DTENRC', 'DOWNRC', 'DFARRC', 'DGRHRC']
SERVICES = HOUSING + [
    'DWSMRC', 'DREFRC', 'DELCRC', 'DGHERC', 'DPHYRC', 'DDENRC', 'DPMSRC', 'DHSPRC', 'DNRSRC',
    'DVMRRC', 'DOVSRC', 'DGRDRC', 'DAITRC', 'DMDFRC', 'DORSRC', 'DADMRC', 'DMUSRC', 'DAVPRC',
    'DPARRC', 'DVETRC', 'DHOLRC', 'DRRERC', 'DPMBRC', 'DFOORC', 'DSCHRC', 'DIMPRC', 'DOFIRC',
    'DLIFRC', 'DFINRC', 'DHINRC', 'DTINRC', 'DCOMRC', 'DHEDRC', 'DNEHRC', 'DVEDRC', 'DGALRC',
    'DPRORC', 'DUNSRC', 'DAXSRC', 'DFUNRC', 'DPCSRC', 'DCFSRC', 'DCHCRC', 'DSCWRC', 'DFAMRC',
    'DSADRC', 'DRELRC', 'DGIVRC', 'DDMSRC', 'DMSERC', 'DFRERC', 'DERERC', 'DMHSRC', 'DFTRRC',
    'DNPIRC']


def us_categories() -> dict:
    """{series name: list of BEA nominal codes} for headline, core, goods, services, housing, coregoods."""
    drop = set(FOOD + ENERGY_GOODS)
    headline = GOODS + SERVICES
    return {
        'headline': headline,
        'core': [c for c in headline if c not in drop and c not in ENERGY_SERVICES],
        'goods': list(GOODS),
        'services': list(SERVICES),
        'housing': list(HOUSING),
        'coregoods': [c for c in GOODS if c not in drop],
    }


if __name__ == '__main__':
    cats = us_categories()
    assert len(GOODS) == 66 and len(set(SERVICES)) == len(SERVICES) == 59
    assert len(cats['core']) == 125 - 12 and len(cats['coregoods']) == 56
    print({k: len(v) for k, v in cats.items()})
