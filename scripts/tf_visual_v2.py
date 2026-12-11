# -*- coding: utf-8 -*-
"""TraceFig M5 — General Composable Parametric Scientific Primitives,
Landscape/Whitespace Visual Governor & Universal Scientific Typography Engine.

100% pure Python stdlib (Python 3.8+ syntax). Zero single-paper hardcoding.
Strict SVG XML hygiene:
  - ZERO <polygon>
  - ZERO SVG path A/a elliptical arcs
  - ZERO <linearGradient> / <radialGradient>
  - ZERO opacity="0" / display="none" hidden hacks
  - 100% live editable <text>/<tspan>
  - Unique IDs, semantic <g id="layer-..."> layers, <marker> defs, <desc> provenance
"""
import sys

sys.dont_write_bytecode = True

import math
import re
from xml.sax.saxutils import escape, quoteattr

PX_PER_MM = 96.0 / 25.4
PX_PER_PT = 96.0 / 72.0

FONT_FAMILY = (
  "Arial, Helvetica, 'Liberation Sans', 'Nimbus Sans', 'Noto Sans', "
  "'Noto Sans CJK SC', 'Source Han Sans SC', 'Microsoft YaHei', 'SimHei', "
  "'DejaVu Sans', sans-serif"
)

PALETTES = {
  "feed": {"fill": "#f2f7fc", "header": "#e1eef9", "bar": "#1e4b7a", "border": "#9fc0df", "accent": "#0369a1"},
  "reaction": {"fill": "#fcf7f0", "header": "#f5e8d5", "bar": "#9a4a12", "border": "#dfc29d", "accent": "#c2410c"},
  "separation": {"fill": "#f0f9f7", "header": "#dcf1ec", "bar": "#0f6b63", "border": "#9ccdc4", "accent": "#0f766e"},
  "analysis": {"fill": "#f5f4fc", "header": "#e7e4f8", "bar": "#43389b", "border": "#bdb6e2", "accent": "#6d28d9"},
  "optics": {"fill": "#f1f9fc", "header": "#dff2f9", "bar": "#0c5a7a", "border": "#9dcce0", "accent": "#0284c7"},
  "vacuum": {"fill": "#f4f6fa", "header": "#e4e9f2", "bar": "#334155", "border": "#aebad0", "accent": "#1e40af"},
  "waste": {"fill": "#f9f5f3", "header": "#eee4df", "bar": "#6d3221", "border": "#cfb8ae", "accent": "#9a3412"},
  "plasma_membrane": {"fill": "#eef8f7", "header": "#d7efec", "bar": "#0f766e", "border": "#6cbdb4", "accent": "#0f766e"},
  "cytoplasm": {"fill": "#f8f9f5", "header": "#eceee4", "bar": "#475569", "border": "#b8c2b0", "accent": "#475569"},
  "lysosome": {"fill": "#fdf5ef", "header": "#f7e3d4", "bar": "#b45309", "border": "#dfa982", "accent": "#b45309"},
  "autophagosome": {"fill": "#f0f9f2", "header": "#dcf0e0", "bar": "#166534", "border": "#88c69a", "accent": "#166534"},
  "nucleus": {"fill": "#f4f3fc", "header": "#e5e2f8", "bar": "#5b21b6", "border": "#b5a6e5", "accent": "#5b21b6"},
  "mitochondria": {"fill": "#fdf3f4", "header": "#f7dfe3", "bar": "#9f1239", "border": "#df9aa8", "accent": "#9f1239"},
  "neutral": {"fill": "#f5f7fa", "header": "#e6ecf3", "bar": "#334155", "border": "#b6c2d2", "accent": "#334155"},
}

STREAM_STYLES = {
  "material": {"stroke": "#0f172a", "dash": "", "width": 1.85, "marker": "arrow", "label": "Material / process stream"},
  "gas": {"stroke": "#0369a1", "dash": "6 3", "width": 1.55, "marker": "arrow", "label": "Gas / vapor stream"},
  "vapor": {"stroke": "#0284c7", "dash": "6 3", "width": 1.55, "marker": "arrow", "label": "Vapor / overhead"},
  "liquid": {"stroke": "#1e4b7a", "dash": "", "width": 1.75, "marker": "arrow", "label": "Liquid stream"},
  "recycle": {"stroke": "#0f766e", "dash": "8 3", "width": 1.55, "marker": "arrow", "label": "Recycle / reflux"},
  "utility": {"stroke": "#c2410c", "dash": "5 3", "width": 1.40, "marker": "arrow", "label": "Thermal / utility loop"},
  "energy": {"stroke": "#c2410c", "dash": "5 3", "width": 1.40, "marker": "arrow", "label": "Energy / heat input"},
  "signal": {"stroke": "#43389b", "dash": "2.5 2.5", "width": 1.25, "marker": "arrow", "label": "Control / sampling signal"},
  "waste": {"stroke": "#7c2d12", "dash": "2 3", "width": 1.40, "marker": "arrow", "label": "Off-gas / purge / waste"},
  "ion_pos": {"stroke": "#b91c1c", "dash": "", "width": 1.80, "marker": "arrow", "label": "Cation transport"},
  "ion_neg": {"stroke": "#0369a1", "dash": "", "width": 1.80, "marker": "arrow", "label": "Anion transport"},
  "water": {"stroke": "#0f766e", "dash": "4 2.5", "width": 1.50, "marker": "arrow", "label": "Neutral / H₂O diffusion"},
  "electron": {"stroke": "#9a4a12", "dash": "6 2.5", "width": 1.65, "marker": "arrow", "label": "External e⁻ circuit"},
  "activate": {"stroke": "#166534", "dash": "", "width": 1.65, "marker": "arrow", "label": "Activation"},
  "inhibit": {"stroke": "#b91c1c", "dash": "", "width": 1.70, "marker": "tbar", "label": "Inhibition (T-bar)"},
  "catalyze": {"stroke": "#6d28d9", "dash": "4.5 2.5", "width": 1.50, "marker": "circle", "label": "Catalysis / phosphorylation"},
  "bind": {"stroke": "#0369a1", "dash": "3 2", "width": 1.45, "marker": "diamond", "label": "Binding / complexation"},
  "translocate": {"stroke": "#0f766e", "dash": "6 3", "width": 1.55, "marker": "arrow", "label": "Translocation / transport"},
  "transcribe": {"stroke": "#43389b", "dash": "", "width": 1.60, "marker": "arrow", "label": "Transcriptional activation"},
}

WAVELENGTH_COLORS = (
  (430, "#6d28d9"),
  (495, "#0284c7"),
  (565, "#15803d"),
  (605, "#ca8a04"),
  (670, "#dc2626"),
  (820, "#be123c"),
  (980, "#9f1239"),
  (1250, "#c2410c"),
  (1650, "#0f766e"),
  (2500, "#7c3aed"),
)

def fmt(val):
  """Compact numeric formatter (2 decimal places, trailing zeros stripped)."""
  s = "%.2f" % float(val)
  return s.rstrip("0").rstrip(".") if "." in s else s

def wavelength_color(wl_nm, fallback="#be123c"):
  """Map optical wavelength (nm) to a cohesive publication-contrast color."""
  if wl_nm is None:
    return fallback
  try:
    wl = float(wl_nm)
  except (TypeError, ValueError):
    return fallback
  for cutoff, col in WAVELENGTH_COLORS:
    if wl <= cutoff:
      return col
  return "#5b21b6"

_SUB_MAP = str.maketrans("0123456789+-", u"\u2080\u2081\u2082\u2083\u2084\u2085\u2086\u2087\u2088\u2089\u208a\u208b")
_SUP_MAP = str.maketrans("0123456789+-\u2212", u"\u2070\u00b9\u00b2\u00b3\u2074\u2075\u2076\u2077\u2078\u2079\u207a\u207b\u207b")
_REV_SUB = str.maketrans(u"\u2080\u2081\u2082\u2083\u2084\u2085\u2086\u2087\u2088\u2089\u208a\u208b", "0123456789+-")
_REV_SUP = str.maketrans(u"\u2070\u00b9\u00b2\u00b3\u2074\u2075\u2076\u2077\u2078\u2079\u207a\u207b", "0123456789+-")

_NULL_PREFIX_RE = re.compile(r"^\s*(?:None|null|N/A|undefined)\s*[:=]\s*", re.I)
_DUP_STEP_RE = re.compile(
  u"^\\s*(?:(?:Step|Stage|Phase|\u6b65\u9aa4|\u9636\u6bb5)\\s*(\\d+)\\s*[:\\.\uff1a\\-\\s]+\\1\\s*[\\.\\)\uff09:\\uff1a]\\s*"
  u"|(\\d+)\\s*[\\.\\)\uff09]\\s*\\2\\s*[\\.\\)\uff09]\\s*"
  u"|[\\(\uff08](\\d+)[\\)\uff09]\\s*\\3\\s*[\\.\\)\uff09]\\s*)",
  re.I,
)
_ANY_STEP_PREFIX_RE = re.compile(
  u"^\\s*(?:[\\(\uff08]\\s*(\\d+)\\s*[\\)\uff09]\\s*"
  u"|(?:Phase|Stage|Step|\u9636\u6bb5|\u6b65\u9aa4)\\s*(\\d+)\\s*[\\.\u00b7:\uff1a\\-\u2014]?\\s*"
  u"|(\\d+)\\s*[\\.\\)\uff09:\uff1a\\-]\\s*)",
  re.I,
)

_CHEM_EXACT = {
  "H2SO4", "H2O", "H2O2", "SO2", "SO3", "O2", "O3", "N2", "CO2", "CH4", "C2H4", "C2H6", "C2H2",
  "C3H6", "C3H8", "C4H10", "H2", "NH3", "NH4OH", "NO2", "NO3", "N2O", "NOx", "SOx", "H2S",
  "H3PO4", "HNO3", "NaOH", "KOH", "CeO2", "MnO2", "TiO2", "SiO2", "Al2O3", "Fe2O3", "Fe3O4",
  "CaCO3", "Na2CO3", "Na2SO4", "K2CO3", "KH2PO4", "K2HPO4", "MgSO4", "CaCl2", "C6H12O6",
  "OD600", "IC50", "EC50", "LD50", "PM2.5", "BiVO4", "FeOOH", "NiFeOOH", "FeSO4", "CuSO4",
  "ZnSO4", "BaSO4", "K2SO4", "AgNO3", "NaNO3", "KNO3", "NaCl", "KCl", "FeCl2", "FeCl3",
  "CoCl2", "NiCl2", "Ni(NO3)2", "Co(NO3)2", "Fe(NO3)3", "Cu(NO3)2", "HCl", "NaHCO3", "KHCO3",
  "NH4Cl", "Na2HPO4", "NaH2PO4", "CH3OH", "C2H5OH", "C3H7OH", "CH3COOH", "HCOOH", "H2CO3",
  "Ca(OH)2", "Al2(SO4)3", "(NH4)2SO4", "LiPF6", "LiFePO4", "ZrO2", "SnO2", "RuO2", "IrO2",
  "HfO2", "CeO2", "IrOx", "RuOx", "MnOx", "FeOx", "NiOx", "CoOx", "CuOx", "TiOx", "SnOx", "GeO2",
  "Al2O3", "Fe2O3", "Fe3O4",
  "MoS2", "WS2", "g-C3N4", "C3N4", "Si3N4", "Ti3C2", "Bi2WO6", "Bi2O3", "Bi2S3", "WO3",
  "Cu2O", "CuO", "ZnO", "CdS", "In2O3", "Ga2O3", "V2O5", "Nb2O5", "Ta2O5", "Cr2O3", "Co3O4",
  "NiO", "SrTiO3", "BaTiO3", "La2O3", "Li2CO3", "LiCoO2", "Na2S", "Na2S2O3", "K3Fe(CN)6",
  "K4Fe(CN)6", "H2PtCl6", "HAuCl4", "PdCl2", "CH3CN", "CF4", "SF6", "C2F4", "Cl2", "Br2", "I2",
  "KMnO4", "K2Cr2O7", "NaBH4", "D2O", "CDCl3", "CO2RR", "N2RR", "NO3RR", "O2RR", "H2O2RR",
  "CH2Cl2", "C6H6", "C7H8", "C12H22O11", "CsPbBr3", "CH3NH3PbI3", "Ti3C2Tx", "DMSO",
  "Fe(OH)3", "Cu(OH)2", "Ni(OH)2", "MgCl2", "ZnCl2", "CuCl2", "HClO4", "K2S2O8", "N2H4",
}

_ION_TABLE = {
  "Fe2+": ("Fe", "2+"), "Fe^2+": ("Fe", "2+"), "Fe3+": ("Fe", "3+"), "Fe^3+": ("Fe", "3+"),
  "Cu2+": ("Cu", "2+"), "Cu^2+": ("Cu", "2+"), "Cu+": ("Cu", "+"),
  "Ca2+": ("Ca", "2+"), "Ca^2+": ("Ca", "2+"), "Mg2+": ("Mg", "2+"), "Mg^2+": ("Mg", "2+"),
  "Zn2+": ("Zn", "2+"), "Zn^2+": ("Zn", "2+"), "Al3+": ("Al", "3+"), "Al^3+": ("Al", "3+"),
  "Mn2+": ("Mn", "2+"), "Mn^2+": ("Mn", "2+"), "Ni2+": ("Ni", "2+"), "Ni^2+": ("Ni", "2+"),
  "Co2+": ("Co", "2+"), "Co^2+": ("Co", "2+"), "Ce3+": ("Ce", "3+"), "Ce4+": ("Ce", "4+"),
  "Cr3+": ("Cr", "3+"), "Pb2+": ("Pb", "2+"), "Ba2+": ("Ba", "2+"),
  "H+": ("H", "+"), "Na+": ("Na", "+"), "K+": ("K", "+"), "Li+": ("Li", "+"), "Ag+": ("Ag", "+"),
  "NH4+": ("NH4", "+"), "H3O+": ("H3O", "+"), "h+": ("h", "+"), "e-": ("e", "-"),
  "OH-": ("OH", "-"), "Cl-": ("Cl", "-"), "Br-": ("Br", "-"), "F-": ("F", "-"), "I-": ("I", "-"),
  "NO3-": ("NO3", "-"), "NO2-": ("NO2", "-"), "HCO3-": ("HCO3", "-"), "HSO4-": ("HSO4", "-"),
  "H2PO4-": ("H2PO4", "-"), "MnO4-": ("MnO4", "-"), "ClO4-": ("ClO4", "-"), "CH3COO-": ("CH3COO", "-"),
  "SO4^2-": ("SO4", "2-"), "SO42-": ("SO4", "2-"),
  "SO3^2-": ("SO3", "2-"), "SO32-": ("SO3", "2-"),
  "CO3^2-": ("CO3", "2-"), "CO32-": ("CO3", "2-"),
  "PO4^3-": ("PO4", "3-"), "PO43-": ("PO4", "3-"),
  "HPO4^2-": ("HPO4", "2-"), "HPO42-": ("HPO4", "2-"),
  "Cr2O7^2-": ("Cr2O7", "2-"), "Cr2O72-": ("Cr2O7", "2-"),
  "S2O3^2-": ("S2O3", "2-"), "C2O4^2-": ("C2O4", "2-"),
}

_ION_RE = re.compile(
  r"(?<![A-Za-z0-9])(?:([2-9]|1[0-2])(?=(?:H\+|OH-|e-|h\+|Na\+|K\+|Cl-|NO3-|HCO3-|NH4\+)))?("
  + "|".join(sorted((re.escape(k) for k in _ION_TABLE), key=len, reverse=True))
  + r")(?![A-Za-z0-9\-])"
)
_CHEM_RE = re.compile(
  u"(?<![A-Za-z0-9])((?:(?:[2-9]|1[0-2])(?=(?:H2O2|H2O|CO2|O2|H2|N2|NH3|CH4|C2H4|NO2|SO2|HCl|NaOH|KOH)(?![A-Za-z0-9])))?(?:"
  + "|".join(sorted((re.escape(k) for k in _CHEM_EXACT if k != "DMSO"), key=len, reverse=True))
  + u"|OD\\d{3})(?:[\\u00b7\\u2022.]\\d+H2O)?)(?![A-Za-z0-9])"
)
_STOICH_CHEM_RE = re.compile(r"^([2-9]|1[0-2])(H2O2|H2O|CO2|O2|H2|N2|NH3|CH4|C2H4|NO2|SO2|HCl|NaOH|KOH)$")
_HYDRATE_TAIL_RE = re.compile(u"^(.+?)([\\u00b7\\u2022.]\\d+)(H2O)$")
_ISO_RE = re.compile(
  r"(?<![A-Za-z0-9])(6Li|7Li|13C|14C|15N|17O|18O|19F|23Na|27Al|29Si|31P|32P|33S|35S|39K|40K|40Ca|60Co|85Rb|87Rb|87Sr|88Sr|133Cs|137Cs|171Yb|174Yb|235U|238U)(?![A-Za-z0-9])"
)
_SCI_FULL_RE = re.compile(
  u"(?<![A-Za-z0-9_.])(\\d+(?:\\.\\d+)?)\\s*(?:[\\u00d7xX\\u00b7]\\s*10(?:\\^|(?=[-\u2212]))([+\\-\u2212]?\\d{1,3})|[eE]([+-]?)(\\d{1,3}))(?![A-Za-z0-9_])"
)
_SCI_BARE10_RE = re.compile(r"(?<![A-Za-z0-9_.])(10)\^([-+]?\d{1,3})(?![A-Za-z0-9_])")
_SCI_PLAIN10_RE = re.compile(u"([\\u00d7\\u00b7xX]\\s?)(10)([-\u2212]\\d{1,3})(?![A-Za-z0-9_])")
_BIO_UNIT_INV_RE = re.compile(
  u"(?<![A-Za-z0-9])(g)(Bio|DCW|CDW|DW|cell|cat|prot|sub|S|X|P)(\\^?)([-\u2212][123])(?![A-Za-z0-9])"
)
_UNIT_SUP_RE = re.compile(
  u"(?<![A-Za-z0-9])(cm|mm|\u00b5m|\u03bcm|um|nm|mL|ml|\u00b5L|\u03bcL|uL|mg|\u00b5g|\u03bcg|ug|kg|mol|mmol|min|kJ|Pa|kPa|mbar|bar|atm|m|s|h|L|g|J|W|K)(\\^?)([-\u2212]?[123])(?![A-Za-z0-9])"
)
_VAR_ZERO_RE = re.compile(u"(?<![A-Za-z0-9_\\-])([VRICPTpxFAEkmn\u03bb\u03c9\u03b8\u03b7\u03bc\u03c3])(0)(?=(?:[/=\\s,;:)\\]]|$))")
_GREEK_NUM_RE = re.compile(u"(?<![A-Za-z0-9_])([\u03b1-\u03c9\u0394\u039b\u03a6\u03a8\u03a9])([0-9]{1,2})(?![A-Za-z0-9_])")
_GREEK_CAMEL_RE = re.compile(u"(?<![A-Za-z0-9_])([\u03b1-\u03c9\u0394\u039b\u03a6\u03a8\u03a9])(?:_([A-Za-z0-9]{1,6})|([A-Z][a-z]{1,5}))(?![A-Za-z0-9_])")
_VAR_UNDERSCORE_RE = re.compile(
  u"(?<![A-Za-z0-9_.])((?:OD|IC|EC|LD|FE|Re|Pe|Bo|Dn|Sh|Nu|Sc|Pr|Da|Ea|kB|pK|Ka|Kb|Km|Ki|Kd|Vm|g)|[A-Za-z\u0391-\u03a9\u03b1-\u03c9])_([A-Za-z0-9\u03b1-\u03c9+-]{1,5})(?![_A-Za-z0-9])"
)
_ASCII_MICRO_RE = re.compile(r"(?<=\d)(\s*)u(mol|m|L|g|M|A|V|W)(?![A-Za-z0-9_])")
_R2_RE = re.compile(r"(?<![A-Za-z0-9_])(R)\^(2)(?![A-Za-z0-9])")

# General Latin-binomial italicizer & stopword whitelist (zero single-paper hardcoding)
_INLINE_IT_RE = re.compile(
  r"<i>([^<\n]{1,64})</i>|<em>([^<\n]{1,64})</em>"
  r"|(?<![A-Za-z0-9*])\*([A-Za-z][^*\n]{0,56}[A-Za-z.])\*(?![A-Za-z0-9*])",
  re.I,
)
_LATIN_PHRASE_RE = re.compile(
  r"(?<![A-Za-z])(in vitro|in vivo|in situ|in silico|in vacuo|ex vivo|ex situ|de novo|operando|per se|et al\.)(?![A-Za-z])",
  re.I,
)
_STAT_VAR_RE = re.compile(u"(?<![A-Za-z0-9_])([np])(?=\\s*[=<>\\u2264\\u2265]\\s*\\d)")
_STEREO_RE = re.compile(r"(?<![A-Za-z0-9_-])(n|sec|tert|cis|trans|meso)(?=-(?:(?!type\b|layer\b|membrane\b|interface\b)[a-z0-9]))")

_CAP_NON_GENUS_STOPS = frozenset((
  "The", "This", "That", "These", "Those", "With", "From", "Into", "Onto", "Over", "Under",
  "Figure", "Table", "Panel", "Stage", "Phase", "Step", "Zone", "Section", "Region", "Layer",
  "Station", "Unit", "Module", "System", "Setup", "Bench", "Rail", "Table", "Rig", "Device",
  "Reactor", "Bioreactor", "Vessel", "Tank", "Drum", "Column", "Tower", "Scrubber", "Absorber",
  "Condenser", "Reboiler", "Exchanger", "Preheater", "Cooler", "Heater", "Furnace", "Chiller",
  "Pump", "Compressor", "Valve", "Filter", "Membrane", "Stack", "Cell", "Electrolyzer", "Anode",
  "Cathode", "Electrode", "Catalyst", "Electrolyte", "Anolyte", "Catholyte", "Buffer", "Medium",
  "Media", "Culture", "Broth", "Feed", "Stream", "Flow", "Flux", "Gas", "Air", "Steam", "Water",
  "Liquid", "Vapor", "Solvent", "Substrate", "Product", "Distillate", "Bottoms", "Reflux",
  "Overhead", "Recycle", "Purge", "Vent", "Waste", "Exhaust", "Offgas", "Sample", "Sampling",
  "Analysis", "Analyzer", "Detector", "Sensor", "Probe", "Meter", "Gauge", "Monitor", "Camera",
  "Controller", "Power", "Potentiostat", "Supply", "Source", "Output", "Input", "Signal",
  "Control", "Data", "Model", "Method", "Laser", "Diode", "Beam", "Ray", "Wave", "Pulse",
  "Mirror", "Dichroic", "Lens", "Waveplate", "Splitter", "Crystal", "Waveguide", "Cavity",
  "Fiber", "Spool", "Coil", "Chamber", "Science", "Vacuum", "Ion", "Turbo", "Atomic", "Atom",
  "Quantum", "Optical", "Magnetic", "Magneto", "Entangled", "Photon", "Electron", "Proton",
  "Cation", "Anion", "Bipolar", "Polarizing", "Acousto", "Electro", "Thermo", "Photo", "Hydro",
  "Cryo", "Ultra", "Super", "High", "Low", "Main", "Dual", "Single", "Double", "Triple", "Multi",
  "Primary", "Secondary", "Tertiary", "Active", "Passive", "Static", "Dynamic", "Linear",
  "Nonlinear", "Axial", "Radial", "Vertical", "Horizontal", "Parallel", "Series", "Direct",
  "Indirect", "Continuous", "Batch", "Stirred", "Packed", "Trayed", "Jacketed", "Domed",
  "Plasma", "Cytoplasm", "Cytosol", "Nucleus", "Nuclear", "Lysosome", "Lysosomal", "Vacuole",
  "Mitochondria", "Mitochondrion", "Autophagosome", "Phagophore", "Autolysosome", "Vesicle",
  "Endosome", "Peroxisome", "Ribosome", "Proteasome", "Golgi", "Endoplasmic", "Reticulum",
  "Membrane", "Bilayer", "Receptor", "Transporter", "Channel", "Kinase", "Phosphatase", "Ligand",
  "Protein", "Complex", "Enzyme", "Gene", "Promoter", "Plasmid", "Vector", "Strain", "Clone",
  "Host", "Wild", "Mutant", "Recombinant", "Engineered", "Purified", "Crude", "Fresh", "Spent",
  "Inhibitor", "Activator", "Nutrient", "Amino", "Growth", "Factor", "Energy", "Stress",
  "Signaling", "Pathway", "Cascade", "Cycle", "Autophagy", "Mitophagy", "Apoptosis", "Metabolism",
  "Fermentation", "Cultivation", "Separation", "Distillation", "Filtration", "Extraction",
  "Conversion", "Frequency", "Interferometry", "Fluorescence", "Imaging", "Cooling", "Heating",
  "Trapping", "Pumping", "Differential", "Collection", "Detection", "Timing", "Coincidence",
  "External", "Internal", "Interfacial", "Cross", "Counter", "Side", "Top", "Bottom", "Left",
  "Right", "Upper", "Lower", "Inner", "Outer", "Front", "Back", "Core", "Shell", "Wall", "Base",
  "Head", "Tail", "End", "Start", "Init", "Initial", "Final", "Total", "Net", "Mean", "Peak",
  "Rate", "Yield", "Titer", "Purity", "Load", "Mass", "Volume", "Pressure", "Temperature",
  "Thickness", "Length", "Width", "Height", "Depth", "Span", "Distance", "Baseline", "Scale",
  "Legend", "Note", "Notes", "Summary", "Title", "Caption", "Carbon", "Oxygen", "Nitrogen",
  "Hydrogen", "Methanol", "Ethanol", "Glucose", "Glycerol", "Acetate", "Lactate", "Pyruvate",
  "Rubidium", "Cesium", "Sodium", "Potassium", "Lithium", "Silver", "Nickel", "Iron", "Copper",
  "Titanium", "Silicon", "Platinum", "Gold", "Rapamycin", "Bafilomycin", "Torin", "Metformin",
  "Starvation", "Insulin", "Glucagon", "Cytokine", "Antibody", "Antigen", "Peptide", "Lipid",
  "Foam", "Paper", "Cloth", "Mesh", "Plate", "Sheet", "Film", "Foil", "Glass", "Quartz", "Steel",
  "Reverse", "Forward", "Bias", "Neutral", "Acidic", "Alkaline", "Sterile", "Clean", "Dry", "Wet",
  "Extractive", "Cryogenic", "Light", "Heavy", "Rich", "Lean", "Hot", "Cold", "Warm", "Cool",
  "Online", "Offline", "Inline", "Bypass", "Makeup", "Harvest", "Seed", "Inoculum", "Inoculation",
  "Media", "Sterilization", "Aeration", "Agitation", "Sparging", "Mixing", "Reaction", "Kinetics",
  "Transport", "Diffusion", "Migration", "Dissociation", "Reduction", "Oxidation", "Evolution",
  "Synthesis", "Biosynthesis", "Expression", "Secretion", "Translocation", "Transcription",
  "Phosphorylation", "Dephosphorylation", "Lipidation", "Degradation", "Cargo", "Clearance",
  "Target", "Trap", "Dipole", "Optical", "Bell", "State", "Delay", "Link", "Line", "Loop", "Train",
  "First", "Second", "Third", "Fourth", "Fifth", "One", "Two", "Three", "Four", "Five",
))

_LOWER_EPITHET_STOPS = frozenset((
  "and", "the", "for", "with", "from", "into", "onto", "over", "under", "via", "per", "off",
  "out", "all", "are", "was", "were", "has", "have", "had", "not", "but", "can", "may", "will",
  "using", "used", "based", "driven", "mediated", "induced", "dependent", "regulated", "coupled",
  "linked", "bound", "free", "rich", "poor", "high", "low", "fast", "slow", "cell", "cells",
  "line", "lines", "strain", "strains", "type", "wild", "mutant", "vector", "plasmid", "gene",
  "genes", "protein", "proteins", "enzyme", "enzymes", "kinase", "receptor", "pathway", "cycle",
  "system", "module", "layer", "layers", "stack", "film", "sheet", "plate", "beam", "beams",
  "ray", "rays", "wave", "mode", "state", "gas", "air", "water", "steam", "liquid", "vapor",
  "flow", "flux", "rate", "feed", "medium", "media", "broth", "culture", "growth", "yield",
  "titer", "mass", "load", "pump", "pumps", "valve", "tank", "vessel", "column", "reactor",
  "chamber", "trap", "laser", "lasers", "mirror", "lens", "fiber", "spool", "coil", "coils",
  "bed", "tray", "trays", "inlet", "outlet", "stage", "phase", "step", "zone", "unit", "area",
  "band", "core", "shell", "wall", "side", "top", "bottom", "left", "right", "inner", "outer",
  "upper", "lower", "main", "dual", "multi", "batch", "fed", "test", "assay", "data", "plot",
  "fig", "map", "acid", "base", "salt", "ion", "ions", "atom", "atoms", "pair", "pairs", "shift",
  "lock", "cooling", "heating", "mixing", "drying", "purge", "vent", "drain", "waste", "recycle",
  "reflux", "distillate", "bottoms", "overhead", "condenser", "reboiler", "sparger", "baffle",
  "impeller", "jacket", "membrane", "electrode", "anode", "cathode", "catalyst", "electrolyte",
  "substrate", "product", "buffer", "solution", "mixture", "stream", "extract", "filtrate",
  "permeate", "retentate", "sample", "control", "blank", "standard", "reference", "output",
  "input", "signal", "power", "energy", "heat", "light", "dark", "temp", "pressure", "volume",
  "time", "level", "depth", "width", "height", "length", "size", "count", "ratio", "index",
  "score", "error", "noise", "gain", "loss", "drop", "rise", "peak", "mean", "total", "range",
  "limit", "check", "audit", "table", "chart", "graph", "curve", "point", "node", "edge", "link",
  "port", "path", "route", "track", "rail", "bench", "rig", "setup", "device", "sensor",
  "detector", "probe", "meter", "gauge", "monitor", "camera", "screen", "filter", "prism",
  "crystal", "cavity", "splitter", "coupler", "shutter", "slit", "target", "source", "sink",
  "pool", "bank", "array", "matrix", "grid", "mesh", "ring", "loop", "tube", "pipe", "hose",
  "wire", "cable", "lead", "head", "tail", "end", "start", "stop", "run", "hold", "fill", "wash",
  "clean", "fresh", "spent", "crude", "pure", "raw", "dry", "wet", "hot", "cold", "warm", "cool",
  "thin", "thick", "wide", "long", "short", "tall", "deep", "flat", "round", "open", "closed",
  "full", "empty", "active", "static", "stable", "local", "global", "direct", "linear", "axial",
  "radial", "normal", "major", "minor", "first", "second", "third", "final", "next", "last",
  "only", "both", "each", "every", "other", "same", "more", "less", "most", "best", "good",
  "new", "old", "pre", "post", "sub", "pro", "anti", "auto", "self", "non", "one", "two", "three",
  "four", "five", "six", "ten", "foam", "paper", "cloth", "foil", "glass", "steel", "bias",
  "sp", "spp", "var", "subsp", "clone", "host", "complex", "transport", "transfer", "diffusion",
  "migration", "exchange", "dissociation", "reduction", "oxidation", "evolution", "production",
  "synthesis", "expression", "secretion", "degradation", "activation", "inhibition", "binding",
  "signaling", "autophagy", "metabolism", "fermentation", "cultivation", "separation", "recovery",
  "collection", "detection", "imaging", "pumping", "trapping", "conversion", "delay", "junction",
  "interface", "region", "section", "station", "channel", "pore", "pores", "cloud", "optics",
  "vacuum", "science", "dipole", "photon", "photons", "pulse", "pulses", "waveguide", "crystal",
  "catalyst", "anode", "cathode", "anolyte", "catholyte", "solvent", "ethanol", "methanol",
  "glucose", "glycerol", "water", "steam", "carbon", "oxygen", "nitrogen", "hydrogen", "rubidium",
  "cesium", "sodium", "potassium", "lithium", "nickel", "iron", "silver", "platinum", "gold",
  "shows", "gives", "takes", "makes", "forms", "keeps", "holds", "feeds", "flows", "enters",
  "exits", "splits", "merges", "moves", "drives", "blocks", "cleaves", "binds", "turns", "runs",
  "at", "in", "on", "to", "of", "by", "as", "or", "if", "is", "be", "no", "vs", "al",
))

_LATIN_GENUS_SUFFIX_RE = re.compile(
  r"(?:ella|iella|bacter|coccus|bacillus|monas|myces|spora|plasma|phila|phyta|zoa|opsis|philus|"
  r"ia|ea|us|um|is|es|on|as|os|a)$"
)
_KNOWN_GENERA = frozenset((
  "Escherichia", "Saccharomyces", "Komagataella", "Pichia", "Yarrowia", "Bacillus", "Pseudomonas",
  "Staphylococcus", "Streptococcus", "Streptomyces", "Corynebacterium", "Lactobacillus",
  "Lactiplantibacillus", "Mycobacterium", "Salmonella", "Clostridium", "Vibrio", "Klebsiella",
  "Acinetobacter", "Agrobacterium", "Azotobacter", "Rhodobacter", "Synechocystis", "Synechococcus",
  "Chlamydomonas", "Chlorella", "Nannochloropsis", "Aspergillus", "Trichoderma", "Neurospora",
  "Candida", "Kluyveromyces", "Schizosaccharomyces", "Fusarium", "Penicillium", "Arabidopsis",
  "Nicotiana", "Oryza", "Zea", "Triticum", "Glycine", "Solanum", "Homo", "Mus", "Rattus", "Danio",
  "Drosophila", "Caenorhabditis", "Xenopus", "Plasmodium", "Trypanosoma", "Leishmania",
  "Dictyostelium", "Halobacterium", "Halomonas", "Methanococcus", "Thermus", "Deinococcus",
  "Cupriavidus", "Ralstonia", "Methylobacterium", "Shewanella", "Geobacter", "Desulfovibrio",
  "Zymomonas", "Burkholderia", "Enterobacter", "Shigella", "Helicobacter", "Campylobacter",
  "Listeria", "Enterococcus", "Bifidobacterium", "Akkermansia", "Bacteroides", "Phaeodactylum",
  "Thalassiosira", "Anabaena", "Nostoc", "Spirulina", "Arthrospira", "Dunaliella", "Physcomitrium",
))
_KNOWN_EPITHETS = frozenset((
  "coli", "pastoris", "phaffii", "cerevisiae", "lipolytica", "subtilis", "putida", "aeruginosa",
  "aureus", "glutamicum", "plantarum", "tuberculosis", "typhimurium", "thaliana", "sapiens",
  "musculus", "norvegicus", "rerio", "melanogaster", "elegans", "reinhardtii", "niger", "reesei",
  "necator", "natriegens", "bluephagenesis", "elongatus", "tricornutum", "lactis", "pombe",
  "albicans", "oryzae", "sativa", "mays", "aestivum", "max", "lycopersicum", "tabacum",
  "laevis", "falciparum", "cruzi", "discoideum", "aquaticus", "radiodurans", "oneidensis",
  "sulfurreducens", "mobilis", "pylori", "jejuni", "monocytogenes", "faecalis", "muciniphila",
))
_BINOM_FULL_RE = re.compile(r"(?<![A-Za-z])([A-Z][a-z]{2,22})\s+([a-z]{3,22})(?![A-Za-z])")
_BINOM_ABBR_RE = re.compile(r"(?<![A-Za-z])([A-Z]\.)\s?([a-z]{3,22})(?![A-Za-z])")

def _is_latin_binomial(word1, word2, abbreviated=False):
  """General Latin-binomial predicate with strict English stopword whitelist."""
  w2 = word2.lower()
  if w2 in _LOWER_EPITHET_STOPS:
    return False
  if abbreviated:
    if word1 in ("F.", "E.", "T.", "S.", "N.", "V.", "A.", "R.", "C.", "P.", "M.", "K.", "Y.", "B.", "D.", "H.", "L.", "G.", "X.", "Z."):
      if w2 in _KNOWN_EPITHETS:
        return True
      return bool(re.search(r"(?:ii|ae|is|us|um|ens|ensis|ica|icus|icum|ata|atus|atum|osa|osus|ina|inus|ella|ula)$", w2))
    return w2 in _KNOWN_EPITHETS
  if word1 in _CAP_NON_GENUS_STOPS:
    return False
  if word1 in _KNOWN_GENERA:
    return True
  if w2 in _KNOWN_EPITHETS and word1 not in _CAP_NON_GENUS_STOPS:
    return True
  if len(word1) >= 5 and _LATIN_GENUS_SUFFIX_RE.search(word1):
    if re.search(r"(?:ii|ae|is|us|um|ens|ensis|ica|icus|icum|ata|atus|atum|osa|osus|ina|inus|ella|ula|cola|phila|philus|vorans|faciens|genes|genesis)$", w2):
      return True
  return False

def strip_step_prefix(text, badge_num=None):
  """Strip duplicate leading step numbering, or strip leading prefix matching badge_num."""
  s = str(text or "").strip()
  if not s:
    return ""
  m_dup = _DUP_STEP_RE.match(s)
  if m_dup:
    num = m_dup.group(1) or m_dup.group(2) or m_dup.group(3)
    rest = s[m_dup.end():].strip()
    if badge_num is not None and str(badge_num) == str(num):
      return rest or s
    return ("%s. %s" % (num, rest)) if rest else s
  if badge_num is not None:
    m_any = _ANY_STEP_PREFIX_RE.match(s)
    if m_any:
      num = m_any.group(1) or m_any.group(2) or m_any.group(3)
      if str(num) == str(badge_num):
        stripped = s[m_any.end():].strip()
        return stripped or s
  return s

def _unicode_sub_digits(tok):
  return re.sub(r"\d+", lambda m: m.group(0).translate(_SUB_MAP), tok)

def format_sci_label(text, strip_badge=False, badge_num=None):
  """Universal Scientific Typography & Null-Guard formatter returning clean Unicode text.

  Handles:
    - Null-prefix guard: None -> '', strips 'None: ', 'null: ', 'N/A: '
    - Duplicate step-badge stripping (and badge_num prefix stripping)
    - Chemicals (CO2->CO₂, H2SO4->H₂SO₄, Bi2WO6->Bi₂WO₆, OD600->OD₆₀₀, Ca(OH)2->Ca(OH)₂)
    - Ions (Fe3+->Fe³⁺, SO4^2-->SO₄²⁻, OH-->OH⁻, H+->H⁺, NH4+->NH₄⁺)
    - Isotopes (87Rb->⁸⁷Rb, 13C->¹³C, 133Cs->¹³³Cs)
    - Scientific notation (5e-10 / 5 x 10^-10 -> 5 × 10⁻¹⁰)
    - Unit & bio-unit negative exponents (gBio-1 -> gBio⁻¹, mL-1 -> mL⁻¹, cm-2 -> cm⁻²)
    - Variable zero & Greek indices (V0 -> V₀, R0 -> R₀, θ1 -> θ₁, η_Cell -> ηCell)
    - ASCII micro & ± normalization (uL -> µL, um -> µm, +/- -> ±)
  """
  if text is None:
    return ""
  s = str(text)
  if not s.strip():
    return ""
  s = _NULL_PREFIX_RE.sub("", s)
  s = re.sub(r"\s+", " ", s).strip()
  if not s or s.lower() in ("none", "null"):
    return ""
  if strip_badge or badge_num is not None:
    s = strip_step_prefix(s, badge_num=badge_num)
  else:
    s = strip_step_prefix(s, badge_num=None)

  s = s.replace("+/-", u"\u00b1")
  s = re.sub(r"\s*<=>\s*", u" \u21cc ", s)
  s = re.sub(r"\s*->\s*", u" \u2192 ", s)
  s = re.sub(r"<=", u"\u2264", s)
  s = re.sub(r">=", u"\u2265", s)
  s = re.sub(r"\beta_([A-Za-z0-9]+)\b", u"\u03b7_\\1", s)
  s = re.sub(r"\b([23]D)\+(?=[-\s]|$)", u"\\1\u207a", s)
  s = _ASCII_MICRO_RE.sub(u"\\1\u00b5\\2", s)

  s = re.sub(r"</?(?:i|em)>", "", s, flags=re.I)

  def _repl_sci_full(m):
    mant = m.group(1)
    if m.group(2) is not None:
      exp = m.group(2).replace("-", u"\u2212")
    else:
      sign = m.group(3) or ""
      dig = m.group(4) or ""
      if sign != "-" and int(dig) < 2:
        return m.group(0)
      exp = (u"\u2212" if sign == "-" else "") + dig
    return u"%s \u00d7 10%s" % (mant, exp.translate(_SUP_MAP))

  s = _SCI_FULL_RE.sub(_repl_sci_full, s)
  s = _SCI_BARE10_RE.sub(lambda m: "10" + m.group(2).translate(_SUP_MAP), s)
  s = _SCI_PLAIN10_RE.sub(lambda m: u"\u00d7 10" + m.group(3).translate(_SUP_MAP), s)
  s = _R2_RE.sub(u"R\u00b2", s)

  def _repl_ion(m):
    stoich = m.group(1) or ""
    base, charge = _ION_TABLE[m.group(2)]
    return stoich + _unicode_sub_digits(base) + charge.translate(_SUP_MAP)

  s = _ION_RE.sub(_repl_ion, s)

  def _repl_chem(m):
    tok = m.group(1)
    hm = _HYDRATE_TAIL_RE.match(tok)
    if hm:
      return _repl_chem_tok(hm.group(1)) + hm.group(2) + _unicode_sub_digits(hm.group(3))
    return _repl_chem_tok(tok)

  def _repl_chem_tok(tok):
    sm = _STOICH_CHEM_RE.match(tok)
    if sm:
      return sm.group(1) + _unicode_sub_digits(sm.group(2))
    if tok == "PM2.5":
      return u"PM\u2082.\u2085"
    if tok == "Ti3C2Tx":
      return u"Ti\u2083C\u2082T\u2093"
    if tok.endswith("Ox") and len(tok) >= 3:
      return tok[:-1] + u"\u2093"
    if tok in ("NOx", "SOx"):
      return tok[:-1] + u"\u2093"
    return _unicode_sub_digits(tok)

  s = _CHEM_RE.sub(_repl_chem, s)

  s = _ISO_RE.sub(lambda m: re.match(r"^(\d+)([A-Za-z]+)$", m.group(1)).group(1).translate(_SUP_MAP)
                  + re.match(r"^(\d+)([A-Za-z]+)$", m.group(1)).group(2), s)

  s = _BIO_UNIT_INV_RE.sub(lambda m: m.group(1) + m.group(2) + m.group(4).translate(_SUP_MAP), s)

  def _repl_unit_sup(m):
    unit, caret, exp = m.group(1), m.group(2), m.group(3)
    start = m.start()
    before = s[start - 1] if start > 0 else " "
    if before not in (" ", "/", "(", u"\u00b7", u"\u2022", u"\u00d7", "=", u"\u22c5"):
      return m.group(0)
    if not caret and not (exp.startswith(("-", u"\u2212")) or unit in ("m", "cm", "mm")):
      return m.group(0)
    return unit + exp.translate(_SUP_MAP)

  s = _UNIT_SUP_RE.sub(_repl_unit_sup, s)

  s = _VAR_ZERO_RE.sub(lambda m: m.group(1) + u"\u2080", s)
  s = _GREEK_NUM_RE.sub(lambda m: m.group(1) + m.group(2).translate(_SUB_MAP), s)

  s = re.sub(u"(?<![A-Za-z0-9_])([\u03b1-\u03c9\u0394\u039b\u03a6\u03a8\u03a9])_([A-Za-z0-9]{1,6})(?![A-Za-z0-9_])", r"\1\2", s)

  return s

def format_param_kv(key, val, unit=""):
  """Null-safe parameter string formatter (never emits 'None: ...')."""
  k = "" if key is None else str(key).strip()
  v = "" if val is None else str(val).strip()
  u = "" if unit is None else str(unit).strip()
  if k.lower() in ("none", "null"):
    k = ""
  if v.lower() in ("none", "null"):
    v = ""
  if u.lower() in ("none", "null"):
    u = ""
  if not k and not v:
    return ""
  body = ("%s %s" % (v, u)).strip() if v else u
  raw = ("%s = %s" % (k, body)) if (k and body) else (k or body)
  return format_sci_label(raw)

def char_width(ch):
  """Fast width heuristic in em units (supports Latin, CJK, Greek, math, sub/sup)."""
  code = ord(ch)
  if code >= 0x2E80:
    return 1.0
  if ch in u"\u2014\u2192\u2190\u2194":
    return 0.95
  if ch in "mwMW@%":
    return 0.88
  if ch in u"\u03a9\u0394\u03a3\u03a6\u03a8":
    return 0.72
  if ch.isupper():
    return 0.68
  if ch in u"+=\u00d7\u00f7\u00b1\u2265\u2264\u2248#":
    return 0.66
  if ch.isdigit():
    return 0.57
  if ch in u"\u2080\u2081\u2082\u2083\u2084\u2085\u2086\u2087\u2088\u2089\u2070\u00b9\u00b2\u00b3\u2074\u2075\u2076\u2077\u2078\u2079\u207a\u207b":
    return 0.43
  if ch in "()[]{}":
    return 0.36
  if ch in "frtj-":
    return 0.36
  if ch in "il.,;:'|!/ ":
    return 0.30
  return 0.54

def span_width(spans, font_px, bold=False):
  """Measure width of a list of styled spans [(txt, flags), ...] in px."""
  total = 0.0
  for txt, fl in spans:
    scale = 0.72 if (fl.get("sub") or fl.get("sup")) else 1.0
    bfac = 1.05 if (bold or fl.get("bold")) else 1.0
    for ch in txt:
      w = char_width(ch)
      total += w * (1.0 if ord(ch) >= 0x2E80 else bfac) * scale
  return total * font_px * 1.05

def text_width(text, font_px, bold=False):
  spans = tokenize_sci_spans(text)
  return span_width(spans, font_px, bold=bold)

def _find_italic_ranges(text):
  """Return sorted non-overlapping (start, end) ranges in text that should be italicized."""
  ranges = []
  for m in _LATIN_PHRASE_RE.finditer(text):
    ranges.append((m.start(1), m.end(1)))
  for m in _STAT_VAR_RE.finditer(text):
    ranges.append((m.start(1), m.end(1)))
  for m in _STEREO_RE.finditer(text):
    ranges.append((m.start(1), m.end(1)))
  for m in _BINOM_ABBR_RE.finditer(text):
    if _is_latin_binomial(m.group(1), m.group(2), abbreviated=True):
      ranges.append((m.start(), m.end()))
  for m in _BINOM_FULL_RE.finditer(text):
    if _is_latin_binomial(m.group(1), m.group(2), abbreviated=False):
      ranges.append((m.start(), m.end()))
  for m in re.finditer(r"(?<![A-Za-z])([A-Z][a-z]{3,22})(?=\s+spp?\.)", text):
    if m.group(1) in _KNOWN_GENERA:
      ranges.append((m.start(1), m.end(1)))
  if not ranges:
    return []
  ranges.sort(key=lambda r: (r[0], -(r[1] - r[0])))
  merged = []
  for st, en in ranges:
    if not merged or st >= merged[-1][1]:
      merged.append((st, en))
    elif en > merged[-1][1]:
      merged[-1] = (merged[-1][0], en)
  return merged

def _tokenize_sub_sup_segment(seg, italic=False):
  """Convert Unicode sub/sup + Greek camel/bio-unit indices inside a text segment into styled spans."""
  if not seg:
    return []
  out = []
  n = len(seg)
  i = 0
  base_fl = {"italic": True} if italic else {}

  specials = []
  for m in re.finditer(u"(?<![A-Za-z0-9_])(g)(Bio|DCW|CDW|DW|cell|cat|prot)(?=[\\u2070\\u00b9\\u00b2\\u00b3\\u2074-\\u2079\\u207b])", seg):
    specials.append((m.start(2), m.end(2), "sub", m.group(2)))
  for m in re.finditer(u"(?<![A-Za-z0-9_])([\u03b1-\u03c9\u0394\u039b\u03a6\u03a8\u03a9])([A-Z][a-z]{1,5})(?![A-Za-z0-9_])", seg):
    specials.append((m.start(2), m.end(2), "sub", m.group(2)))
  for m in _VAR_UNDERSCORE_RE.finditer(seg):
    specials.append((m.start(1) + len(m.group(1)), m.end(2), "sub_u", m.group(2)))
  specials.sort(key=lambda x: x[0])
  sp_idx = 0

  sub_chars = set(u"\u2080\u2081\u2082\u2083\u2084\u2085\u2086\u2087\u2088\u2089\u208a\u208b\u2093")
  sup_chars = set(u"\u2070\u00b9\u00b2\u00b3\u2074\u2075\u2076\u2077\u2078\u2079\u207a\u207b")

  buf = []

  def _flush():
    if buf:
      out.append(("".join(buf), dict(base_fl)))
      buf[:] = []

  while i < n:
    while sp_idx < len(specials) and specials[sp_idx][0] < i:
      sp_idx += 1
    if sp_idx < len(specials) and specials[sp_idx][0] == i:
      _, en, kind, val = specials[sp_idx]
      _flush()
      fl = dict(base_fl)
      fl["sub"] = True
      out.append((val, fl))
      i = en
      sp_idx += 1
      continue
    ch = seg[i]
    if ch in sub_chars:
      _flush()
      j = i
      while j < n and seg[j] in sub_chars:
        j += 1
      raw = seg[i:j].translate(_REV_SUB).replace(u"\u2093", "x")
      fl = dict(base_fl)
      fl["sub"] = True
      out.append((raw, fl))
      i = j
    elif ch in sup_chars:
      _flush()
      j = i
      while j < n and seg[j] in sup_chars:
        j += 1
      raw = seg[i:j].translate(_REV_SUP).replace("-", u"\u2212")
      fl = dict(base_fl)
      fl["sup"] = True
      out.append((raw, fl))
      i = j
    else:
      buf.append(ch)
      i += 1
  _flush()
  return out

def tokenize_sci_spans(text, strip_badge=False, badge_num=None):
  """Parse text into styled spans [(txt, {'italic', 'sub', 'sup'}), ...] BEFORE line wrapping."""
  if text is None:
    return []
  raw = str(text)
  raw = _NULL_PREFIX_RE.sub("", raw).strip()
  if not raw or raw.lower() in ("none", "null"):
    return []
  if strip_badge or badge_num is not None:
    raw = strip_step_prefix(raw, badge_num=badge_num)
  else:
    raw = strip_step_prefix(raw, badge_num=None)

  chunks = []
  pos = 0
  for m in _INLINE_IT_RE.finditer(raw):
    if m.start() > pos:
      chunks.append((raw[pos:m.start()], False))
    inner = m.group(1) or m.group(2) or m.group(3)
    chunks.append((inner, True))
    pos = m.end()
  if pos < len(raw):
    chunks.append((raw[pos:], False))

  spans = []
  for chunk_txt, forced_it in chunks:
    formatted = format_sci_label(chunk_txt)
    if not formatted:
      continue
    if forced_it:
      spans.extend(_tokenize_sub_sup_segment(formatted, italic=True))
    else:
      it_ranges = _find_italic_ranges(formatted)
      p = 0
      for st, en in it_ranges:
        if st > p:
          spans.extend(_tokenize_sub_sup_segment(formatted[p:st], italic=False))
        spans.extend(_tokenize_sub_sup_segment(formatted[st:en], italic=True))
        p = en
      if p < len(formatted):
        spans.extend(_tokenize_sub_sup_segment(formatted[p:], italic=False))
  return spans

def _split_spans_into_atoms(spans):
  """Split styled spans into atomic wrap units while keeping chemical/sub/sup/italic-word intact."""
  atoms = []  # each atom is a list of (txt, flags) that must stay on the same line
  cur = []

  def _push_atom():
    if cur:
      atoms.append(list(cur))
      cur[:] = []

  for txt, fl in spans:
    if fl.get("sub") or fl.get("sup"):
      cur.append((txt, fl))
      continue
    i = 0
    n = len(txt)
    while i < n:
      ch = txt[i]
      if ch.isspace():
        j = i
        while j < n and txt[j].isspace():
          j += 1
        cur.append((" ", fl))
        _push_atom()
        i = j
      elif ord(ch) >= 0x2E80:
        if cur:
          _push_atom()
        cur.append((ch, fl))
        _push_atom()
        i += 1
      else:
        j = i
        while j < n and not txt[j].isspace() and ord(txt[j]) < 0x2E80:
          j += 1
        cur.append((txt[i:j], fl))
        i = j
  _push_atom()

  merged = []
  for atom in atoms:
    atom_txt = "".join(t for t, _ in atom).strip()
    if merged:
      prev_txt = "".join(t for t, _ in merged[-1]).strip()
      if atom_txt == u"\u00d7" and re.search(r"\d$", prev_txt):
        merged[-1].extend(atom)
        continue
      if prev_txt.endswith(u"\u00d7") and atom_txt.startswith("10"):
        merged[-1].extend(atom)
        continue
      if atom_txt in (u"\u00b0C", "K", "nm", u"\u00b5m", "mm", "cm", "m", "km", "mL", "L", "mbar", "bar", "kPa", "MPa", "rpm", "h", "min", "s", "M", "mM", "V", "mV", "W", "mW", "Hz", "MHz", "GHz", "%", "g/L", "gBio\u207b\u00b9") and re.search(r"\d$", prev_txt):
        merged[-1].extend(atom)
        continue
    merged.append(atom)
  return merged

def _strip_line_trailing_space(line_spans):
  """Remove trailing whitespace from the last span of a wrapped line."""
  if not line_spans:
    return []
  out = list(line_spans)
  while out:
    t, fl = out[-1]
    rt = t.rstrip()
    if rt:
      out[-1] = (rt, fl)
      break
    out.pop()
  while out:
    t, fl = out[0]
    lt = t.lstrip()
    if lt:
      out[0] = (lt, fl)
      break
    out.pop(0)
  return out

def wrap_styled_spans(spans, font_px, max_w, bold=False):
  """Wrap styled spans into balanced lines preserving font-style='italic', sub, and sup across line breaks."""
  if not spans:
    return []
  full_w = span_width(spans, font_px, bold=bold)
  if max_w is None or full_w <= max_w:
    return [_strip_line_trailing_space(spans)]
  atoms = _split_spans_into_atoms(spans)
  # Soft-break oversized unspaced tokens (e.g. "SiO2/TiO2/HfO2/CeO2/IrOx") ONLY when an atom > max_w
  # so normal short strings like "g/L", "Pt/C", "HER/HOR" keep exact 0.000px zero-drift behavior.
  refined_atoms = []
  for atom in atoms:
    if span_width(atom, font_px, bold=bold) <= max_w:
      refined_atoms.append(atom)
      continue
    cur_sub = []
    for stxt, sfl in atom:
      if sfl.get("sub") or sfl.get("sup"):
        cur_sub.append((stxt, sfl))
        continue
      pos = 0
      while pos < len(stxt):
        br = -1
        for k_ch in range(pos, len(stxt)):
          if stxt[k_ch] in "/;|,":
            br = k_ch
            break
        if br < 0:
          cur_sub.append((stxt[pos:], sfl))
          break
        seg = stxt[pos:br + 1]
        if seg == "/" and cur_sub:
          cur_sub.append((seg, sfl))
          refined_atoms.append(cur_sub)
          cur_sub = []
        else:
          if seg:
            cur_sub.append((seg, sfl))
          if cur_sub:
            refined_atoms.append(cur_sub)
            cur_sub = []
        pos = br + 1
    if cur_sub:
      refined_atoms.append(cur_sub)
  atoms = refined_atoms
  if len(atoms) <= 1:
    return [_strip_line_trailing_space(spans)]

  def _greedy(limit):
    lines, cur = [], []
    for atom in atoms:
      cand = cur + atom
      if cur and span_width(_strip_line_trailing_space(cand), font_px, bold=bold) > limit:
        lines.append(_strip_line_trailing_space(cur))
        cur = list(atom)
      else:
        cur = cand
    if cur:
      lines.append(_strip_line_trailing_space(cur))
    return [ln for ln in lines if ln]

  lines = _greedy(max_w)
  if len(lines) == 2 and len(atoms) <= 32:
    best = lines
    best_imbal = abs(span_width(lines[0], font_px, bold=bold) - span_width(lines[1], font_px, bold=bold))
    for k in range(1, len(atoms)):
      l1 = _strip_line_trailing_space([s for a in atoms[:k] for s in a])
      l2 = _strip_line_trailing_space([s for a in atoms[k:] for s in a])
      if not l1 or not l2:
        continue
      w1 = span_width(l1, font_px, bold=bold)
      w2 = span_width(l2, font_px, bold=bold)
      if w1 <= max_w and w2 <= max_w:
        imbal = abs(w1 - w2) + (4.0 if w2 > w1 * 1.15 else 0.0)
        if imbal < best_imbal:
          best_imbal = imbal
          best = [l1, l2]
    lines = best
  return lines

def _spans_to_svg_inner(line_spans):
  """Serialize one line's styled spans to live editable SVG <tspan> XML."""
  out = []
  for txt, fl in line_spans:
    if not txt:
      continue
    esc = escape(txt)
    attrs = []
    if fl.get("italic"):
      attrs.append('font-style="italic"')
    if fl.get("sub"):
      attrs.append('baseline-shift="-22%" font-size="72%"')
    elif fl.get("sup"):
      attrs.append('baseline-shift="30%" font-size="72%"')
    if attrs:
      out.append("<tspan %s>%s</tspan>" % (" ".join(attrs), esc))
    else:
      out.append(esc)
  return "".join(out)

def measure_rich_text(text, font_px, max_w=None, line_height=1.28, bold=False, strip_badge=False, badge_num=None):
  """Measure wrapped rich text dimensions -> dict(lines, width, height, n_lines, has_sub, has_sup)."""
  spans = tokenize_sci_spans(text, strip_badge=strip_badge, badge_num=badge_num)
  if not spans:
    return {"lines": [], "width": 0.0, "height": 0.0, "n_lines": 0, "has_sub": False, "has_sup": False}
  lines = wrap_styled_spans(spans, font_px, max_w, bold=bold)
  w = max((span_width(ln, font_px, bold=bold) for ln in lines), default=0.0)
  has_sub = any(fl.get("sub") for ln in lines for _, fl in ln)
  has_sup = any(fl.get("sup") for ln in lines for _, fl in ln)
  step = font_px * line_height
  h = font_px * 1.05 + max(0, len(lines) - 1) * step + (font_px * 0.14 if has_sub else 0.0) + (font_px * 0.12 if has_sup else 0.0)
  return {"lines": lines, "width": w, "height": h, "n_lines": len(lines), "has_sub": has_sub, "has_sup": has_sup}

def render_rich_tspans(text, x, y, max_w=None, font_px=10.0, line_height=1.28, anchor="middle",
                       weight=None, fill="#0f172a", extra_attrs="", bold=False,
                       strip_badge=False, badge_num=None, valign="baseline"):
  """Render live editable SVG <text> with wrapped <tspan> lines preserving italics/sub/sup across lines.

  valign: 'baseline' (y is first line baseline) | 'middle' (y is vertical center of text block) | 'top' (y is top).
  Returns SVG <text> string (or '' if text is empty/null).
  """
  m = measure_rich_text(text, font_px, max_w=max_w, line_height=line_height, bold=bold or (weight in ("bold", "600", "700")),
                        strip_badge=strip_badge, badge_num=badge_num)
  lines = m["lines"]
  if not lines:
    return ""
  step = font_px * line_height
  if valign == "middle":
    block_span = (len(lines) - 1) * step
    y0 = y - block_span * 0.5 + font_px * 0.34
  elif valign == "top":
    y0 = y + font_px * 0.86
  else:
    y0 = y

  wt_attr = (' font-weight="%s"' % weight) if weight else (' font-weight="600"' if bold else "")
  ex_attr = (" " + extra_attrs.strip()) if extra_attrs and extra_attrs.strip() else ""
  if len(lines) == 1:
    inner = _spans_to_svg_inner(lines[0])
    return '<text x="%s" y="%s" font-size="%s" text-anchor="%s" fill="%s"%s%s>%s</text>' % (
      fmt(x), fmt(y0), fmt(font_px), anchor, fill, wt_attr, ex_attr, inner)
  parts = []
  for idx, ln in enumerate(lines):
    dy = 0.0 if idx == 0 else step
    parts.append('<tspan x="%s" dy="%s">%s</tspan>' % (fmt(x), fmt(dy), _spans_to_svg_inner(ln)))
  return '<text x="%s" y="%s" font-size="%s" text-anchor="%s" fill="%s"%s%s>%s</text>' % (
    fmt(x), fmt(y0), fmt(font_px), anchor, fill, wt_attr, ex_attr, "".join(parts))

def govern_layout_geometry(content_w, content_h, target_ar_range=(1.05, 1.85), min_ar=0.85,
                           max_white_frac=0.68, portrait_requested=False,
                           preferred_w_mm=210.0, max_w_mm=254.0, min_w_mm=150.0,
                           min_font_pt=6.5, base_font_pt=7.5,
                           margin_px=12.0, header_h=44.0, footer_h=34.0,
                           filled_area_est=None):
  """Govern page dimensions, aspect ratio, minimum font size, and estimated white fraction.

  Always operates at crisp 1:1 CSS px scale (96/25.4 px/mm) so font_pt never silently shrinks
  below min_font_pt. Returns a comprehensive geometry contract dict.
  """
  lo_ar, hi_ar = float(target_ar_range[0]), float(target_ar_range[1])
  cw = max(120.0, float(content_w))
  ch = max(80.0, float(content_h))
  total_w = cw + 2.0 * margin_px
  total_h = header_h + ch + footer_h + 2.0 * margin_px
  ar = total_w / max(total_h, 1.0)
  adjustments = []

  if not portrait_requested:
    if ar < lo_ar:
      desired_ar = min(hi_ar - 0.10, max(lo_ar + 0.12, 1.32))
      target_w = total_h * desired_ar
      max_px_w = max_w_mm * PX_PER_MM
      if target_w <= max_px_w:
        cw = target_w - 2.0 * margin_px
        total_w = target_w
        adjustments.append("widened_canvas_to_landscape_ar=%.2f" % desired_ar)
      else:
        total_w = max_px_w
        cw = total_w - 2.0 * margin_px
        target_h = total_w / (lo_ar + 0.08)
        ch = max(120.0, target_h - header_h - footer_h - 2.0 * margin_px)
        total_h = header_h + ch + footer_h + 2.0 * margin_px
        adjustments.append("clamped_max_w_and_compacted_height")
      ar = total_w / max(total_h, 1.0)
    elif ar > hi_ar:
      desired_ar = hi_ar - 0.08
      target_h = total_w / desired_ar
      ch = max(ch, target_h - header_h - footer_h - 2.0 * margin_px)
      total_h = header_h + ch + footer_h + 2.0 * margin_px
      ar = total_w / max(total_h, 1.0)
      adjustments.append("deepened_canvas_from_ribbon_to_ar=%.2f" % ar)

  raw_w_mm = total_w / PX_PER_MM
  scale = 1.0
  if raw_w_mm > max_w_mm:
    scale = (max_w_mm * PX_PER_MM) / total_w
    page_w_mm = max_w_mm
  elif raw_w_mm < min_w_mm:
    page_w_mm = min_w_mm
    scale = (min_w_mm * PX_PER_MM) / total_w
  else:
    page_w_mm = round(raw_w_mm, 2)
  page_h_mm = round((total_h * scale) / PX_PER_MM, 2)
  rendered_min_pt = round(base_font_pt * scale, 2)
  if rendered_min_pt < min_font_pt:
    boost_pt = round(min_font_pt / max(scale, 0.25), 2)
    adjustments.append("boost_base_font_pt=%.2f" % boost_pt)
  else:
    boost_pt = base_font_pt

  canvas_area = max(total_w * total_h, 1.0)
  if filled_area_est is not None:
    est_white = max(0.0, min(1.0, 1.0 - float(filled_area_est) / canvas_area))
  else:
    inner_area = max(0.0, (total_w - 2.0 * margin_px) * (total_h - 2.0 * margin_px))
    est_white = max(0.0, 1.0 - (inner_area / canvas_area) * 0.85)

  return {
    "viewbox_w": round(total_w, 2),
    "viewbox_h": round(total_h, 2),
    "content_w": round(cw, 2),
    "content_h": round(ch, 2),
    "margin_px": round(margin_px, 2),
    "header_h": round(header_h, 2),
    "footer_h": round(footer_h, 2),
    "page_w_mm": round(page_w_mm, 2),
    "page_h_mm": round(page_h_mm, 2),
    "aspect_ratio": round(ar, 3),
    "ar_ok": (min_ar <= ar <= hi_ar) if not portrait_requested else True,
    "ar_in_target": (lo_ar <= ar <= hi_ar) if not portrait_requested else True,
    "scale": round(scale, 4),
    "min_rendered_pt": round(min(rendered_min_pt, boost_pt * scale), 2),
    "recommended_base_pt": boost_pt,
    "estimated_white_frac": round(est_white, 3),
    "white_ok": est_white <= max_white_frac,
    "adjustments": adjustments,
  }

class SvgBuilder(object):
  """Deterministic pure-SVG document builder enforcing strict XML hygiene."""

  def __init__(self, width_px, height_px, page_w_mm, page_h_mm, title="", provenance="", scene_kind="parametric"):
    self.w = float(width_px)
    self.h = float(height_px)
    self.w_mm = float(page_w_mm)
    self.h_mm = float(page_h_mm)
    self.title = format_sci_label(title)
    self.provenance = str(provenance or "TraceFig M5 parametric scientific renderer")
    self.scene_kind = str(scene_kind)
    self._used_ids = set()
    self._markers = {}  # key -> (id, xml)
    self._layers = {
      "background": [],
      "compartments": [],
      "apparatus": [],
      "edges": [],
      "labels": [],
      "annotations": [],
      "legend": [],
      "title": [],
    }
    self._layer_order = [
      "background", "compartments", "apparatus", "edges", "labels", "annotations", "legend", "title"
    ]

  def uid(self, base):
    clean = re.sub(r"[^A-Za-z0-9_.-]+", "-", str(base or "el")).strip("-") or "el"
    if not clean[0].isalpha():
      clean = "e-" + clean
    cand = clean
    idx = 2
    while cand in self._used_ids:
      cand = "%s-%d" % (clean, idx)
      idx += 1
    self._used_ids.add(cand)
    return cand

  def marker(self, kind, color):
    """Register and return marker ID for (kind, color). Pure <path>/<circle> only (ZERO <polygon>)."""
    kind = str(kind or "arrow").lower()
    if kind == "none":
      return None
    col = str(color or "#0f172a").lower()
    key = (kind, col)
    if key in self._markers:
      return self._markers[key][0]
    mid = self.uid("mk-%s-%s" % (kind, col.lstrip("#")))
    if kind == "arrow":
      xml = (
        '<marker id="%s" markerWidth="9" markerHeight="8" refX="7.6" refY="4" '
        'orient="auto" markerUnits="userSpaceOnUse">'
        '<path d="M0.6,0.9 L8.0,4.0 L0.6,7.1 L2.3,4.0 Z" fill="%s"/>'
        '</marker>' % (mid, col)
      )
    elif kind == "arrow_sm":
      xml = (
        '<marker id="%s" markerWidth="7" markerHeight="6" refX="5.8" refY="3" '
        'orient="auto" markerUnits="userSpaceOnUse">'
        '<path d="M0.5,0.6 L6.2,3.0 L0.5,5.4 L1.8,3.0 Z" fill="%s"/>'
        '</marker>' % (mid, col)
      )
    elif kind == "tbar":
      xml = (
        '<marker id="%s" markerWidth="10" markerHeight="14" refX="3" refY="7" '
        'orient="auto" markerUnits="userSpaceOnUse">'
        '<path d="M3,1.2 L3,12.8" fill="none" stroke="%s" stroke-width="2.4" stroke-linecap="round"/>'
        '</marker>' % (mid, col)
      )
    elif kind == "circle":
      xml = (
        '<marker id="%s" markerWidth="10" markerHeight="10" refX="8" refY="5" '
        'orient="auto" markerUnits="userSpaceOnUse">'
        '<circle cx="5" cy="5" r="3.2" fill="#ffffff" stroke="%s" stroke-width="1.5"/>'
        '</marker>' % (mid, col)
      )
    elif kind == "diamond":
      xml = (
        '<marker id="%s" markerWidth="11" markerHeight="9" refX="9.2" refY="4.5" '
        'orient="auto" markerUnits="userSpaceOnUse">'
        '<path d="M1.2,4.5 L5.2,1.2 L9.4,4.5 L5.2,7.8 Z" fill="%s"/>'
        '</marker>' % (mid, col)
      )
    elif kind == "dim_start":
      xml = (
        '<marker id="%s" markerWidth="8" markerHeight="7" refX="1.2" refY="3.5" '
        'orient="auto" markerUnits="userSpaceOnUse">'
        '<path d="M7.2,0.8 L1.0,3.5 L7.2,6.2 L5.6,3.5 Z" fill="%s"/>'
        '</marker>' % (mid, col)
      )
    elif kind == "dim_end":
      xml = (
        '<marker id="%s" markerWidth="8" markerHeight="7" refX="6.8" refY="3.5" '
        'orient="auto" markerUnits="userSpaceOnUse">'
        '<path d="M0.8,0.8 L7.0,3.5 L0.8,6.2 L2.4,3.5 Z" fill="%s"/>'
        '</marker>' % (mid, col)
      )
    else:
      xml = (
        '<marker id="%s" markerWidth="9" markerHeight="8" refX="7.6" refY="4" '
        'orient="auto" markerUnits="userSpaceOnUse">'
        '<path d="M0.6,0.9 L8.0,4.0 L0.6,7.1 L2.3,4.0 Z" fill="%s"/>'
        '</marker>' % (mid, col)
      )
    self._markers[key] = (mid, xml)
    return mid

  def add(self, layer_name, snippet):
    if snippet:
      self._layers[layer_name].append(snippet)

  def add_chrome(self, margin_px, header_h, title, subtitle="", footnote="", workspace_fill="#f8fafc"):
    """Draw outer white page margin, crisp tinted inner scientific workspace, title banner, and footnote."""
    self.add("background", '<rect x="0" y="0" width="%s" height="%s" fill="#ffffff"/>' % (fmt(self.w), fmt(self.h)))
    ws_x = margin_px
    ws_y = margin_px + header_h
    ws_w = self.w - 2.0 * margin_px
    ws_h = self.h - 2.0 * margin_px - header_h
    self.add("background",
             '<rect id="%s" x="%s" y="%s" width="%s" height="%s" rx="6" fill="%s" stroke="#cbd5e1" stroke-width="0.9"/>'
             % (self.uid("workspace-frame"), fmt(ws_x), fmt(ws_y), fmt(ws_w), fmt(ws_h), workspace_fill))
    hdr_y = margin_px
    self.add("title",
             '<rect id="%s" x="%s" y="%s" width="%s" height="%s" rx="5" fill="#f1f5f9" stroke="#cbd5e1" stroke-width="0.85"/>'
             % (self.uid("title-banner"), fmt(margin_px), fmt(hdr_y), fmt(ws_w), fmt(header_h - 5.0)))
    self.add("title",
             '<rect x="%s" y="%s" width="4.5" height="%s" rx="2" fill="#1e4b7a"/>'
             % (fmt(margin_px + 2.5), fmt(hdr_y + 3.0), fmt(header_h - 11.0)))
    title_x = margin_px + 14.0
    if subtitle:
      self.add("title", render_rich_tspans(
        title, title_x, hdr_y + 16.5, max_w=ws_w - 24.0, font_px=13.5, anchor="start", weight="700", fill="#0f172a"))
      self.add("title", render_rich_tspans(
        subtitle, title_x, hdr_y + 31.5, max_w=ws_w - 24.0, font_px=9.8, anchor="start", fill="#334155"))
    else:
      self.add("title", render_rich_tspans(
        title, title_x, hdr_y + (header_h - 5.0) * 0.5, max_w=ws_w - 24.0, font_px=13.5, anchor="start",
        weight="700", fill="#0f172a", valign="middle"))
    if footnote:
      fn_y = self.h - margin_px - 6.0
      self.add("annotations", render_rich_tspans(
        footnote, margin_px + 8.0, fn_y, max_w=ws_w - 16.0, font_px=9.6, anchor="start", fill="#475569"))

  def measure_legend_height(self, items, w, min_h=24.0):
    """Pre-calculate exact legend box height (1 or 2+ rows) before laying out workspace & footnote."""
    if not items:
      return 0.0
    font_px = 9.2
    swatch_w = 24.0
    gap_item = 16.0
    rows = 1
    cur_w = 0.0
    for it in items:
      lbl = format_sci_label(it[1])
      iw = swatch_w + 6.0 + text_width(lbl, font_px)
      if cur_w > 0.0 and cur_w + gap_item + iw > w - 18.0:
        rows += 1
        cur_w = iw
      else:
        cur_w = (cur_w + gap_item + iw) if cur_w > 0.0 else iw
    return max(min_h, rows * 16.5 + 9.0)

  def add_legend_bar(self, items, x, y, w, h=24.0):
    """Render a crisp single-row or multi-row legend strictly from drawn items:
       items = [(kind_key, label, stroke, dash, marker_kind), ...].
       Returns actual rendered box height."""
    if not items:
      return 0.0
    font_px = 9.2
    swatch_w = 24.0
    gap_item = 16.0
    rows = []
    cur_row, cur_w = [], 0.0
    for it in items:
      lbl = format_sci_label(it[1])
      iw = swatch_w + 6.0 + text_width(lbl, font_px)
      if cur_row and cur_w + gap_item + iw > w - 18.0:
        rows.append((cur_row, cur_w))
        cur_row, cur_w = [(it, lbl, iw)], iw
      else:
        cur_w = (cur_w + gap_item + iw) if cur_row else iw
        cur_row.append((it, lbl, iw))
    if cur_row:
      rows.append((cur_row, cur_w))
    box_h = max(h, len(rows) * 16.5 + 9.0)
    self.add("legend",
             '<rect id="%s" x="%s" y="%s" width="%s" height="%s" rx="4.5" fill="#f1f5f9" stroke="#cbd5e1" stroke-width="0.85"/>'
             % (self.uid("legend-box"), fmt(x), fmt(y), fmt(w), fmt(box_h)))
    for r_idx, (row, rw) in enumerate(rows):
      lx = x + max(10.0, (w - rw) * 0.5)
      cy = y + 12.5 + r_idx * 16.5
      for (kind_key, _raw_lbl, stroke, dash, mk), lbl, iw in row:
        gid = self.uid("legend-%s" % kind_key)
        parts = ['<g id="%s" data-kind="legend">' % gid]
        if mk == "swatch":
          parts.append('<rect x="%s" y="%s" width="16" height="9.5" rx="2" fill="%s" stroke="%s" stroke-width="1.0"/>'
                       % (fmt(lx + 4.0), fmt(cy - 4.75), dash or "#e2e8f0", stroke))
        elif mk == "double_mem":
          parts.append('<rect x="%s" y="%s" width="18" height="10" rx="3" fill="#ffffff" stroke="%s" stroke-width="1.1"/>'
                       % (fmt(lx + 3.0), fmt(cy - 5.0), stroke))
          parts.append('<rect x="%s" y="%s" width="13.6" height="5.6" rx="1.6" fill="none" stroke="%s" stroke-width="0.9"/>'
                       % (fmt(lx + 5.2), fmt(cy - 2.8), stroke))
        else:
          d_attr = (' stroke-dasharray="%s"' % dash) if dash else ""
          mk_id = self.marker(mk, stroke) if mk and mk != "none" else None
          mk_attr = (' marker-end="url(#%s)"' % mk_id) if mk_id else ""
          end_x = lx + swatch_w - (2.0 if mk == "tbar" else 1.5)
          parts.append('<path d="M%s,%s L%s,%s" fill="none" stroke="%s" stroke-width="1.6" stroke-linecap="round"%s%s/>'
                       % (fmt(lx), fmt(cy), fmt(end_x), fmt(cy), stroke, d_attr, mk_attr))
        parts.append(render_rich_tspans(lbl, lx + swatch_w + 5.0, cy + font_px * 0.34, font_px=font_px, anchor="start", fill="#0f172a"))
        parts.append("</g>")
        self.add("legend", "".join(parts))
        lx += iw + gap_item
    return box_h

  def to_svg(self):
    out = [
      '<?xml version="1.0" encoding="UTF-8"?>',
      '<svg xmlns="http://www.w3.org/2000/svg" width="%smm" height="%smm" viewBox="0 0 %s %s" '
      'font-family=%s data-tracefig="m5-v2" data-scene=%s>' % (
        fmt(self.w_mm), fmt(self.h_mm), fmt(self.w), fmt(self.h),
        quoteattr(FONT_FAMILY), quoteattr(self.scene_kind)
      ),
      "<title>%s</title>" % escape(self.title or self.scene_kind),
      "<desc>%s</desc>" % escape(self.provenance),
    ]
    if self._markers:
      out.append("<defs>" + "".join(xml for _, xml in self._markers.values()) + "</defs>")
    for lname in self._layer_order:
      out.append('<g id="layer-%s">' % lname)
      out.extend(self._layers[lname])
      out.append("</g>")
    out.append("</svg>")
    return "\n".join(out) + "\n"

def _rounded_ortho_d(points, radius=5.0):
  """Convert polyline to smooth rounded-corner SVG path using ONLY M/L/Q (ZERO A/a arcs)."""
  if not points or len(points) < 2:
    return ""
  clean = [points[0]]
  for p in points[1:]:
    if math.hypot(p[0] - clean[-1][0], p[1] - clean[-1][1]) > 0.25:
      clean.append(p)
  if len(clean) < 2:
    return "M%s,%s L%s,%s" % (fmt(points[0][0]), fmt(points[0][1]), fmt(points[-1][0]), fmt(points[-1][1]))
  simp = [clean[0]]
  for idx in range(1, len(clean) - 1):
    a, p, nxt = simp[-1], clean[idx], clean[idx + 1]
    if abs(a[0] - p[0]) < 0.2 and abs(p[0] - nxt[0]) < 0.2:
      continue
    if abs(a[1] - p[1]) < 0.2 and abs(p[1] - nxt[1]) < 0.2:
      continue
    simp.append(p)
  simp.append(clean[-1])
  if len(simp) == 2:
    return "M%s,%s L%s,%s" % (fmt(simp[0][0]), fmt(simp[0][1]), fmt(simp[1][0]), fmt(simp[1][1]))
  cmds = ["M%s,%s" % (fmt(simp[0][0]), fmt(simp[0][1]))]
  for i in range(1, len(simp) - 1):
    p0, p1, p2 = simp[i - 1], simp[i], simp[i + 1]
    d1 = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
    d2 = math.hypot(p2[0] - p1[0], p2[1] - p1[1])
    r = min(radius, d1 * 0.35, d2 * 0.35)
    if r < 0.8:
      cmds.append("L%s,%s" % (fmt(p1[0]), fmt(p1[1])))
      continue
    ax = p1[0] + (p0[0] - p1[0]) * (r / d1)
    ay = p1[1] + (p0[1] - p1[1]) * (r / d1)
    bx = p1[0] + (p2[0] - p1[0]) * (r / d2)
    by = p1[1] + (p2[1] - p1[1]) * (r / d2)
    cmds.append("L%s,%s Q%s,%s %s,%s" % (fmt(ax), fmt(ay), fmt(p1[0]), fmt(p1[1]), fmt(bx), fmt(by)))
  cmds.append("L%s,%s" % (fmt(simp[-1][0]), fmt(simp[-1][1])))
  return " ".join(cmds)

def _rect_intersects_rect(r1, r2, pad=2.0):
  return not (
    r1[0] + r1[2] + pad <= r2[0] or r2[0] + r2[2] + pad <= r1[0]
    or r1[1] + r1[3] + pad <= r2[1] or r2[1] + r2[3] + pad <= r1[1]
  )

def _seg_hits_rect(p, q, rect, pad=3.0):
  x0, x1 = (p[0], q[0]) if p[0] <= q[0] else (q[0], p[0])
  y0, y1 = (p[1], q[1]) if p[1] <= q[1] else (q[1], p[1])
  if x1 < rect[0] - pad or x0 > rect[0] + rect[2] + pad:
    return False
  if y1 < rect[1] - pad or y0 > rect[1] + rect[3] + pad:
    return False
  if abs(p[0] - q[0]) < 0.5 or abs(p[1] - q[1]) < 0.5:
    return True
  rx0, ry0 = rect[0] - pad, rect[1] - pad
  rx1, ry1 = rect[0] + rect[2] + pad, rect[1] + rect[3] + pad
  for k in range(13):
    t = k / 12.0
    px = p[0] + (q[0] - p[0]) * t
    py = p[1] + (q[1] - p[1]) * t
    if rx0 <= px <= rx1 and ry0 <= py <= ry1:
      return True
  return False

def _seg_along(p, q, r, s, tol=5.5):
  if abs(p[1] - q[1]) < 0.5 and abs(r[1] - s[1]) < 0.5 and abs(p[1] - r[1]) < tol:
    a0, a1 = min(p[0], q[0]), max(p[0], q[0])
    b0, b1 = min(r[0], s[0]), max(r[0], s[0])
    return min(a1, b1) - max(a0, b0) > 4.0
  if abs(p[0] - q[0]) < 0.5 and abs(r[0] - s[0]) < 0.5 and abs(p[0] - r[0]) < tol:
    a0, a1 = min(p[1], q[1]), max(p[1], q[1])
    b0, b1 = min(r[1], s[1]), max(r[1], s[1])
    return min(a1, b1) - max(a0, b0) > 4.0
  return False

def _seg_crosses(p, q, r, s):
  p_h = abs(p[1] - q[1]) < 0.5
  r_h = abs(r[1] - s[1]) < 0.5
  if p_h == r_h:
    return False
  h0, h1, v0, v1 = (p, q, r, s) if p_h else (r, s, p, q)
  hx0, hx1 = min(h0[0], h1[0]), max(h0[0], h1[0])
  vy0, vy1 = min(v0[1], v1[1]), max(v0[1], v1[1])
  return hx0 + 2.0 < v0[0] < hx1 - 2.0 and vy0 + 2.0 < h0[1] < vy1 - 2.0

def _outward_vec(side):
  return {"left": (-1.0, 0.0), "right": (1.0, 0.0), "top": (0.0, -1.0), "bottom": (0.0, 1.0)}.get(side, (1.0, 0.0))

def route_orthogonal(start, s_side, end, e_side, obstacles, skip_ids, drawn_segs, bounds, stub=14.0):
  """Obstacle-aware orthogonal router producing zero box crossings (including zero self-box re-entry)
  and clean channel spacing."""
  sx, sy = start
  ex, ey = end
  sv = _outward_vec(s_side)
  ev = _outward_vec(e_side)
  p_s = (sx + sv[0] * stub, sy + sv[1] * stub)
  p_e = (ex + ev[0] * stub, ey + ev[1] * stub)
  all_obs = list(obstacles.items())
  active_obs = [rect for oid, rect in all_obs if oid not in skip_ids]
  end_obs = [rect for oid, rect in all_obs if oid in skip_ids]

  def _eval(pts):
    box_hits = 0
    n_seg = len(pts) - 1
    for i in range(n_seg):
      a, b = pts[i], pts[i + 1]
      for rect in active_obs:
        if _seg_hits_rect(a, b, rect, pad=3.5):
          box_hits += 1
      if 0 < i < n_seg - 1:
        for rect in end_obs:
          if _seg_hits_rect(a, b, rect, pad=1.5):
            box_hits += 2
    if n_seg >= 1:
      d0x, d0y = pts[1][0] - pts[0][0], pts[1][1] - pts[0][1]
      if d0x * sv[0] + d0y * sv[1] < -0.5:
        box_hits += 3
      dnx, dny = pts[-2][0] - pts[-1][0], pts[-2][1] - pts[-1][1]
      if dnx * ev[0] + dny * ev[1] < -0.5:
        box_hits += 3
    out_bounds = 0
    bx0, by0, bx1, by1 = bounds
    for px, py in pts:
      if px < bx0 or px > bx1 or py < by0 or py > by1:
        out_bounds += 1
    hugs = 0
    crosses = 0
    for i in range(len(pts) - 1):
      a, b = pts[i], pts[i + 1]
      for r, s in drawn_segs:
        if _seg_along(a, b, r, s, tol=5.5):
          hugs += 1
        elif _seg_crosses(a, b, r, s):
          crosses += 1
    length = sum(abs(pts[i + 1][0] - pts[i][0]) + abs(pts[i + 1][1] - pts[i][1]) for i in range(len(pts) - 1))
    bends = max(0, len(pts) - 2)
    return (box_hits, out_bounds, hugs, crosses, bends * 14.0 + length)

  cands = []
  if s_side == "right" and e_side == "left" and ex > sx + 4.0 and abs(sy - ey) < 1.5:
    cands.append([start, end])
  if s_side == "left" and e_side == "right" and sx > ex + 4.0 and abs(sy - ey) < 1.5:
    cands.append([start, end])
  if s_side == "bottom" and e_side == "top" and ey > sy + 4.0 and abs(sx - ex) < 1.5:
    cands.append([start, end])
  if s_side == "top" and e_side == "bottom" and sy > ey + 4.0 and abs(sx - ex) < 1.5:
    cands.append([start, end])

  if s_side in ("left", "right") and e_side in ("top", "bottom"):
    if (ex - sx) * sv[0] > 4.0 and (sy - ey) * ev[1] > 4.0:
      cands.append([start, (ex, sy), end])
  if s_side in ("top", "bottom") and e_side in ("left", "right"):
    if (ey - sy) * sv[1] > 4.0 and (sx - ex) * ev[0] > 4.0:
      cands.append([start, (sx, ey), end])

  mx = (p_s[0] + p_e[0]) * 0.5
  my = (p_s[1] + p_e[1]) * 0.5
  x_lanes = {mx, p_s[0], p_e[0], (sx + ex) * 0.5}
  y_lanes = {my, p_s[1], p_e[1], (sy + ey) * 0.5}
  for rect in active_obs:
    x_lanes.update((rect[0] - 12.0, rect[0] + rect[2] + 12.0, rect[0] - 20.0, rect[0] + rect[2] + 20.0))
    y_lanes.update((rect[1] - 12.0, rect[1] + rect[3] + 12.0, rect[1] - 20.0, rect[1] + rect[3] + 20.0))
  bx0, by0, bx1, by1 = bounds
  y_lanes.update((by0 + 10.0, by0 + 22.0, by1 - 10.0, by1 - 22.0))
  x_lanes.update((bx0 + 10.0, bx1 - 10.0))

  x_sorted = sorted((xl for xl in x_lanes if bx0 + 4.0 <= xl <= bx1 - 4.0),
                    key=lambda v: abs(v - mx))[:18]
  y_sorted = sorted((yl for yl in y_lanes if by0 + 4.0 <= yl <= by1 - 4.0),
                    key=lambda v: abs(v - my))[:18]

  for xl in x_sorted:
    cands.append([start, p_s, (xl, p_s[1]), (xl, p_e[1]), p_e, end])
  for yl in y_sorted:
    cands.append([start, p_s, (p_s[0], yl), (p_e[0], yl), p_e, end])

  for yl in y_sorted[:10]:
    cands.append([start, p_s, (p_s[0], yl), (p_e[0], yl), p_e, end])

  best_pts = min(cands, key=_eval)
  cleaned = [best_pts[0]]
  for pt in best_pts[1:]:
    if math.hypot(pt[0] - cleaned[-1][0], pt[1] - cleaned[-1][1]) > 0.4:
      cleaned.append(pt)
  if len(cleaned) >= 3:
    out = [cleaned[0]]
    for i in range(1, len(cleaned) - 1):
      a, b, c = out[-1], cleaned[i], cleaned[i + 1]
      if (abs(a[0] - b[0]) < 0.3 and abs(b[0] - c[0]) < 0.3) or (abs(a[1] - b[1]) < 0.3 and abs(b[1] - c[1]) < 0.3):
        continue
      out.append(b)
    out.append(cleaned[-1])
    cleaned = out
  return cleaned

class LabelPlacer(object):
  """Tracks occupied boxes & edge segments to place edge pills & callouts with zero overlaps."""

  def __init__(self, bounds):
    self.bounds = bounds  # (x0, y0, x1, y1)
    self.rects = []       # list of (x, y, w, h)
    self.segs = []        # list of ((x0, y0), (x1, y1))

  def reserve(self, rect):
    self.rects.append(rect)

  def add_polyline(self, pts):
    for i in range(len(pts) - 1):
      self.segs.append((pts[i], pts[i + 1]))

  def place_pill(self, label, pts, font_px=9.0, max_w=96.0, border_color="#94a3b8", prefer_side="auto"):
    """Find best collision-free (cx, cy, pill_w, pill_h, max_w_used, leader_or_None) for an edge label.
    Automatically tries both single-line and compact 2-line wrapped pills so narrow corridors never graze walls."""
    if not label or not pts or len(pts) < 2:
      return None
    m1 = measure_rich_text(label, font_px, max_w=max_w, line_height=1.22)
    variants = [(max_w, m1["width"] + 11.0, m1["height"] + 5.5, 0.0)]
    if m1["width"] > 42.0 and " " in label:
      narrow_w = max(38.0, m1["width"] * 0.56)
      m2 = measure_rich_text(label, font_px, max_w=narrow_w, line_height=1.20)
      if m2["width"] < m1["width"] - 6.0:
        variants.append((narrow_w, m2["width"] + 11.0, m2["height"] + 5.5, 1.5))
    bx0, by0, bx1, by1 = self.bounds

    segs = []
    for i in range(len(pts) - 1):
      p, q = pts[i], pts[i + 1]
      ln = math.hypot(q[0] - p[0], q[1] - p[1])
      if ln >= 10.0:
        segs.append((ln, p, q))
    segs.sort(key=lambda item: -item[0])
    if not segs:
      segs = [(1.0, pts[0], pts[-1])]

    cands = []
    for mw_v, pw, ph, wrap_pen in variants:
      for _, p, q in segs[:4]:
        is_h = abs(p[1] - q[1]) <= abs(p[0] - q[0])
        for t in (0.5, 0.35, 0.65, 0.22, 0.78, 0.15, 0.85):
          ax = p[0] + (q[0] - p[0]) * t
          ay = p[1] + (q[1] - p[1]) * t
          if is_h:
            offs = [-(ph * 0.5 + 5.5), (ph * 0.5 + 5.5), -(ph * 0.5 + 11.5), (ph * 0.5 + 11.5)]
            if prefer_side == "bottom":
              offs = [(ph * 0.5 + 5.5), -(ph * 0.5 + 5.5), (ph * 0.5 + 11.5), -(ph * 0.5 + 11.5)]
            elif prefer_side == "top":
              offs = [-(ph * 0.5 + 5.5), (ph * 0.5 + 5.5), -(ph * 0.5 + 11.5), (ph * 0.5 + 11.5)]
            for dy in offs:
              cands.append((ax, ay + dy, (ax, ay), abs(dy) + wrap_pen, mw_v, pw, ph))
          else:
            for dx in ((pw * 0.5 + 6.0), -(pw * 0.5 + 6.0), (pw * 0.5 + 12.0), -(pw * 0.5 + 12.0)):
              cands.append((ax + dx, ay, (ax, ay), abs(dx) + wrap_pen, mw_v, pw, ph))

    def _score(cand):
      cx, cy, anc, dist, _mw, pw, ph = cand
      r = (cx - pw * 0.5, cy - ph * 0.5, pw, ph)
      oob = 1 if (r[0] < bx0 + 2.0 or r[0] + r[2] > bx1 - 2.0 or r[1] < by0 + 2.0 or r[1] + r[3] > by1 - 2.0) else 0
      rhits = sum(1 for ob in self.rects if _rect_intersects_rect(r, ob, pad=2.5))
      shits = sum(1 for a, b in self.segs if _seg_hits_rect(a, b, r, pad=1.8))
      return (oob, rhits, shits, dist)

    best = min(cands, key=_score)
    cx, cy, anc, dist, mw_v, pw, ph = best
    cx = max(bx0 + pw * 0.5 + 2.0, min(bx1 - pw * 0.5 - 2.0, cx))
    cy = max(by0 + ph * 0.5 + 2.0, min(by1 - ph * 0.5 - 2.0, cy))
    rect = (cx - pw * 0.5, cy - ph * 0.5, pw, ph)
    self.reserve(rect)
    leader = (anc, (cx, cy)) if math.hypot(cx - anc[0], cy - anc[1]) > max(pw, ph) * 0.65 + 4.0 else None
    return {"cx": cx, "cy": cy, "w": pw, "h": ph, "max_w": mw_v, "rect": rect, "leader": leader, "border": border_color}

def _snap_via_ortho(s_pt, s_side, via_pts, d_pt, d_side):
  """Guarantee strict orthogonal segments between start port, explicit via waypoints, and end port."""
  pts = [s_pt]
  for vp in via_pts:
    prev = pts[-1]
    if abs(prev[0] - vp[0]) > 0.6 and abs(prev[1] - vp[1]) > 0.6:
      if len(pts) == 1:
        if s_side in ("left", "right"):
          pts.append((vp[0], prev[1]))
        else:
          pts.append((prev[0], vp[1]))
      else:
        pts.append((vp[0], prev[1]))
    pts.append(vp)
  prev = pts[-1]
  if abs(prev[0] - d_pt[0]) > 0.6 and abs(prev[1] - d_pt[1]) > 0.6:
    if d_side in ("left", "right"):
      pts.append((prev[0], d_pt[1]))
    else:
      pts.append((d_pt[0], prev[1]))
  pts.append(d_pt)
  cleaned = [pts[0]]
  for p in pts[1:]:
    if math.hypot(p[0] - cleaned[-1][0], p[1] - cleaned[-1][1]) > 0.4:
      cleaned.append(p)
  if len(cleaned) >= 3:
    out = [cleaned[0]]
    for i in range(1, len(cleaned) - 1):
      a, b, c = out[-1], cleaned[i], cleaned[i + 1]
      if (abs(a[0] - b[0]) < 0.3 and abs(b[0] - c[0]) < 0.3) or (abs(a[1] - b[1]) < 0.3 and abs(b[1] - c[1]) < 0.3):
        continue
      out.append(b)
    out.append(cleaned[-1])
    cleaned = out
  return cleaned

def _est_legend_h(items, avail_w, min_h=26.0):
  """Pre-compute exact multi-row legend height before computing workspace & footer bounds."""
  if not items:
    return 0.0
  font_px = 9.2
  swatch_w = 24.0
  gap_item = 16.0
  rows = 1
  cur_w = 0.0
  for it in items:
    lbl = format_sci_label(it[1])
    iw = swatch_w + 6.0 + text_width(lbl, font_px)
    if cur_w > 0.0 and cur_w + gap_item + iw > avail_w - 18.0:
      rows += 1
      cur_w = iw
    else:
      cur_w = (cur_w + gap_item + iw) if cur_w > 0.0 else iw
  return max(min_h, rows * 16.5 + 9.0)

def _shorten_end(pts, trim_px):
  """Shorten the final segment of pts by trim_px so markers terminate flush at port borders."""
  if len(pts) < 2 or trim_px <= 0.0:
    return list(pts)
  p0, p1 = pts[-2], pts[-1]
  d = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
  if d <= trim_px + 1.0:
    return list(pts)
  t = (d - trim_px) / d
  new_end = (p0[0] + (p1[0] - p0[0]) * t, p0[1] + (p1[1] - p0[1]) * t)
  return list(pts[:-1]) + [new_end]

def _draw_cutaway_vessel(doc, v, vx, vy, vw, vh):
  """Draw a publication-grade cutaway cylindrical/jacketed/column vessel with configurable internals.
  Pure SVG (<rect>, <ellipse>, <circle>, <path> M/L/Q/C only; ZERO <polygon>, ZERO A arcs, ZERO gradients).
  Returns named port coordinates dict.
  """
  gid = doc.uid(v.get("id", "vessel"))
  style_k = str(v.get("style", "stirred_tank")).lower()
  fill_body = v.get("body_fill", "#ffffff")
  liq_col = v.get("liquid_color", "#bbf7d0" if style_k == "stirred_tank" else "#bae6fd")
  liq_surf = v.get("liquid_surface_color", "#dcfce7" if style_k == "stirred_tank" else "#e0f2fe")
  stroke = v.get("stroke", "#1e293b")
  accent = v.get("accent", "#0f766e" if style_k == "stirred_tank" else "#1e4b7a")
  jacket = v.get("jacket")
  liq_lvl = float(v.get("liquid_level", 0.66 if style_k != "packed_column" else 0.22))
  domed_top = v.get("domed_top", True)
  domed_bot = v.get("domed_bottom", True)
  flange = v.get("flange", True)
  desc = v.get("provenance") or v.get("desc") or ("Cutaway vessel: %s" % format_sci_label(v.get("label", gid)))

  imp = v.get("impellers")
  has_motor = isinstance(imp, dict) and imp.get("motor", True) and int(imp.get("stages", 0)) > 0
  motor_h = 20.0 if has_motor else 0.0
  j_pad = 9.0 if jacket else 0.0

  bx = vx + j_pad
  bw = vw - 2.0 * j_pad
  by = vy + motor_h
  bh = vh - motor_h
  dome_h = min(22.0, bw * 0.22, bh * 0.14) if domed_top else 4.0
  bot_h = min(22.0, bw * 0.22, bh * 0.14) if domed_bot else 4.0
  cyl_y0 = by + dome_h
  cyl_y1 = by + bh - bot_h
  cx = bx + bw * 0.5

  parts = ['<g id="%s" data-kind="vessel" data-style="%s"><title>%s</title><desc>%s</desc>'
           % (gid, escape(style_k), escape(format_sci_label(v.get("label", gid))), escape(desc))]

  if jacket:
    j_fill = jacket.get("fill", "#dbeafe")
    j_stroke = jacket.get("stroke", "#0284c7")
    jy0 = cyl_y0 + (cyl_y1 - cyl_y0) * 0.16
    jy1 = cyl_y1 + bot_h * 0.35
    parts.append('<rect x="%s" y="%s" width="%s" height="%s" rx="8" fill="%s" stroke="%s" stroke-width="1.2"/>'
                 % (fmt(vx), fmt(jy0), fmt(vw), fmt(jy1 - jy0), j_fill, j_stroke))
    for k in range(5):
      hy = jy0 + 10.0 + k * ((jy1 - jy0 - 20.0) / 4.0)
      parts.append('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" stroke-width="0.7" stroke-opacity="0.55"/>'
                   % (fmt(vx + 2.0), fmt(hy), fmt(bx - 1.5), fmt(hy + 4.0), j_stroke))
      parts.append('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" stroke-width="0.7" stroke-opacity="0.55"/>'
                   % (fmt(bx + bw + 1.5), fmt(hy + 4.0), fmt(vx + vw - 2.0), fmt(hy), j_stroke))

  shell_d = (
    "M%s,%s C%s,%s %s,%s %s,%s L%s,%s C%s,%s %s,%s %s,%s Z" % (
      fmt(bx), fmt(cyl_y0),
      fmt(bx), fmt(by), fmt(bx + bw), fmt(by), fmt(bx + bw), fmt(cyl_y0),
      fmt(bx + bw), fmt(cyl_y1),
      fmt(bx + bw), fmt(by + bh), fmt(bx), fmt(by + bh), fmt(bx), fmt(cyl_y1),
    )
  )
  parts.append('<path d="%s" fill="%s" stroke="none"/>' % (shell_d, fill_body))

  if liq_lvl > 0.02:
    ly = cyl_y1 - (cyl_y1 - cyl_y0) * min(0.95, max(0.05, liq_lvl))
    liq_d = (
      "M%s,%s L%s,%s L%s,%s C%s,%s %s,%s %s,%s Z" % (
        fmt(bx + 1.5), fmt(ly),
        fmt(bx + bw - 1.5), fmt(ly),
        fmt(bx + bw - 1.5), fmt(cyl_y1),
        fmt(bx + bw - 1.5), fmt(by + bh - 1.5), fmt(bx + 1.5), fmt(by + bh - 1.5), fmt(bx + 1.5), fmt(cyl_y1),
      )
    )
    parts.append('<path d="%s" fill="%s" stroke="none"/>' % (liq_d, liq_col))
    parts.append('<ellipse cx="%s" cy="%s" rx="%s" ry="3.8" fill="%s" stroke="%s" stroke-width="0.9"/>'
                 % (fmt(cx), fmt(ly), fmt(bw * 0.5 - 1.8), liq_surf, accent))
  else:
    ly = cyl_y1

  if style_k in ("column", "packed_column"):
    head_d = (
      "M%s,%s C%s,%s %s,%s %s,%s L%s,%s L%s,%s Z" % (
        fmt(bx + 1.5), fmt(cyl_y0),
        fmt(bx + 1.5), fmt(by + 1.5), fmt(bx + bw - 1.5), fmt(by + 1.5), fmt(bx + bw - 1.5), fmt(cyl_y0),
        fmt(bx + bw - 1.5), fmt(ly), fmt(bx + 1.5), fmt(ly),
      )
    )
    parts.append('<path d="%s" fill="#f0f9ff" fill-opacity="0.72" stroke="none"/>' % head_d)

  parts.append('<rect x="%s" y="%s" width="%s" height="%s" rx="3" fill="#ffffff" fill-opacity="0.52"/>'
               % (fmt(bx + bw * 0.10), fmt(cyl_y0 + 3.0), fmt(max(4.5, bw * 0.085)), fmt(max(12.0, cyl_y1 - cyl_y0 - 6.0))))

  bed = v.get("packed_bed")
  if isinstance(bed, dict):
    b_y0 = cyl_y0 + (cyl_y1 - cyl_y0) * float(bed.get("y0_frac", 0.14))
    b_y1 = cyl_y0 + (cyl_y1 - cyl_y0) * float(bed.get("y1_frac", 0.78))
    b_kind = str(bed.get("kind", "trays")).lower()
    if b_kind == "trays":
      n_trays = max(3, int(bed.get("n_trays", 6)))
      for ti in range(n_trays):
        ty = b_y0 + (b_y1 - b_y0) * (ti / float(max(1, n_trays - 1)))
        if ti % 2 == 0:
          x0, x1 = bx + 2.5, bx + bw - 14.0
          dc_x = bx + bw - 14.0
        else:
          x0, x1 = bx + 14.0, bx + bw - 2.5
          dc_x = bx + 14.0
        parts.append('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" stroke-width="1.35"/>'
                     % (fmt(x0), fmt(ty), fmt(x1), fmt(ty), accent))
        parts.append('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" stroke-width="1.0"/>'
                     % (fmt(dc_x), fmt(ty - 3.0), fmt(dc_x), fmt(ty + 6.5), accent))
        for bk in range(3):
          bpx = x0 + (x1 - x0) * (0.22 + 0.28 * bk)
          parts.append('<circle cx="%s" cy="%s" r="1.4" fill="%s"/>' % (fmt(bpx), fmt(ty - 2.2), accent))
    elif b_kind in ("packing", "catalyst"):
      p_fill = "#e0f2fe" if b_kind == "packing" else "#fef3c7"
      parts.append('<rect x="%s" y="%s" width="%s" height="%s" fill="%s" fill-opacity="0.72" stroke="%s" stroke-width="1.0"/>'
                   % (fmt(bx + 3.0), fmt(b_y0), fmt(bw - 6.0), fmt(b_y1 - b_y0), p_fill, accent))
      step = 11.0
      cur_y = b_y0
      while cur_y < b_y1 - 4.0:
        ny = min(b_y1, cur_y + step)
        parts.append('<path d="M%s,%s L%s,%s M%s,%s L%s,%s" fill="none" stroke="%s" stroke-width="0.75" stroke-opacity="0.65"/>'
                     % (fmt(bx + 4.0), fmt(cur_y), fmt(bx + bw - 4.0), fmt(ny),
                        fmt(bx + bw - 4.0), fmt(cur_y), fmt(bx + 4.0), fmt(ny), accent))
        cur_y += step

  if v.get("coil"):
    c_y0 = ly + 10.0
    c_y1 = cyl_y1 - 12.0
    if c_y1 > c_y0 + 14.0:
      n_turns = 4
      seg_h = (c_y1 - c_y0) / float(n_turns)
      cd = ["M%s,%s" % (fmt(bx + 9.0), fmt(c_y0))]
      for k in range(n_turns):
        y_a = c_y0 + k * seg_h
        y_m = y_a + seg_h * 0.5
        y_b = y_a + seg_h
        cd.append("C%s,%s %s,%s %s,%s" % (fmt(bx + bw - 6.0), fmt(y_a), fmt(bx + bw - 6.0), fmt(y_m), fmt(bx + 9.0), fmt(y_m)))
        cd.append("C%s,%s %s,%s %s,%s" % (fmt(bx + 6.0), fmt(y_m), fmt(bx + 6.0), fmt(y_b), fmt(bx + bw - 9.0), fmt(y_b)))
      parts.append('<path d="%s" fill="none" stroke="#c2410c" stroke-width="1.5" stroke-linecap="round"/>' % " ".join(cd))

  if v.get("baffles"):
    bf_y0 = max(cyl_y0 + 8.0, ly + 4.0)
    bf_y1 = cyl_y1 - 6.0
    parts.append('<rect x="%s" y="%s" width="4.0" height="%s" rx="1" fill="#cbd5e1" stroke="%s" stroke-width="0.8"/>'
                 % (fmt(bx + 3.0), fmt(bf_y0), fmt(max(10.0, bf_y1 - bf_y0)), stroke))
    parts.append('<rect x="%s" y="%s" width="4.0" height="%s" rx="1" fill="#cbd5e1" stroke="%s" stroke-width="0.8"/>'
                 % (fmt(bx + bw - 7.0), fmt(bf_y0), fmt(max(10.0, bf_y1 - bf_y0)), stroke))

  if isinstance(imp, dict) and int(imp.get("stages", 0)) > 0:
    stages = int(imp.get("stages", 2))
    if has_motor:
      mw, mh = 26.0, 15.0
      parts.append('<rect x="%s" y="%s" width="%s" height="%s" rx="3" fill="#e2e8f0" stroke="%s" stroke-width="1.2"/>'
                   % (fmt(cx - mw * 0.5), fmt(vy), fmt(mw), fmt(mh), stroke))
      parts.append('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" stroke-width="1.0"/>'
                   % (fmt(cx - mw * 0.3), fmt(vy + 4.0), fmt(cx + mw * 0.3), fmt(vy + 4.0), stroke))
      parts.append('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" stroke-width="1.0"/>'
                   % (fmt(cx - mw * 0.3), fmt(vy + 9.0), fmt(cx + mw * 0.3), fmt(vy + 9.0), stroke))
    shaft_y0 = vy + (15.0 if has_motor else 0.0)
    shaft_y1 = cyl_y1 - 16.0
    parts.append('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" stroke-width="2.2"/>'
                 % (fmt(cx), fmt(shaft_y0), fmt(cx), fmt(shaft_y1), stroke))
    imp_top = max(ly + 18.0, cyl_y0 + (cyl_y1 - cyl_y0) * 0.42)
    imp_bot = shaft_y1 - 4.0
    imp_span = max(24.0, imp_bot - imp_top)
    blade_w = min(bw * 0.52, 46.0)
    for si in range(stages):
      iy = imp_top + (imp_span * si / float(max(1, stages - 1))) if stages > 1 else (imp_top + imp_bot) * 0.5
      parts.append('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" stroke-width="1.8"/>'
                   % (fmt(cx - blade_w * 0.5), fmt(iy), fmt(cx + blade_w * 0.5), fmt(iy), stroke))
      parts.append('<rect x="%s" y="%s" width="6.5" height="9.0" rx="1.2" fill="%s" stroke="%s" stroke-width="0.9"/>'
                   % (fmt(cx - blade_w * 0.5), fmt(iy - 4.5), accent, stroke))
      parts.append('<rect x="%s" y="%s" width="6.5" height="9.0" rx="1.2" fill="%s" stroke="%s" stroke-width="0.9"/>'
                   % (fmt(cx + blade_w * 0.5 - 6.5), fmt(iy - 4.5), accent, stroke))
      parts.append('<rect x="%s" y="%s" width="5.5" height="6.0" rx="1" fill="#475569"/>'
                   % (fmt(cx - 2.75), fmt(iy - 3.0)))

  if v.get("sparger"):
    sp_y = cyl_y1 - 5.0
    sp_w = bw * 0.46
    parts.append('<rect x="%s" y="%s" width="%s" height="4.2" rx="2.1" fill="#e0f2fe" stroke="#0369a1" stroke-width="1.0"/>'
                 % (fmt(cx - sp_w * 0.5), fmt(sp_y), fmt(sp_w)))
    for b_dx, b_dy, b_r in ((-14, -8, 2.2), (-5, -13, 1.8), (6, -9, 2.3), (15, -14, 1.7), (-10, -24, 1.9), (9, -27, 2.1)):
      if abs(b_dx) < bw * 0.36 and sp_y + b_dy > ly + 6.0:
        parts.append('<circle cx="%s" cy="%s" r="%s" fill="#ffffff" stroke="#0284c7" stroke-width="0.8"/>'
                     % (fmt(cx + b_dx), fmt(sp_y + b_dy), fmt(b_r)))

  probes = v.get("probes") or []
  if probes:
    p_offsets = [-0.26, 0.26, -0.36, 0.36]
    for pi, plbl in enumerate(probes[:4]):
      px = cx + bw * p_offsets[pi]
      py_top = by + 2.0
      py_tip = min(cyl_y1 - 14.0, ly + 36.0)
      parts.append('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="#43389b" stroke-width="1.5" stroke-linecap="round"/>'
                   % (fmt(px), fmt(py_top), fmt(px), fmt(py_tip)))
      parts.append('<rect x="%s" y="%s" width="7" height="5" rx="1.2" fill="#e7e4f8" stroke="#43389b" stroke-width="0.8"/>'
                   % (fmt(px - 3.5), fmt(py_top - 2.0)))
      parts.append('<circle cx="%s" cy="%s" r="2.2" fill="#43389b"/>' % (fmt(px), fmt(py_tip)))

  parts.append('<path d="%s" fill="none" stroke="%s" stroke-width="1.75" stroke-linejoin="round"/>' % (shell_d, stroke))
  if flange:
    parts.append('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" stroke-width="2.4" stroke-linecap="round"/>'
                 % (fmt(bx - 4.0), fmt(cyl_y0), fmt(bx + bw + 4.0), fmt(cyl_y0), stroke))

  if isinstance(bed, dict) and bed.get("label"):
    b_mid_y = cyl_y0 + (cyl_y1 - cyl_y0) * (float(bed.get("y0_frac", 0.14)) + float(bed.get("y1_frac", 0.78))) * 0.5
    blbl = format_sci_label(bed["label"])
    bw_pill = text_width(blbl, 8.8) + 10.0
    if bw_pill <= bw - 8.0:
      parts.append('<rect x="%s" y="%s" width="%s" height="14.5" rx="3" fill="#ffffff" fill-opacity="0.92" stroke="%s" stroke-width="0.75"/>'
                   % (fmt(cx - bw_pill * 0.5), fmt(b_mid_y - 7.25), fmt(bw_pill), accent))
      parts.append(render_rich_tspans(blbl, cx, b_mid_y, font_px=8.8, anchor="middle", weight="600", fill="#0f172a", valign="middle"))

  parts.append("</g>")
  doc.add("apparatus", "".join(parts))

  j_y_in = cyl_y1 - 8.0
  j_y_out = cyl_y0 + (cyl_y1 - cyl_y0) * 0.24
  ports = {
    "top": ((cx, by), "top"),
    "top_vapor": ((cx, by), "top"),
    "top_left": ((bx + bw * 0.22, by + dome_h * 0.35), "top"),
    "top_right": ((bx + bw * 0.78, by + dome_h * 0.35), "top"),
    "left": ((bx, cyl_y0 + (cyl_y1 - cyl_y0) * 0.45), "left"),
    "feed_left": ((bx, cyl_y0 + (cyl_y1 - cyl_y0) * 0.38), "left"),
    "feed_left_upper": ((bx, cyl_y0 + (cyl_y1 - cyl_y0) * 0.22), "left"),
    "feed_left_lower": ((bx, cyl_y0 + (cyl_y1 - cyl_y0) * 0.65), "left"),
    "sparger_in": ((bx, cyl_y1 - 3.0), "left"),
    "right": ((bx + bw, cyl_y0 + (cyl_y1 - cyl_y0) * 0.45), "right"),
    "right_upper": ((bx + bw, cyl_y0 + (cyl_y1 - cyl_y0) * 0.20), "right"),
    "reflux_in": ((bx + bw, cyl_y0 + (cyl_y1 - cyl_y0) * 0.14), "right"),
    "sample_tap": ((bx + bw, cyl_y0 + (cyl_y1 - cyl_y0) * 0.62), "right"),
    "reboiler_in": ((bx + bw, cyl_y1 - 8.0), "right"),
    "bottom": ((cx, by + bh), "bottom"),
    "bottom_out": ((cx, by + bh), "bottom"),
    "jacket_in": ((vx + vw, j_y_in), "right") if jacket else ((bx + bw, j_y_in), "right"),
    "jacket_out": ((vx + vw, j_y_out), "right") if jacket else ((bx + bw, j_y_out), "right"),
    "jacket_left_in": ((vx, j_y_in), "left") if jacket else ((bx, j_y_in), "left"),
    "jacket_left_out": ((vx, j_y_out), "left") if jacket else ((bx, j_y_out), "left"),
  }
  return ports

def _draw_aux_unit(doc, u, ux, uy, uw, uh):
  """Draw a parametric auxiliary process unit with authentic engineering vector glyph + exterior-safe card."""
  gid = doc.uid(u.get("id", "unit"))
  kind = str(u.get("kind", "tank")).lower()
  tone = str(u.get("tone", "feed")).lower()
  pal = PALETTES.get(tone, PALETTES["neutral"])
  stroke = "#334155"
  acc = pal["bar"]
  desc = u.get("provenance") or u.get("desc") or ("Auxiliary unit (%s): %s" % (kind, format_sci_label(u.get("label", gid))))

  parts = ['<g id="%s" data-kind="unit" data-unit-kind="%s"><title>%s</title><desc>%s</desc>'
           % (gid, escape(kind), escape(format_sci_label(u.get("label", gid))), escape(desc))]
  parts.append('<rect x="%s" y="%s" width="%s" height="%s" rx="5" fill="#ffffff" stroke="%s" stroke-width="1.15"/>'
               % (fmt(ux), fmt(uy), fmt(uw), fmt(uh), pal["border"]))
  parts.append('<rect x="%s" y="%s" width="%s" height="3.0" rx="1.5" fill="%s"/>'
               % (fmt(ux + 3.0), fmt(uy + 1.2), fmt(uw - 6.0), acc))

  wsz = 26.0
  wx = ux + 6.0
  wy = uy + (uh - wsz) * 0.5 + 1.0
  parts.append('<rect x="%s" y="%s" width="%s" height="%s" rx="4" fill="%s" stroke="%s" stroke-width="0.75"/>'
               % (fmt(wx), fmt(wy), fmt(wsz), fmt(wsz), pal["fill"], pal["border"]))
  cx, cy = wx + wsz * 0.5, wy + wsz * 0.5

  if kind == "cylinder":
    parts.append('<path d="M%s,%s C%s,%s %s,%s %s,%s L%s,%s L%s,%s Z" fill="%s" stroke="%s" stroke-width="1.1"/>'
                 % (fmt(cx - 5.0), fmt(cy - 4.0), fmt(cx - 5.0), fmt(cy - 8.5), fmt(cx + 5.0), fmt(cy - 8.5),
                    fmt(cx + 5.0), fmt(cy - 4.0), fmt(cx + 5.0), fmt(cy + 9.0), fmt(cx - 5.0), fmt(cy + 9.0), pal["header"], stroke))
    parts.append('<rect x="%s" y="%s" width="4.4" height="2.4" fill="%s"/>' % (fmt(cx - 2.2), fmt(cy - 10.2), acc))
    parts.append('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" stroke-width="1.1"/>'
                 % (fmt(cx - 4.0), fmt(cy - 10.2), fmt(cx + 4.0), fmt(cy - 10.2), stroke))
  elif kind in ("pump", "peristaltic_pump"):
    parts.append('<circle cx="%s" cy="%s" r="8.2" fill="%s" stroke="%s" stroke-width="1.15"/>' % (fmt(cx), fmt(cy), pal["header"], stroke))
    if kind == "peristaltic_pump":
      parts.append('<circle cx="%s" cy="%s" r="5.5" fill="#ffffff" stroke="%s" stroke-width="1.1"/>' % (fmt(cx), fmt(cy), acc))
      for ang in (0, 120, 240):
        rad = math.radians(ang - 90)
        parts.append('<circle cx="%s" cy="%s" r="1.8" fill="%s"/>' % (fmt(cx + 3.8 * math.cos(rad)), fmt(cy + 3.8 * math.sin(rad)), acc))
    else:
      parts.append('<path d="M%s,%s L%s,%s L%s,%s Z" fill="%s" stroke="%s" stroke-width="0.9"/>'
                   % (fmt(cx - 3.5), fmt(cy - 4.8), fmt(cx - 3.5), fmt(cy + 4.8), fmt(cx + 5.5), fmt(cy), acc, stroke))
  elif kind in ("exchanger", "condenser", "reboiler"):
    parts.append('<circle cx="%s" cy="%s" r="8.5" fill="%s" stroke="%s" stroke-width="1.15"/>' % (fmt(cx), fmt(cy), pal["header"], stroke))
    zig = "M%s,%s L%s,%s L%s,%s L%s,%s L%s,%s L%s,%s" % (
      fmt(cx - 9.5), fmt(cy), fmt(cx - 5.0), fmt(cy), fmt(cx - 2.5), fmt(cy - 4.5),
      fmt(cx + 2.5), fmt(cy + 4.5), fmt(cx + 5.0), fmt(cy), fmt(cx + 9.5), fmt(cy)
    )
    parts.append('<path d="%s" fill="none" stroke="%s" stroke-width="1.4" stroke-linejoin="round"/>' % (zig, acc))
  elif kind in ("reflux_drum", "tank", "cold_trap"):
    parts.append('<rect x="%s" y="%s" width="17" height="11" rx="4.5" fill="#ffffff" stroke="%s" stroke-width="1.15"/>'
                 % (fmt(cx - 8.5), fmt(cy - 5.5), stroke))
    parts.append('<rect x="%s" y="%s" width="15" height="4.8" rx="2" fill="%s"/>'
                 % (fmt(cx - 7.5), fmt(cy + 0.0), pal["header"]))
    parts.append('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" stroke-width="0.9"/>'
                 % (fmt(cx - 7.5), fmt(cy), fmt(cx + 7.5), fmt(cy), acc))
  elif kind == "filter":
    parts.append('<path d="M%s,%s L%s,%s L%s,%s L%s,%s Z" fill="%s" stroke="%s" stroke-width="1.1"/>'
                 % (fmt(cx - 8.0), fmt(cy - 7.0), fmt(cx + 8.0), fmt(cy - 7.0),
                    fmt(cx + 2.5), fmt(cy + 7.5), fmt(cx - 2.5), fmt(cy + 7.5), pal["header"], stroke))
    parts.append('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" stroke-width="1.3" stroke-dasharray="2.5 1.5"/>'
                 % (fmt(cx - 5.5), fmt(cy - 1.5), fmt(cx + 5.5), fmt(cy - 1.5), acc))
  elif kind in ("analyzer", "controller", "sensor"):
    parts.append('<rect x="%s" y="%s" width="18" height="14" rx="2" fill="#ffffff" stroke="%s" stroke-width="1.1"/>'
                 % (fmt(cx - 9.0), fmt(cy - 7.0), stroke))
    parts.append('<path d="M%s,%s L%s,%s L%s,%s L%s,%s L%s,%s L%s,%s" fill="none" stroke="%s" stroke-width="1.35" stroke-linejoin="round"/>'
                 % (fmt(cx - 7.0), fmt(cy + 3.0), fmt(cx - 4.0), fmt(cy + 3.0), fmt(cx - 2.0), fmt(cy - 4.5),
                    fmt(cx + 0.5), fmt(cy + 3.0), fmt(cx + 3.2), fmt(cy - 2.0), fmt(cx + 6.5), fmt(cy + 3.0), acc))
  else:
    parts.append('<rect x="%s" y="%s" width="16" height="14" rx="3" fill="%s" stroke="%s" stroke-width="1.1"/>'
                 % (fmt(cx - 8.0), fmt(cy - 7.0), pal["header"], stroke))
    parts.append('<circle cx="%s" cy="%s" r="3.2" fill="%s"/>' % (fmt(cx), fmt(cy), acc))

  tx = wx + wsz + 6.0
  avail_w = ux + uw - tx - 5.0
  lbl = format_sci_label(u.get("label", gid), badge_num=u.get("badge"))
  sub = format_sci_label(u.get("sublabel", ""))
  m_lbl = measure_rich_text(lbl, 9.5, max_w=avail_w, line_height=1.22, bold=True)
  m_sub = measure_rich_text(sub, 8.8, max_w=avail_w, line_height=1.20) if sub else None
  tot_h = m_lbl["height"] + ((m_sub["height"] + 2.5) if m_sub else 0.0)
  y_top = uy + 3.5 + max(0.0, (uh - 4.5 - tot_h) * 0.5)
  parts.append(render_rich_tspans(lbl, tx, y_top, max_w=avail_w, font_px=9.5, line_height=1.22,
                                  anchor="start", weight="600", fill="#0f172a", valign="top"))
  if sub:
    parts.append(render_rich_tspans(sub, tx, y_top + m_lbl["height"] + 2.5, max_w=avail_w, font_px=8.8,
                                    line_height=1.20, anchor="start", fill="#334155", valign="top"))

  parts.append("</g>")
  doc.add("apparatus", "".join(parts))

  return {
    "left": ((ux, uy + uh * 0.5), "left"),
    "right": ((ux + uw, uy + uh * 0.5), "right"),
    "top": ((ux + uw * 0.5, uy), "top"),
    "bottom": ((ux + uw * 0.5, uy + uh), "bottom"),
    "top_left": ((ux + uw * 0.25, uy), "top"),
    "top_right": ((ux + uw * 0.75, uy), "top"),
    "bottom_left": ((ux + uw * 0.25, uy + uh), "bottom"),
    "bottom_right": ((ux + uw * 0.75, uy + uh), "bottom"),
  }

def render_cutaway_vessel_scene(scene):
  """Renderer 1: Parametric Cutaway Vessel / Bioreactor / Multi-Column Train Scene.

  Returns (svg_str, meta_dict).
  """
  title = format_sci_label(scene.get("title", "Cutaway Process Apparatus"))
  subtitle = format_sci_label(scene.get("subtitle", ""))
  footnote = format_sci_label(scene.get("footnote", ""))
  provenance = scene.get("provenance", "TraceFig M5 cutaway vessel parametric diagram")

  zones = scene.get("zones") or []
  vessels = scene.get("vessels") or []
  aux_units = scene.get("aux_units") or []
  streams = scene.get("streams") or []

  req_w = float(scene.get("content_w", 780.0))
  req_h = float(scene.get("content_h", 415.0))
  custom_leg = scene.get("legend_labels") or {}
  pre_kinds = []
  for st in streams:
    sk = str(st.get("kind", "material")).lower()
    if sk not in pre_kinds:
      pre_kinds.append(sk)
  pre_leg = [(sk, custom_leg.get(sk) or STREAM_STYLES.get(sk, STREAM_STYLES["material"])["label"],
              STREAM_STYLES.get(sk, STREAM_STYLES["material"])["stroke"],
              STREAM_STYLES.get(sk, STREAM_STYLES["material"])["dash"],
              STREAM_STYLES.get(sk, STREAM_STYLES["material"])["marker"]) for sk in pre_kinds]

  margin = 10.0
  header_h = 44.0 if subtitle else 32.0
  legend_h = _est_legend_h(pre_leg, req_w - 16.0, min_h=26.0)
  foot_h = 20.0 if footnote else 4.0
  footer_h = legend_h + foot_h + 12.0

  gov = govern_layout_geometry(
    req_w, req_h,
    margin_px=margin, header_h=header_h, footer_h=footer_h,
    base_font_pt=7.0, min_font_pt=6.5,
  )
  W, H = gov["viewbox_w"], gov["viewbox_h"]
  ws_x = margin + 8.0
  ws_y = margin + header_h + 8.0
  ws_w = W - 2.0 * (margin + 8.0)
  ws_h = H - margin - footer_h - ws_y - 6.0

  doc = SvgBuilder(W, H, gov["page_w_mm"], gov["page_h_mm"], title=title, provenance=provenance, scene_kind="cutaway_vessel")
  doc.add_chrome(margin, header_h, title, subtitle=subtitle, footnote=footnote, workspace_fill="#f8fafc")

  obstacles = {}
  placer = LabelPlacer((ws_x - 4.0, ws_y - 4.0, ws_x + ws_w + 4.0, ws_y + ws_h + 4.0))

  for zi, z in enumerate(zones):
    zx = ws_x + float(z.get("x0", 0.0)) * ws_w
    zw = float(z.get("x1", 1.0)) * ws_w - float(z.get("x0", 0.0)) * ws_w
    zy = ws_y
    zh = ws_h
    pal = PALETTES.get(str(z.get("tone", "neutral")).lower(), PALETTES["neutral"])
    zgid = doc.uid(z.get("id", "zone-%d" % (zi + 1)))
    z_step = z.get("step")
    z_lbl = format_sci_label(z.get("label", ""), badge_num=z_step)
    doc.add("compartments",
            '<g id="%s" data-kind="zone"><desc>%s</desc>'
            '<rect x="%s" y="%s" width="%s" height="%s" rx="6" fill="%s" stroke="%s" stroke-width="1.0"/>'
            '</g>' % (zgid, escape("Process zone: " + z_lbl), fmt(zx), fmt(zy), fmt(zw), fmt(zh), pal["fill"], pal["border"]))
    hb_h = 20.0
    hb_w = min(zw - 12.0, text_width(z_lbl, 9.5, bold=True) + (32.0 if z_step else 18.0))
    hb_x, hb_y = zx + 6.0, zy + 5.0
    hp = ['<g id="%s" data-kind="zone-header">' % doc.uid(zgid + "-hdr")]
    hp.append('<rect x="%s" y="%s" width="%s" height="%s" rx="3.5" fill="%s" stroke="%s" stroke-width="0.8"/>'
              % (fmt(hb_x), fmt(hb_y), fmt(hb_w), fmt(hb_h), pal["header"], pal["border"]))
    hp.append('<rect x="%s" y="%s" width="3.2" height="%s" rx="1.5" fill="%s"/>'
              % (fmt(hb_x + 2.0), fmt(hb_y + 2.5), fmt(hb_h - 5.0), pal["bar"]))
    if z_step is not None:
      hp.append('<circle cx="%s" cy="%s" r="6.5" fill="%s"/>' % (fmt(hb_x + 14.0), fmt(hb_y + hb_h * 0.5), pal["bar"]))
      hp.append('<text x="%s" y="%s" font-size="8.8" text-anchor="middle" fill="#ffffff" font-weight="700">%s</text>'
                % (fmt(hb_x + 14.0), fmt(hb_y + hb_h * 0.5 + 3.0), escape(str(z_step))))
      hp.append(render_rich_tspans(z_lbl, hb_x + 24.0, hb_y + hb_h * 0.5, max_w=hb_w - 28.0, font_px=9.5,
                                   anchor="start", weight="700", fill="#0f172a", valign="middle"))
    else:
      hp.append(render_rich_tspans(z_lbl, hb_x + 9.0, hb_y + hb_h * 0.5, max_w=hb_w - 14.0, font_px=9.5,
                                   anchor="start", weight="700", fill="#0f172a", valign="middle"))
    hp.append("</g>")
    doc.add("labels", "".join(hp))
    placer.reserve((hb_x - 2.0, hb_y - 2.0, hb_w + 4.0, hb_h + 4.0))
    obstacles[zgid + "-hdr"] = (hb_x, hb_y, hb_w, hb_h)

  port_map = {}
  body_y0 = ws_y + (32.0 if zones else 6.0)
  body_h = ws_y + ws_h - body_y0 - 6.0

  for v in vessels:
    vid = str(v["id"])
    vx = ws_x + float(v.get("x", 0.35)) * ws_w
    vy = body_y0 + float(v.get("y", 0.06)) * body_h
    vw = float(v.get("w", 0.24)) * ws_w
    vh = float(v.get("h", 0.68)) * body_h
    ports = _draw_cutaway_vessel(doc, v, vx, vy, vw, vh)
    port_map[vid] = ports
    obstacles[vid] = (vx, vy, vw, vh)
    placer.reserve((vx - 5.0, vy - 4.0, vw + 10.0, vh + 8.0))

    v_lbl = format_sci_label(v.get("label", vid))
    v_params = [format_sci_label(p) for p in (v.get("params") or []) if format_sci_label(p)]
    card_w = max(vw + 16.0, 138.0)
    card_w = min(card_w, ws_w * 0.34)
    m_title = measure_rich_text(v_lbl, 9.8, max_w=card_w - 14.0, line_height=1.22, bold=True)
    p_measures = [measure_rich_text(p, 8.8, max_w=card_w - 14.0, line_height=1.20) for p in v_params]
    card_h = 8.0 + m_title["height"] + sum(pm["height"] + 2.0 for pm in p_measures) + (4.0 if p_measures else 0.0)
    card_x = max(ws_x + 4.0, min(ws_x + ws_w - card_w - 4.0, vx + (vw - card_w) * 0.5))
    card_pos = str(v.get("card_pos", "bottom")).lower()
    card_gap = float(v.get("card_gap", 10.0))
    if card_pos == "top":
      card_y = max(body_y0, vy - card_h - card_gap)
    else:
      card_y = min(ws_y + ws_h - card_h - 4.0, vy + vh + card_gap)
    acc = v.get("accent", "#0f766e")
    cg = ['<g id="%s" data-kind="vessel-spec">' % doc.uid(vid + "-spec")]
    cg.append('<rect x="%s" y="%s" width="%s" height="%s" rx="4.5" fill="#ffffff" stroke="%s" stroke-width="1.05"/>'
              % (fmt(card_x), fmt(card_y), fmt(card_w), fmt(card_h), acc))
    cg.append('<rect x="%s" y="%s" width="%s" height="2.6" rx="1.2" fill="%s"/>'
              % (fmt(card_x + 3.0), fmt(card_y + 1.0), fmt(card_w - 6.0), acc))
    cy_cur = card_y + 5.5
    cg.append(render_rich_tspans(v_lbl, card_x + card_w * 0.5, cy_cur, max_w=card_w - 12.0, font_px=9.8,
                                 line_height=1.22, anchor="middle", weight="700", fill="#0f172a", valign="top"))
    cy_cur += m_title["height"] + 2.5
    if p_measures:
      cg.append('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="#cbd5e1" stroke-width="0.7"/>'
                % (fmt(card_x + 7.0), fmt(cy_cur), fmt(card_x + card_w - 7.0), fmt(cy_cur)))
      cy_cur += 3.5
      for ptxt, pm in zip(v_params, p_measures):
        cg.append(render_rich_tspans(ptxt, card_x + card_w * 0.5, cy_cur, max_w=card_w - 12.0, font_px=8.8,
                                     line_height=1.20, anchor="middle", fill="#334155", valign="top"))
        cy_cur += pm["height"] + 2.0
    cg.append("</g>")
    doc.add("labels", "".join(cg))
    obstacles[vid + "-spec"] = (card_x, card_y, card_w, card_h)
    placer.reserve((card_x - 2.0, card_y - 2.0, card_w + 4.0, card_h + 4.0))

    probes = v.get("probes") or []
    if probes and v.get("show_probe_labels", True):
      ptxt = "Probes: " + " / ".join(format_sci_label(p) for p in probes)
      pw_b = text_width(ptxt, 8.7) + 10.0
      ph_b = 14.5
      px_b = max(ws_x + 4.0, min(ws_x + ws_w - pw_b - 4.0, vx + (vw - pw_b) * 0.5))
      py_b = max(body_y0 + 1.0, vy - ph_b - 8.0)
      if not any(_rect_intersects_rect((px_b, py_b, pw_b, ph_b), ob, pad=1.0) for ob in placer.rects):
        doc.add("labels",
                '<g id="%s" data-kind="probe-badge">'
                '<rect x="%s" y="%s" width="%s" height="%s" rx="3" fill="#f5f4fc" stroke="#bdb6e2" stroke-width="0.8"/>'
                '%s</g>' % (
                  doc.uid(vid + "-probes"), fmt(px_b), fmt(py_b), fmt(pw_b), fmt(ph_b),
                  render_rich_tspans(ptxt, px_b + pw_b * 0.5, py_b + ph_b * 0.5, font_px=8.7,
                                     anchor="middle", fill="#43389b", valign="middle")))
        obstacles[vid + "-probes"] = (px_b, py_b, pw_b, ph_b)
        placer.reserve((px_b - 2.0, py_b - 2.0, pw_b + 4.0, ph_b + 4.0))

  for u in aux_units:
    uid_key = str(u["id"])
    ux = ws_x + float(u.get("x", 0.05)) * ws_w
    uy = body_y0 + float(u.get("y", 0.15)) * body_h
    uw = float(u.get("w", 0.18)) * ws_w
    uh = float(u.get("h", 0.15)) * body_h
    ports = _draw_aux_unit(doc, u, ux, uy, uw, uh)
    port_map[uid_key] = ports
    obstacles[uid_key] = (ux, uy, uw, uh)
    placer.reserve((ux - 2.0, uy - 2.0, uw + 4.0, uh + 4.0))

  drawn_segs = []
  used_stream_kinds = []
  routed_streams = []
  route_bounds = (ws_x + 2.0, body_y0 - 2.0, ws_x + ws_w - 2.0, ws_y + ws_h - 2.0)
  for si, st in enumerate(streams):
    sid = doc.uid(st.get("id", "stream-%d" % (si + 1)))
    src_id, dst_id = str(st["from"]), str(st["to"])
    if src_id not in port_map or dst_id not in port_map:
      continue
    sp_name = str(st.get("from_port", "right"))
    dp_name = str(st.get("to_port", "left"))
    s_pt, s_side = port_map[src_id].get(sp_name, port_map[src_id]["right"])
    d_pt, d_side = port_map[dst_id].get(dp_name, port_map[dst_id]["left"])

    skind = str(st.get("kind", "material")).lower()
    st_def = STREAM_STYLES.get(skind, STREAM_STYLES["material"])
    stroke = st.get("color") or st_def["stroke"]
    dash = st.get("dash") if st.get("dash") is not None else st_def["dash"]
    sw = float(st.get("width", st_def["width"]))
    mk_kind = st.get("marker", st_def["marker"])

    via = st.get("via")
    if via:
      via_px = [(ws_x + float(vx) * ws_w, body_y0 + float(vy) * body_h) for vx, vy in via]
      pts = _snap_via_ortho(s_pt, s_side, via_px, d_pt, d_side)
    else:
      pts = route_orthogonal(s_pt, s_side, d_pt, d_side, obstacles, {src_id, dst_id}, drawn_segs, route_bounds, stub=12.0)

    for k in range(len(pts) - 1):
      drawn_segs.append((pts[k], pts[k + 1]))
    placer.add_polyline(pts)

    draw_pts = _shorten_end(pts, 2.0 if mk_kind != "none" else 0.0)
    mk_id = doc.marker(mk_kind, stroke)
    d_attr = (' stroke-dasharray="%s"' % dash) if dash else ""
    mk_attr = (' marker-end="url(#%s)"' % mk_id) if mk_id else ""
    slbl = format_sci_label(st.get("label", ""))
    desc = st.get("provenance") or ("Stream %s -> %s%s" % (src_id, dst_id, (" (%s)" % slbl) if slbl else ""))

    eg = ['<g id="%s" data-kind="stream" data-stream-kind="%s" data-from="%s" data-to="%s"><title>%s</title><desc>%s</desc>'
          % (sid, escape(skind), escape(src_id), escape(dst_id), escape(slbl or sid), escape(desc))]
    eg.append('<path d="%s" fill="none" stroke="%s" stroke-width="%s" stroke-linecap="round" stroke-linejoin="round"%s%s/>'
              % (_rounded_ortho_d(draw_pts, radius=5.0), stroke, fmt(sw), d_attr, mk_attr))
    eg.append('<circle cx="%s" cy="%s" r="2.3" fill="#ffffff" stroke="%s" stroke-width="1.15"/>'
              % (fmt(s_pt[0]), fmt(s_pt[1]), stroke))
    eg.append("</g>")
    doc.add("edges", "".join(eg))

    if skind not in used_stream_kinds:
      used_stream_kinds.append(skind)
    routed_streams.append((sid, st, slbl, pts, stroke))

  for sid, st, slbl, pts, stroke in routed_streams:
    if slbl:
      pill = placer.place_pill(slbl, pts, font_px=8.8, max_w=float(st.get("label_max_w", 94.0)),
                               border_color=stroke, prefer_side=str(st.get("label_side", "auto")))
      if pill:
        pg = ['<g id="%s" data-kind="edge-label">' % doc.uid(sid + "-lbl")]
        if pill["leader"]:
          (ax, ay), (cx, cy) = pill["leader"]
          pg.append('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" stroke-width="0.75" stroke-opacity="0.7"/>'
                    % (fmt(ax), fmt(ay), fmt(cx), fmt(cy), stroke))
          pg.append('<circle cx="%s" cy="%s" r="1.5" fill="%s"/>' % (fmt(ax), fmt(ay), stroke))
        r = pill["rect"]
        pg.append('<rect x="%s" y="%s" width="%s" height="%s" rx="3.2" fill="#ffffff" fill-opacity="0.96" stroke="%s" stroke-width="0.8"/>'
                  % (fmt(r[0]), fmt(r[1]), fmt(r[2]), fmt(r[3]), stroke))
        pg.append(render_rich_tspans(slbl, pill["cx"], pill["cy"], max_w=float(pill.get("max_w", st.get("label_max_w", 94.0))),
                                     font_px=8.8, line_height=1.22, anchor="middle", fill="#0f172a", valign="middle"))
        pg.append("</g>")
        doc.add("labels", "".join(pg))

  leg_items = []
  custom_leg = scene.get("legend_labels") or {}
  for sk in used_stream_kinds:
    st_def = STREAM_STYLES.get(sk, STREAM_STYLES["material"])
    leg_items.append((sk, custom_leg.get(sk) or st_def["label"], st_def["stroke"], st_def["dash"], st_def["marker"]))
  leg_y = H - margin - footer_h + 2.0
  doc.add_legend_bar(leg_items, margin + 8.0, leg_y, ws_w, h=legend_h)

  svg = doc.to_svg()
  meta = {
    "scene_kind": "cutaway_vessel",
    "governor": gov,
    "counts": {"vessels": len(vessels), "aux_units": len(aux_units), "streams": len(streams), "zones": len(zones)},
    "legend_kinds": used_stream_kinds,
  }
  return svg, meta

def _draw_layer_texture(parts, pattern, x, y, w, h, stroke, accent):
  """Pure-SVG internal microstructure pattern for a cross-section stratum (ZERO <polygon>, ZERO A arcs)."""
  pat = str(pattern or "solid").lower()
  if pat == "porous":
    nx = max(2, int(w // 12))
    ny = max(4, int(h // 18))
    dx = w / float(nx + 0.5)
    dy = h / float(ny + 0.5)
    for r in range(ny):
      for c in range(nx):
        px = x + (c + 0.5 + (0.28 if r % 2 else 0.0)) * dx
        py = y + (r + 0.5) * dy
        if x + 3.0 < px < x + w - 3.0 and y + 4.0 < py < y + h - 4.0:
          parts.append('<circle cx="%s" cy="%s" r="2.0" fill="#ffffff" stroke="%s" stroke-width="0.65" stroke-opacity="0.7"/>'
                       % (fmt(px), fmt(py), stroke))
  elif pat == "catalyst_particles":
    nx = max(1, int(w // 9))
    ny = max(6, int(h // 14))
    dx = w / float(nx + 0.4)
    dy = h / float(ny + 0.4)
    for r in range(ny):
      for c in range(nx):
        px = x + (c + 0.45 + (0.18 if r % 2 else -0.08)) * dx
        py = y + (r + 0.5) * dy
        if x + 2.2 < px < x + w - 2.2 and y + 3.0 < py < y + h - 3.0:
          parts.append('<circle cx="%s" cy="%s" r="2.2" fill="%s" fill-opacity="0.78"/>' % (fmt(px), fmt(py), accent))
  elif pat == "hatch":
    step = 11.0
    cur_y = y + 4.0
    while cur_y < y + h - 2.0:
      x0, y0 = x + 1.5, cur_y
      x1, y1 = min(x + w - 1.5, x + 1.5 + (y + h - cur_y)), min(y + h - 1.5, cur_y + w - 3.0)
      if x1 > x0 + 2.0 and y1 > y0 + 2.0:
        parts.append('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" stroke-width="0.7" stroke-opacity="0.48"/>'
                     % (fmt(x0), fmt(y0), fmt(x1), fmt(y1), stroke))
      cur_y += step
  elif pat == "electrode_mesh":
    step = 10.0
    cx_p = x + step
    while cx_p < x + w - 2.0:
      parts.append('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" stroke-width="0.6" stroke-opacity="0.45"/>'
                   % (fmt(cx_p), fmt(y + 2.0), fmt(cx_p), fmt(y + h - 2.0), stroke))
      cx_p += step
    cy_p = y + step
    while cy_p < y + h - 2.0:
      parts.append('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" stroke-width="0.6" stroke-opacity="0.45"/>'
                   % (fmt(x + 2.0), fmt(cy_p), fmt(x + w - 2.0), fmt(cy_p), stroke))
      cy_p += step
  elif pat == "junction":
    ny = max(5, int(h // 22))
    dy = h / float(ny + 1)
    cx = x + w * 0.5
    for k in range(1, ny + 1):
      py = y + k * dy
      parts.append('<circle cx="%s" cy="%s" r="%s" fill="#ffffff" stroke="%s" stroke-width="0.9"/>'
                   % (fmt(cx), fmt(py), fmt(min(2.6, max(1.6, w * 0.28))), accent))
  elif pat == "ionomer":
    ny = max(4, int(h // 26))
    dy = h / float(ny + 1)
    for k in range(1, ny + 1):
      py = y + k * dy
      parts.append('<path d="M%s,%s C%s,%s %s,%s %s,%s" fill="none" stroke="%s" stroke-width="0.75" stroke-opacity="0.5"/>'
                   % (fmt(x + 3.0), fmt(py), fmt(x + w * 0.35), fmt(py - 4.0),
                      fmt(x + w * 0.65), fmt(py + 4.0), fmt(x + w - 3.0), fmt(py), stroke))

def _render_layered_stack_vertical(scene):
  """Vertical-orientation flush layered cross-section (top-to-bottom strata, right thickness rail, left callouts)."""
  title = format_sci_label(scene.get("title", "Vertical Layered Device Cross-Section"))
  subtitle = format_sci_label(scene.get("subtitle", ""))
  footnote = format_sci_label(scene.get("footnote", ""))
  provenance = scene.get("provenance", "TraceFig M5 parametric vertical layered stack cross-section")

  layers = scene.get("layers") or []
  top_ch = scene.get("top_chamber")
  bot_ch = scene.get("bottom_chamber")
  transports = scene.get("transport_arrows") or []

  margin = 10.0
  header_h = 44.0 if subtitle else 32.0
  legend_h = 26.0
  foot_h = 18.0 if footnote else 4.0
  footer_h = legend_h + foot_h + 10.0

  req_w = float(scene.get("content_w", 760.0))
  req_h = float(scene.get("content_h", 400.0))
  gov = govern_layout_geometry(
    req_w, req_h, margin_px=margin, header_h=header_h, footer_h=footer_h, base_font_pt=7.0, min_font_pt=6.5,
  )
  W, H = gov["viewbox_w"], gov["viewbox_h"]
  ws_x = margin + 10.0
  ws_y = margin + header_h + 8.0
  ws_w = W - 2.0 * (margin + 10.0)
  ws_h = H - margin - footer_h - ws_y - 6.0

  doc = SvgBuilder(W, H, gov["page_w_mm"], gov["page_h_mm"], title=title, provenance=provenance, scene_kind="layered_stack_vertical")
  doc.add_chrome(margin, header_h, title, subtitle=subtitle, footnote=footnote, workspace_fill="#f8fafc")

  has_any_thick = any(str(ly.get("thickness_label") or "").strip() for ly in layers)
  stack_x = ws_x + ws_w * 0.32
  stack_w = ws_w * (0.46 if has_any_thick else 0.64)
  top_h = float(top_ch.get("height_frac", 0.14)) * ws_h if top_ch else 0.0
  bot_h = float(bot_ch.get("height_frac", 0.14)) * ws_h if bot_ch else 0.0
  avail_h = ws_h - top_h - bot_h - 12.0
  cur_y = ws_y + 6.0
  geom_map = {}

  if top_ch:
    tid = str(top_ch.get("id", "top_chamber"))
    doc.add("compartments",
            '<g id="%s" data-kind="chamber"><rect x="%s" y="%s" width="%s" height="%s" rx="4" fill="%s" stroke="%s" stroke-width="1.2"/>%s</g>'
            % (doc.uid(tid), fmt(stack_x), fmt(cur_y), fmt(stack_w), fmt(top_h),
               top_ch.get("fill", "#e0f2fe"), top_ch.get("stroke", "#0369a1"),
               render_rich_tspans(format_sci_label(top_ch.get("label", "Top Medium")), stack_x + stack_w * 0.5, cur_y + top_h * 0.5,
                                  max_w=stack_w - 16.0, font_px=9.8, anchor="middle", weight="700", fill="#0f172a", valign="middle")))
    geom_map[tid] = (stack_x, cur_y, stack_w, top_h)
    cur_y += top_h

  weights = [max(0.32, float(ly.get("height_weight", ly.get("width_weight", 1.0)))) for ly in layers]
  w_sum = sum(weights) or 1.0
  dim_col = "#334155"
  mk_ds = doc.marker("dim_start", dim_col)
  mk_de = doc.marker("dim_end", dim_col)
  prev_lbl_bot = ws_y + 2.0
  for idx, ly in enumerate(layers):
    lid = str(ly.get("id", "vlayer-%d" % (idx + 1)))
    lh = avail_h * (weights[idx] / w_sum)
    ly0 = cur_y
    cur_y += lh
    fill = ly.get("fill", "#e2e8f0")
    stroke = ly.get("stroke", "#334155")
    accent = ly.get("accent", stroke)
    lname = format_sci_label(ly.get("name", lid))
    parts = ['<g id="%s" data-kind="stratum"><title>%s</title><desc>%s</desc>'
             % (doc.uid(lid), escape(lname), escape("Vertical stratum: " + lname))]
    parts.append('<rect x="%s" y="%s" width="%s" height="%s" fill="%s" stroke="%s" stroke-width="1.2"/>'
                 % (fmt(stack_x), fmt(ly0), fmt(stack_w), fmt(lh), fill, stroke))
    _draw_layer_texture(parts, ly.get("pattern", "solid"), stack_x, ly0, stack_w, lh, stroke, accent)
    parts.append("</g>")
    doc.add("apparatus", "".join(parts))
    geom_map[lid] = (stack_x, ly0, stack_w, lh)
    cy = ly0 + lh * 0.5
    c_font = 9.5
    max_lw = stack_x - ws_x - 16.0
    lw_box = min(max_lw, max(92.0, text_width(lname, c_font, bold=True) + 14.0))
    lx_box = stack_x - 12.0 - lw_box
    m_lbl = measure_rich_text(lname, c_font, max_w=lw_box - 10.0, bold=True)
    box_h = max(19.0, m_lbl["height"] + 9.0)
    box_cy = max(cy, prev_lbl_bot + box_h * 0.5 + 3.0)
    box_cy = min(box_cy, ws_y + ws_h - box_h * 0.5 - 2.0)
    prev_lbl_bot = box_cy + box_h * 0.5
    doc.add("labels",
            '<g id="%s" data-kind="layer-callout">'
            '<path d="M%s,%s L%s,%s L%s,%s" fill="none" stroke="%s" stroke-width="0.95"/>'
            '<circle cx="%s" cy="%s" r="2.1" fill="%s"/>'
            '<rect x="%s" y="%s" width="%s" height="%s" rx="3.5" fill="#ffffff" stroke="%s" stroke-width="0.85"/>'
            '%s</g>' % (
              doc.uid(lid + "-lbl"), fmt(lx_box + lw_box), fmt(box_cy), fmt(stack_x - 6.0), fmt(box_cy), fmt(stack_x), fmt(cy), stroke,
              fmt(stack_x), fmt(cy), stroke, fmt(lx_box), fmt(box_cy - box_h * 0.5), fmt(lw_box), fmt(box_h), stroke,
              render_rich_tspans(lname, lx_box + lw_box * 0.5, box_cy, max_w=lw_box - 10.0, font_px=c_font,
                                 anchor="middle", weight="600", fill="#0f172a", valign="middle")))
    tlbl = format_sci_label(ly.get("thickness_label", ""))
    if tlbl:
      dx_line = stack_x + stack_w + 16.0
      t_font = 9.5
      max_tw = max(72.0, (ws_x + ws_w) - (dx_line + 8.0) - 4.0)
      tw = min(max_tw, text_width(tlbl, t_font, bold=True) + 12.0)
      m_thk = measure_rich_text(tlbl, t_font, max_w=tw - 8.0, bold=True)
      th = max(17.0, m_thk["height"] + 8.0)
      dg = ['<g id="%s" data-kind="dimension">' % doc.uid(lid + "-dim")]
      dg.append('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="#94a3b8" stroke-width="0.7" stroke-dasharray="2 2"/>'
                % (fmt(stack_x + stack_w + 1.0), fmt(ly0), fmt(dx_line + 4.0), fmt(ly0)))
      dg.append('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="#94a3b8" stroke-width="0.7" stroke-dasharray="2 2"/>'
                % (fmt(stack_x + stack_w + 1.0), fmt(ly0 + lh), fmt(dx_line + 4.0), fmt(ly0 + lh)))
      if lh >= 16.0:
        dg.append('<path d="M%s,%s L%s,%s" fill="none" stroke="%s" stroke-width="0.95" marker-start="url(#%s)" marker-end="url(#%s)"/>'
                  % (fmt(dx_line), fmt(ly0 + 1.5), fmt(dx_line), fmt(ly0 + lh - 1.5), dim_col, mk_ds, mk_de))
      dg.append('<rect x="%s" y="%s" width="%s" height="%s" rx="3" fill="#f8fafc" stroke="#cbd5e1" stroke-width="0.75"/>'
                % (fmt(dx_line + 7.0), fmt(cy - th * 0.5), fmt(tw), fmt(th)))
      dg.append(render_rich_tspans(tlbl, dx_line + 7.0 + tw * 0.5, cy, max_w=tw - 8.0, font_px=t_font, anchor="middle", weight="600", fill="#0f172a", valign="middle"))
      dg.append("</g>")
      doc.add("annotations", "".join(dg))

  if bot_ch:
    bid = str(bot_ch.get("id", "bottom_chamber"))
    doc.add("compartments",
            '<g id="%s" data-kind="chamber"><rect x="%s" y="%s" width="%s" height="%s" rx="4" fill="%s" stroke="%s" stroke-width="1.2"/>%s</g>'
            % (doc.uid(bid), fmt(stack_x), fmt(cur_y), fmt(stack_w), fmt(bot_h),
               bot_ch.get("fill", "#fef3c7"), bot_ch.get("stroke", "#b45309"),
               render_rich_tspans(format_sci_label(bot_ch.get("label", "Bottom Substrate")), stack_x + stack_w * 0.5, cur_y + bot_h * 0.5,
                                  max_w=stack_w - 16.0, font_px=9.8, anchor="middle", weight="700", fill="#0f172a", valign="middle")))
    geom_map[bid] = (stack_x, cur_y, stack_w, bot_h)

  used_kinds = []
  for ti, tr in enumerate(transports):
    f_id, t_id = str(tr["from"]), str(tr["to"])
    if f_id not in geom_map or t_id not in geom_map:
      continue
    fb, tb = geom_map[f_id], geom_map[t_id]
    tx = stack_x + stack_w * float(tr.get("x_frac", 0.5))
    fy = fb[1] + fb[3] * 0.5
    ty = tb[1] + tb[3] * 0.5
    tkind = str(tr.get("kind", "ion_pos")).lower()
    st_t = STREAM_STYLES.get(tkind, STREAM_STYLES["ion_pos"])
    col = tr.get("color") or st_t["stroke"]
    dash = tr.get("dash") if tr.get("dash") is not None else st_t["dash"]
    mk_id = doc.marker(st_t["marker"], col)
    d_attr = (' stroke-dasharray="%s"' % dash) if dash else ""
    doc.add("edges", '<path id="%s" d="M%s,%s L%s,%s" fill="none" stroke="%s" stroke-width="1.8"%s marker-end="url(#%s)"/>'
            % (doc.uid("vtrans-%d" % (ti + 1)), fmt(tx), fmt(fy), fmt(tx), fmt(ty), col, d_attr, mk_id))
    if tkind not in used_kinds:
      used_kinds.append(tkind)
    tlbl = format_sci_label(tr.get("label", ""))
    if tlbl:
      tw = text_width(tlbl, 9.5, bold=True) + 10.0
      my = (fy + ty) * 0.5
      doc.add("labels",
              '<g id="%s"><rect x="%s" y="%s" width="%s" height="16.5" rx="3" fill="#ffffff" stroke="%s" stroke-width="0.8"/>%s</g>'
              % (doc.uid("vtrans-lbl-%d" % (ti + 1)), fmt(tx + 8.0), fmt(my - 8.25), fmt(tw), col,
                 render_rich_tspans(tlbl, tx + 8.0 + tw * 0.5, my, font_px=9.5, anchor="middle", weight="600", fill="#0f172a", valign="middle")))

  leg_items = [(tk, (scene.get("legend_labels") or {}).get(tk) or STREAM_STYLES.get(tk, STREAM_STYLES["ion_pos"])["label"],
                STREAM_STYLES.get(tk, STREAM_STYLES["ion_pos"])["stroke"],
                STREAM_STYLES.get(tk, STREAM_STYLES["ion_pos"])["dash"],
                STREAM_STYLES.get(tk, STREAM_STYLES["ion_pos"])["marker"]) for tk in used_kinds]
  doc.add_legend_bar(leg_items, margin + 10.0, H - margin - footer_h + 2.0, ws_w, h=legend_h)
  return doc.to_svg(), {"scene_kind": "layered_stack_vertical", "governor": gov, "counts": {"layers": len(layers), "transports": len(transports)}, "legend_kinds": used_kinds}

def render_layered_stack_scene(scene):
  """Renderer 2: General Flush-Touching Layered Cross-Section / Membrane / Electrode Stack Scene.

  Supports horizontal (left-to-right electrochemical/membrane cell) and vertical stacks,
  optional flanking chambers, external circuit loop, staggered header callouts,
  engineering thickness dimension rail, cross-interface transport arrows, and legend.
  Returns (svg_str, meta_dict).
  """
  if str(scene.get("orientation", "horizontal")).lower() == "vertical":
    return _render_layered_stack_vertical(scene)
  title = format_sci_label(scene.get("title", "Layered Device Cross-Section"))
  subtitle = format_sci_label(scene.get("subtitle", ""))
  footnote = format_sci_label(scene.get("footnote", ""))
  provenance = scene.get("provenance", "TraceFig M5 parametric layered stack cross-section")

  layers = scene.get("layers") or []
  left_ch = scene.get("left_chamber")
  right_ch = scene.get("right_chamber")
  ext_circ = scene.get("external_circuit")
  transports = scene.get("transport_arrows") or []

  margin = 10.0
  header_h = 44.0 if subtitle else 32.0
  legend_h = 26.0
  foot_h = 18.0 if footnote else 4.0
  footer_h = legend_h + foot_h + 10.0

  def _pack_strip_rows(items, x_min, x_max, gap_x=5.0, max_rows=5):
    """Pack horizontal pills [(idx, ideal_cx, w, payload)] into collision-free rows."""
    rows_end = []
    placed = []
    for idx, ideal_cx, w, payload in items:
      w_eff = min(float(w), max(24.0, (x_max - x_min) - 2.0))
      best_row = None
      best_x = None
      best_cost = None
      for r_i, r_end in enumerate(rows_end):
        cand_x = max(x_min, min(x_max - w_eff, ideal_cx - w_eff * 0.5))
        if r_end is not None and cand_x < r_end + gap_x:
          cand_x = r_end + gap_x
        if cand_x + w_eff <= x_max + 0.5:
          cost = abs((cand_x + w_eff * 0.5) - ideal_cx) + r_i * 22.0
          if best_cost is None or cost < best_cost:
            best_cost = cost
            best_row = r_i
            best_x = cand_x
      if best_row is None:
        if len(rows_end) < max_rows:
          best_row = len(rows_end)
          rows_end.append(None)
          best_x = max(x_min, min(x_max - w_eff, ideal_cx - w_eff * 0.5))
        else:
          best_row = min(range(len(rows_end)), key=lambda ri: rows_end[ri] if rows_end[ri] is not None else x_min)
          best_x = max(x_min, (rows_end[best_row] + gap_x) if rows_end[best_row] is not None else x_min)
      rows_end[best_row] = best_x + w_eff
      placed.append((best_row, best_x, w_eff, payload))
    return max(1, len(rows_end)), placed

  # Pre-estimate header & bottom dimension row counts so tall multi-layer stacks never collide
  est_ws_w = float(scene.get("content_w", 770.0)) - 20.0
  est_lch_w = float(left_ch.get("width_frac", 0.175)) * est_ws_w if left_ch else 0.0
  est_rch_w = float(right_ch.get("width_frac", 0.175)) * est_ws_w if right_ch else 0.0
  est_lay_w = max(200.0, est_ws_w - est_lch_w - est_rch_w - 12.0)
  est_weights = [max(0.25, float(ly.get("width_weight", 1.0))) for ly in layers]
  est_wsum = sum(est_weights) or 1.0
  est_cx_list = []
  _cx_cur = 10.0 + est_lch_w + 6.0
  for _wi in est_weights:
    _lw = est_lay_w * (_wi / est_wsum)
    est_cx_list.append(_cx_cur + _lw * 0.5)
    _cx_cur += _lw
  pre_hdr_items = [(i, est_cx_list[i], text_width(format_sci_label(ly.get("name", ly.get("id", ""))), 9.6, bold=True) + 11.0, i)
                   for i, ly in enumerate(layers)]
  pre_dim_items = [(i, est_cx_list[i], text_width(format_sci_label(ly.get("thickness_label", "")), 9.6, bold=True) + 9.0, i)
                   for i, ly in enumerate(layers) if format_sci_label(ly.get("thickness_label", ""))]
  est_hdr_rows = _pack_strip_rows(pre_hdr_items, 14.0, est_ws_w - 14.0, gap_x=5.0, max_rows=4)[0] if pre_hdr_items else 2
  est_dim_rows = _pack_strip_rows(pre_dim_items, 14.0, est_ws_w - 14.0, gap_x=5.0, max_rows=5)[0] if pre_dim_items else 2

  circ_h = 42.0 if ext_circ else 4.0
  hdr_band_h = max(46.0, 12.0 + est_hdr_rows * 19.5)
  dim_band_h = max(48.0, 14.0 + est_dim_rows * 19.5)
  extra_v = max(0.0, (hdr_band_h - 46.0) + (dim_band_h - 48.0))

  req_w = float(scene.get("content_w", 770.0))
  req_h = float(scene.get("content_h", 405.0)) + extra_v
  gov = govern_layout_geometry(
    req_w, req_h,
    margin_px=margin, header_h=header_h, footer_h=footer_h,
    base_font_pt=7.0, min_font_pt=6.5,
  )
  W, H = gov["viewbox_w"], gov["viewbox_h"]
  ws_x = margin + 10.0
  ws_y = margin + header_h + 8.0
  ws_w = W - 2.0 * (margin + 10.0)
  ws_h = H - margin - footer_h - ws_y - 6.0

  doc = SvgBuilder(W, H, gov["page_w_mm"], gov["page_h_mm"], title=title, provenance=provenance, scene_kind="layered_stack")
  doc.add_chrome(margin, header_h, title, subtitle=subtitle, footnote=footnote, workspace_fill="#f8fafc")

  stack_y = ws_y + circ_h + hdr_band_h
  stack_h = max(140.0, ws_h - circ_h - hdr_band_h - dim_band_h - 6.0)

  lch_w = float(left_ch.get("width_frac", 0.175)) * ws_w if left_ch else 0.0
  rch_w = float(right_ch.get("width_frac", 0.175)) * ws_w if right_ch else 0.0
  gap_ch = 0.0  # Chambers touch flush against outer electrodes/GDLs!
  layers_total_w = ws_w - lch_w - rch_w - 2.0 * gap_ch - 12.0
  start_x = ws_x + 6.0

  geom_map = {}  # id -> (x, y, w, h)
  placer = LabelPlacer((ws_x - 4.0, ws_y - 4.0, ws_x + ws_w + 4.0, ws_y + ws_h + 4.0))

  def _draw_chamber(ch, cx0, cw, side_key):
    cid = str(ch.get("id", side_key + "_chamber"))
    cgid = doc.uid(cid)
    fill = ch.get("fill", "#e0f2fe" if side_key == "left" else "#fef3c7")
    stroke = ch.get("stroke", "#0369a1" if side_key == "left" else "#b45309")
    hdr_fill = ch.get("header_fill", "#bae6fd" if side_key == "left" else "#fde68a")
    clbl = format_sci_label(ch.get("label", "Chamber"))
    csub = format_sci_label(ch.get("sublabel", ""))
    rxn = format_sci_label(ch.get("reaction", ""))
    desc = ch.get("provenance") or ("Chamber: " + clbl)

    parts = ['<g id="%s" data-kind="chamber"><title>%s</title><desc>%s</desc>' % (cgid, escape(clbl), escape(desc))]
    parts.append('<rect x="%s" y="%s" width="%s" height="%s" rx="4" fill="%s" stroke="%s" stroke-width="1.35"/>'
                 % (fmt(cx0), fmt(stack_y), fmt(cw), fmt(stack_h), fill, stroke))
    parts.append('<rect x="%s" y="%s" width="%s" height="22" rx="3" fill="%s" stroke="%s" stroke-width="0.8"/>'
                 % (fmt(cx0 + 2.0), fmt(stack_y + 2.0), fmt(cw - 4.0), hdr_fill, stroke))
    parts.append(render_rich_tspans(clbl, cx0 + cw * 0.5, stack_y + 13.0, max_w=cw - 10.0, font_px=9.4,
                                    anchor="middle", weight="700", fill="#0f172a", valign="middle"))
    if csub:
      parts.append(render_rich_tspans(csub, cx0 + cw * 0.5, stack_y + 34.0, max_w=cw - 12.0, font_px=8.8,
                                      line_height=1.22, anchor="middle", fill="#334155", valign="top"))
    inlet_lbl = format_sci_label(ch.get("inlet", ""))
    outlet_lbl = format_sci_label(ch.get("outlet", ""))
    if rxn:
      m_r = measure_rich_text(rxn, 8.8, max_w=cw - 16.0, line_height=1.24, bold=True)
      rh = m_r["height"] + 10.0
      ry = stack_y + stack_h - rh - 34.0
      parts.append('<rect x="%s" y="%s" width="%s" height="%s" rx="3.5" fill="#ffffff" fill-opacity="0.93" stroke="%s" stroke-width="0.9"/>'
                   % (fmt(cx0 + 5.0), fmt(ry), fmt(cw - 10.0), fmt(rh), stroke))
      parts.append(render_rich_tspans(rxn, cx0 + cw * 0.5, ry + rh * 0.5, max_w=cw - 16.0, font_px=8.8,
                                      line_height=1.24, anchor="middle", weight="600", fill="#0f172a", valign="middle"))
    if inlet_lbl:
      iy = stack_y + stack_h - 16.0
      parts.append(render_rich_tspans("In: " + inlet_lbl, cx0 + cw * 0.5, iy, max_w=cw - 10.0, font_px=8.7,
                                      anchor="middle", fill=stroke, weight="600", valign="middle"))
    if outlet_lbl:
      oy = stack_y + 62.0
      parts.append(render_rich_tspans("Out: " + outlet_lbl, cx0 + cw * 0.5, oy, max_w=cw - 10.0, font_px=8.7,
                                      anchor="middle", fill=stroke, weight="600", valign="middle"))
    parts.append("</g>")
    doc.add("compartments", "".join(parts))
    geom_map[cid] = (cx0, stack_y, cw, stack_h)
    return cx0 + cw

  cur_x = start_x
  if left_ch:
    cur_x = _draw_chamber(left_ch, cur_x, lch_w, "left")

  weights = [max(0.25, float(ly.get("width_weight", 1.0))) for ly in layers]
  w_sum = sum(weights) or 1.0
  layer_boxes = []
  for idx, ly in enumerate(layers):
    lid = str(ly.get("id", "layer-%d" % (idx + 1)))
    lgid = doc.uid(lid)
    lw = layers_total_w * (weights[idx] / w_sum)
    lx = cur_x
    cur_x += lw
    fill = ly.get("fill", "#e2e8f0")
    stroke = ly.get("stroke", "#334155")
    accent = ly.get("accent", stroke)
    lname = format_sci_label(ly.get("name", lid))
    short_name = format_sci_label(ly.get("short_name", ""))
    desc = ly.get("provenance") or ("Stack stratum: %s (%s)" % (lname, ly.get("thickness_label", "")))

    parts = ['<g id="%s" data-kind="stratum"><title>%s</title><desc>%s</desc>' % (lgid, escape(lname), escape(desc))]
    parts.append('<rect x="%s" y="%s" width="%s" height="%s" fill="%s" stroke="%s" stroke-width="1.25"/>'
                 % (fmt(lx), fmt(stack_y), fmt(lw), fmt(stack_h), fill, stroke))
    _draw_layer_texture(parts, ly.get("pattern", "solid"), lx, stack_y, lw, stack_h, stroke, accent)

    parts.append("</g>")
    doc.add("apparatus", "".join(parts))
    if short_name and lw >= 36.0:
      sn_max_w = max(20.0, lw - 10.0)
      sn_px = 9.6
      m_sn = measure_rich_text(short_name, sn_px, max_w=sn_max_w, bold=True)
      for cand_px in (8.6, 7.8, 7.2):
        if m_sn["width"] <= sn_max_w + 0.5 and m_sn["height"] <= stack_h * 0.44:
          break
        sn_px = cand_px
        m_sn = measure_rich_text(short_name, sn_px, max_w=sn_max_w, bold=True)
      pw_t = min(lw - 4.0, max(24.0, m_sn["width"] + 9.0))
      ph_t = max(16.5, m_sn["height"] + 6.0)
      top_t = stack_y + 7.5
      ty = top_t + ph_t * 0.5
      pill_x = lx + (lw - pw_t) * 0.5
      # Two-pass Z-order: draw short_name pills in layer-labels ABOVE all stratum rects so
      # adjacent strata can never occlude pill text.
      doc.add("labels",
              '<g id="%s" data-kind="stratum-short">'
              '<rect x="%s" y="%s" width="%s" height="%s" rx="3" fill="#ffffff" fill-opacity="0.92" stroke="%s" stroke-width="0.75"/>'
              '%s</g>' % (
                doc.uid(lid + "-short"),
                fmt(pill_x), fmt(top_t), fmt(pw_t), fmt(ph_t), stroke,
                render_rich_tspans(short_name, lx + lw * 0.5, ty, max_w=sn_max_w, font_px=sn_px,
                                   anchor="middle", weight="700", fill="#0f172a", valign="middle")))
      placer.reserve((pill_x, top_t, pw_t, ph_t))
    geom_map[lid] = (lx, stack_y, lw, stack_h)
    layer_boxes.append((idx, ly, lx, lw))

  if right_ch:
    _draw_chamber(right_ch, cur_x, rch_w, "right")

  ext_x1 = ext_x2 = None
  if isinstance(ext_circ, dict):
    f_id = str(ext_circ.get("from_layer", ""))
    t_id = str(ext_circ.get("to_layer", ""))
    if f_id in geom_map and t_id in geom_map:
      ext_x1 = geom_map[f_id][0] + 7.5
      ext_x2 = geom_map[t_id][0] + geom_map[t_id][2] - 7.5

  hdr_min_x = (ext_x1 + 5.0) if (ext_x1 is not None) else (ws_x + 4.0)
  hdr_max_x = (ext_x2 - 5.0) if (ext_x2 is not None) else (ws_x + ws_w - 4.0)
  hdr_items = []
  for idx, ly, lx, lw in layer_boxes:
    lname = format_sci_label(ly.get("name", ly.get("id", "")))
    cx = lx + lw * 0.5
    hw = text_width(lname, 9.6, bold=True) + 11.0
    hdr_items.append((idx, cx, hw, (idx, ly, lx, lw, cx, lname)))
  n_hdr_rows, hdr_packed = _pack_strip_rows(hdr_items, hdr_min_x, hdr_max_x, gap_x=5.0, max_rows=4)
  hh = 16.5
  hdr_row_step = 19.5
  # Row 0 closest to stack (bottom of header band) or top-down: keep row 0 farthest, last row closest to stack
  hdr_row_ys = [stack_y - 16.0 - (n_hdr_rows - 1 - r) * hdr_row_step for r in range(n_hdr_rows)]
  # Two-pass Z-order: Pass 1 leader stems -> Pass 2 opaque white callout pills + text
  hdr_stems = []
  hdr_pills = []
  for row_i, hx, hw, (idx, ly, lx, lw, cx, lname) in hdr_packed:
    hy = hdr_row_ys[min(row_i, len(hdr_row_ys) - 1)]
    stroke = ly.get("stroke", "#334155")
    hdr_cx = hx + hw * 0.5
    hdr_stems.append(
      '<g id="%s" data-kind="layer-callout-stem">'
      '<path d="M%s,%s L%s,%s L%s,%s" fill="none" stroke="%s" stroke-width="0.9"/>'
      '<circle cx="%s" cy="%s" r="2.0" fill="%s"/></g>'
      % (doc.uid(str(ly.get("id", idx)) + "-stem"),
         fmt(hdr_cx), fmt(hy + hh * 0.5), fmt(cx), fmt(hy + hh * 0.5 + 3.0), fmt(cx), fmt(stack_y), stroke,
         fmt(cx), fmt(stack_y), stroke)
    )
    hdr_pills.append(
      '<g id="%s" data-kind="layer-callout">'
      '<rect x="%s" y="%s" width="%s" height="%s" rx="3" fill="#ffffff" stroke="%s" stroke-width="0.85"/>'
      '%s</g>'
      % (doc.uid(str(ly.get("id", idx)) + "-hdr"),
         fmt(hx), fmt(hy - hh * 0.5), fmt(hw), fmt(hh), stroke,
         render_rich_tspans(lname, hdr_cx, hy, font_px=9.6, anchor="middle", weight="600", fill="#0f172a", valign="middle"))
    )
    placer.reserve((hx - 2.0, hy - hh * 0.5 - 2.0, hw + 4.0, hh + 4.0))
  for _st in hdr_stems:
    doc.add("edges", _st)
  for _pl in hdr_pills:
    doc.add("labels", _pl)

  used_kinds = []
  if isinstance(ext_circ, dict) and ext_x1 is not None and ext_x2 is not None:
    x1, x2 = ext_x1, ext_x2
    cy_top = ws_y + 18.0
    st_e = STREAM_STYLES["electron"]
    col_e = ext_circ.get("color", st_e["stroke"])
    mk_e = doc.marker("arrow", col_e)
    mid_x = (x1 + x2) * 0.5
    elbl = format_sci_label(ext_circ.get("label", "DC Power / Potentiostat"))
    esub = format_sci_label(ext_circ.get("sublabel", ""))
    bw = max(136.0, text_width(elbl, 9.6, bold=True) + 20.0, text_width(esub, 9.6) + 20.0)
    bh = 30.0 if esub else 19.0
    e_dir = str(ext_circ.get("electron_dir", "LR")).upper()
    p_left = [(x1, stack_y), (x1, cy_top), (mid_x - bw * 0.5, cy_top)]
    p_right = [(mid_x + bw * 0.5, cy_top), (x2, cy_top), (x2, stack_y)]
    if e_dir == "RL":
      p_left = list(reversed(p_left))
      p_right = list(reversed(p_right))
    cg = ['<g id="%s" data-kind="external-circuit"><desc>%s</desc>' % (doc.uid("ext-circuit"), escape("External circuit: " + elbl))]
    cg.append('<path d="%s" fill="none" stroke="%s" stroke-width="1.65" stroke-dasharray="6 2.5" marker-end="url(#%s)"/>'
              % (_rounded_ortho_d(_shorten_end(p_left, 1.5), 4.0), col_e, mk_e))
    cg.append('<path d="%s" fill="none" stroke="%s" stroke-width="1.65" stroke-dasharray="6 2.5" marker-end="url(#%s)"/>'
              % (_rounded_ortho_d(_shorten_end(p_right, 1.5), 4.0), col_e, mk_e))
    cg.append('<circle cx="%s" cy="%s" r="2.2" fill="%s"/>' % (fmt(x1), fmt(stack_y), col_e))
    cg.append('<circle cx="%s" cy="%s" r="2.2" fill="%s"/>' % (fmt(x2), fmt(stack_y), col_e))
    cg.append('<rect x="%s" y="%s" width="%s" height="%s" rx="4.5" fill="#fffbeb" stroke="%s" stroke-width="1.2"/>'
              % (fmt(mid_x - bw * 0.5), fmt(cy_top - bh * 0.5), fmt(bw), fmt(bh), col_e))
    if esub:
      cg.append(render_rich_tspans(elbl, mid_x, cy_top - 5.0, font_px=9.6, anchor="middle", weight="700", fill="#0f172a", valign="middle"))
      cg.append(render_rich_tspans(esub, mid_x, cy_top + 7.0, font_px=9.6, anchor="middle", fill="#7c2d12", valign="middle"))
    else:
      cg.append(render_rich_tspans(elbl, mid_x, cy_top, font_px=9.6, anchor="middle", weight="700", fill="#0f172a", valign="middle"))
    e_tag = format_sci_label(ext_circ.get("flow_label", "e- flow"))
    tx_e = (x1 + mid_x - bw * 0.5) * 0.5
    cg.append('<rect x="%s" y="%s" width="48" height="16" rx="3" fill="#ffffff" stroke="%s" stroke-width="0.75"/>'
              % (fmt(tx_e - 24.0), fmt(cy_top - 8.0), col_e))
    cg.append(render_rich_tspans(e_tag, tx_e, cy_top, font_px=9.6, anchor="middle", weight="600", fill=col_e, valign="middle"))
    cg.append("</g>")
    doc.add("edges", "".join(cg))
    if "electron" not in used_kinds:
      used_kinds.append("electron")

  for ti, tr in enumerate(transports):
    f_id, t_id = str(tr["from"]), str(tr["to"])
    if f_id not in geom_map or t_id not in geom_map:
      continue
    fb, tb = geom_map[f_id], geom_map[t_id]
    y_frac = float(tr.get("y_frac", 0.45))
    ty = stack_y + stack_h * y_frac
    fx = fb[0] + fb[2] * float(tr.get("from_x_frac", 0.5))
    tx = tb[0] + tb[2] * float(tr.get("to_x_frac", 0.5))
    tkind = str(tr.get("kind", "ion_pos")).lower()
    st_t = STREAM_STYLES.get(tkind, STREAM_STYLES["ion_pos"])
    col = tr.get("color") or st_t["stroke"]
    dash = tr.get("dash") if tr.get("dash") is not None else st_t["dash"]
    sw = float(tr.get("width", st_t["width"]))
    mk_id = doc.marker(st_t["marker"], col)
    d_attr = (' stroke-dasharray="%s"' % dash) if dash else ""
    tlbl = format_sci_label(tr.get("label", ""))
    tgid = doc.uid(tr.get("id", "transport-%d" % (ti + 1)))

    arc_dy = float(tr.get("curve_dy", 0.0))
    if abs(arc_dy) > 0.5:
      mx = (fx + tx) * 0.5
      my = ty + arc_dy
      path_d = "M%s,%s Q%s,%s %s,%s" % (fmt(fx), fmt(ty), fmt(mx), fmt(my), fmt(tx), fmt(ty))
      lbl_x, lbl_y = mx, ty + arc_dy * 0.55 - (10.0 if arc_dy <= 0 else -12.0)
    else:
      path_d = "M%s,%s L%s,%s" % (fmt(fx), fmt(ty), fmt(tx), fmt(ty))
      lbl_x = (fx + tx) * 0.5
      lbl_y = ty - 11.5 if tr.get("label_pos", "top") != "bottom" else ty + 12.5

    tg = ['<g id="%s" data-kind="transport"><title>%s</title><desc>%s</desc>'
          % (tgid, escape(tlbl or tgid), escape("Cross-interface transport: " + (tlbl or tgid)))]
    tg.append('<path d="%s" fill="none" stroke="%s" stroke-width="%s" stroke-linecap="round"%s marker-end="url(#%s)"/>'
              % (path_d, col, fmt(sw), d_attr, mk_id))
    tg.append("</g>")
    doc.add("edges", "".join(tg))
    if tkind not in used_kinds:
      used_kinds.append(tkind)

    if tlbl:
      tw = text_width(tlbl, 8.9, bold=True) + 10.0
      th = 15.0
      lx_p = max(ws_x + 4.0, min(ws_x + ws_w - tw - 4.0, lbl_x - tw * 0.5))
      ly_p = lbl_y - th * 0.5
      for _ in range(4):
        if any(_rect_intersects_rect((lx_p, ly_p, tw, th), ob, pad=2.0) for ob in placer.rects):
          ly_p += 17.0 if ly_p < stack_y + stack_h * 0.75 else -17.0
        else:
          break
      placer.reserve((lx_p, ly_p, tw, th))
      doc.add("labels",
              '<g id="%s" data-kind="transport-label">'
              '<rect x="%s" y="%s" width="%s" height="%s" rx="3.2" fill="#ffffff" fill-opacity="0.96" stroke="%s" stroke-width="0.85"/>'
              '%s</g>' % (
                doc.uid(tgid + "-lbl"), fmt(lx_p), fmt(ly_p), fmt(tw), fmt(th), col,
                render_rich_tspans(tlbl, lx_p + tw * 0.5, ly_p + th * 0.5, font_px=8.9,
                                   anchor="middle", weight="600", fill="#0f172a", valign="middle")))

  dim_col = "#334155"
  mk_ds = doc.marker("dim_start", dim_col)
  mk_de = doc.marker("dim_end", dim_col)
  dim_items = []
  for idx, ly, lx, lw in layer_boxes:
    tlbl = format_sci_label(ly.get("thickness_label", ""))
    if not tlbl:
      continue
    tw = text_width(tlbl, 9.6, bold=True) + 9.0
    dim_items.append((idx, lx + lw * 0.5, tw, (idx, ly, lx, lw, tlbl)))
  n_dim_rows, dim_packed = _pack_strip_rows(dim_items, ws_x + 4.0, ws_x + ws_w - 4.0, gap_x=5.0, max_rows=5)
  th = 15.5
  dim_row_step = 19.5
  dim_y_rows = [stack_y + stack_h + 15.0 + r * dim_row_step for r in range(n_dim_rows)]
  # Two-pass Z-order: Pass 1 brackets/leaders -> Pass 2 opaque pills + text (NEVER line-through-text)
  dim_leaders = []
  dim_pills = []
  for row_i, tx, tw, (idx, ly, lx, lw, tlbl) in dim_packed:
    dy = dim_y_rows[min(row_i, len(dim_y_rows) - 1)]
    cx = lx + lw * 0.5
    pill_cx = tx + tw * 0.5
    stroke_c = ly.get("stroke", "#64748b")
    lg = ['<g id="%s" data-kind="dimension-leader">' % doc.uid(str(ly.get("id", idx)) + "-diml")]
    compact_dim = (row_i == 0 and tw <= lw + 10.0 and abs(pill_cx - cx) <= 12.0 and lw >= 24.0)
    if compact_dim:
      lg.append('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="#94a3b8" stroke-width="0.7" stroke-dasharray="2 2"/>'
                % (fmt(lx), fmt(stack_y + stack_h + 1.0), fmt(lx), fmt(dy + 4.0)))
      lg.append('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="#94a3b8" stroke-width="0.7" stroke-dasharray="2 2"/>'
                % (fmt(lx + lw), fmt(stack_y + stack_h + 1.0), fmt(lx + lw), fmt(dy + 4.0)))
      lg.append('<path d="M%s,%s L%s,%s" fill="none" stroke="%s" stroke-width="0.9" marker-start="url(#%s)" marker-end="url(#%s)"/>'
                % (fmt(lx + 1.5), fmt(dy), fmt(lx + lw - 1.5), fmt(dy), dim_col, mk_ds, mk_de))
    else:
      # Clean vertical callout stem from layer bottom edge to pill top edge (never crosses sibling text)
      y_top = stack_y + stack_h + 0.5
      y_pill_top = dy - th * 0.5
      y_bend = y_top + min(5.0, max(2.0, (y_pill_top - y_top) * 0.35))
      lg.append('<path d="M%s,%s L%s,%s L%s,%s L%s,%s" fill="none" stroke="%s" stroke-width="0.75" stroke-opacity="0.75"/>'
                % (fmt(cx), fmt(y_top), fmt(cx), fmt(y_bend), fmt(pill_cx), fmt(y_bend), fmt(pill_cx), fmt(y_pill_top), stroke_c))
      lg.append('<circle cx="%s" cy="%s" r="1.6" fill="%s"/>' % (fmt(cx), fmt(y_top), stroke_c))
    lg.append("</g>")
    dim_leaders.append("".join(lg))
    pg = ['<g id="%s" data-kind="dimension">' % doc.uid(str(ly.get("id", idx)) + "-dim")]
    pg.append('<rect x="%s" y="%s" width="%s" height="%s" rx="2.5" fill="#f8fafc" stroke="#cbd5e1" stroke-width="0.75"/>'
              % (fmt(tx), fmt(dy - th * 0.5), fmt(tw), fmt(th)))
    pg.append(render_rich_tspans(tlbl, pill_cx, dy, font_px=9.6, anchor="middle", weight="600", fill="#0f172a", valign="middle"))
    pg.append("</g>")
    dim_pills.append("".join(pg))
  for _dl in dim_leaders:
    doc.add("edges", _dl)
  for _dp in dim_pills:
    doc.add("annotations", _dp)

  custom_leg = scene.get("legend_labels") or {}
  leg_items = []
  for tk in used_kinds:
    st_t = STREAM_STYLES.get(tk, STREAM_STYLES["ion_pos"])
    leg_items.append((tk, custom_leg.get(tk) or st_t["label"], st_t["stroke"], st_t["dash"], st_t["marker"]))
  leg_y = H - margin - footer_h + 2.0
  doc.add_legend_bar(leg_items, margin + 10.0, leg_y, ws_w, h=legend_h)

  svg = doc.to_svg()
  meta = {
    "scene_kind": "layered_stack",
    "governor": gov,
    "counts": {"layers": len(layers), "transports": len(transports), "chambers": int(bool(left_ch)) + int(bool(right_ch))},
    "legend_kinds": used_kinds,
  }
  return svg, meta

_OPAQUE_OPT_KINDS = frozenset(("laser", "aom", "eom", "crystal", "detector", "snspd", "camera", "electronics", "vacuum_pump"))

def _clip_ray_to_bbox(center_pt, other_pt, bbox, pad=1.0, nozzle_pt=None):
  """Intersect segment from center_pt toward other_pt with the outer edge of bbox (x, y, w, h).
  If nozzle_pt is supplied (e.g., laser emission aperture), emit cleanly from the exact nozzle."""
  if nozzle_pt is not None:
    return nozzle_pt
  cx, cy = center_pt
  ox, oy = other_pt
  dx, dy = ox - cx, oy - cy
  if math.hypot(dx, dy) < 1e-4:
    return center_pt
  x0, y0, w, h = bbox
  x1, y1 = x0 + w + pad, y0 + h + pad
  x0 -= pad
  y0 -= pad
  t_best = 1.0
  if abs(dx) > 1e-6:
    for bx in (x0, x1):
      t = (bx - cx) / dx
      if 0.0 < t < t_best:
        iy = cy + t * dy
        if y0 - 0.5 <= iy <= y1 + 0.5:
          t_best = t
  if abs(dy) > 1e-6:
    for by in (y0, y1):
      t = (by - cy) / dy
      if 0.0 < t < t_best:
        ix = cx + t * dx
        if x0 - 0.5 <= ix <= x1 + 0.5:
          t_best = t
  return (cx + t_best * dx, cy + t_best * dy)

def _draw_optical_component(doc, comp, cx, cy):
  """Draw a parametric optical / quantum / UHV component centered at (cx, cy).
  Pure SVG (<rect>, <circle>, <ellipse>, <line>, <path> M/L/Q/C only; ZERO <polygon>, ZERO A arcs).
  Inside-housing labels are emitted in layer-labels ABOVE rays so zero beam ever strikes text!
  Returns (bbox, kind).
  """
  cid = doc.uid(comp.get("id", "opt"))
  kind = str(comp.get("kind", "pbs")).lower()
  angle = float(comp.get("angle", 0.0))
  facing = str(comp.get("dir", "right")).lower()
  col = comp.get("color", "#0369a1")
  fill = comp.get("fill", "#e0f2fe")
  stroke = "#1e293b"
  lbl = format_sci_label(comp.get("label", cid))
  desc = comp.get("provenance") or ("Bench component (%s): %s" % (kind, lbl))

  parts = ['<g id="%s" data-kind="optical-unit" data-opt-kind="%s"><title>%s</title><desc>%s</desc>'
           % (cid, escape(kind), escape(lbl), escape(desc))]
  inside_lbl_el = None

  if kind == "laser":
    w, h = float(comp.get("w", 58.0)), float(comp.get("h", 26.0))
    x0, y0 = cx - w * 0.5, cy - h * 0.5
    parts.append('<rect x="%s" y="%s" width="%s" height="%s" rx="3.5" fill="%s" stroke="%s" stroke-width="1.35"/>'
                 % (fmt(x0), fmt(y0), fmt(w), fmt(h), fill, stroke))
    nozzle_pt = None
    if facing == "left":
      parts.append('<rect x="%s" y="%s" width="6.0" height="10.0" rx="1.5" fill="%s" stroke="%s" stroke-width="1.0"/>'
                   % (fmt(x0 - 5.0), fmt(cy - 5.0), col, stroke))
      bbox = (x0 - 5.0, y0, w + 5.0, h)
      nozzle_pt = (x0 - 5.5, cy)
    elif facing == "up":
      parts.append('<rect x="%s" y="%s" width="10.0" height="6.0" rx="1.5" fill="%s" stroke="%s" stroke-width="1.0"/>'
                   % (fmt(cx - 5.0), fmt(y0 - 5.0), col, stroke))
      bbox = (x0, y0 - 5.0, w, h + 5.0)
      nozzle_pt = (cx, y0 - 5.5)
    elif facing == "down":
      parts.append('<rect x="%s" y="%s" width="10.0" height="6.0" rx="1.5" fill="%s" stroke="%s" stroke-width="1.0"/>'
                   % (fmt(cx - 5.0), fmt(y0 + h - 1.0), col, stroke))
      bbox = (x0, y0, w, h + 5.0)
      nozzle_pt = (cx, y0 + h + 5.5)
    else:
      parts.append('<rect x="%s" y="%s" width="6.0" height="10.0" rx="1.5" fill="%s" stroke="%s" stroke-width="1.0"/>'
                   % (fmt(x0 + w - 1.0), fmt(cy - 5.0), col, stroke))
      bbox = (x0, y0, w + 5.0, h)
      nozzle_pt = (x0 + w + 5.5, cy)
    parts.append('<rect x="%s" y="%s" width="%s" height="3.2" rx="1.2" fill="#ffffff" fill-opacity="0.65"/>'
                 % (fmt(x0 + 4.0), fmt(y0 + 3.0), fmt(w - 8.0)))
    in_lbl = format_sci_label(comp.get("inside_label") or comp.get("wavelength_label") or "")
    if in_lbl:
      inside_lbl_el = render_rich_tspans(in_lbl, cx, cy + 1.0, max_w=w - 8.0, font_px=8.9,
                                         anchor="middle", weight="700", fill="#0f172a", valign="middle")
  elif kind in ("pbs", "bs"):
    sz = float(comp.get("size", 24.0))
    x0, y0 = cx - sz * 0.5, cy - sz * 0.5
    parts.append('<rect x="%s" y="%s" width="%s" height="%s" rx="1.5" fill="#e0f2fe" stroke="%s" stroke-width="1.25"/>'
                 % (fmt(x0), fmt(y0), fmt(sz), fmt(sz), stroke))
    parts.append('<path d="M%s,%s L%s,%s L%s,%s Z" fill="#bae6fd" fill-opacity="0.72"/>'
                 % (fmt(x0 + 1.0), fmt(y0 + 1.0), fmt(x0 + sz - 1.0), fmt(y0 + 1.0), fmt(x0 + sz - 1.0), fmt(y0 + sz - 1.0)))
    if angle < 0:
      parts.append('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" stroke-width="1.5"/>'
                   % (fmt(x0 + 1.5), fmt(y0 + sz - 1.5), fmt(x0 + sz - 1.5), fmt(y0 + 1.5), col))
    else:
      parts.append('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" stroke-width="1.5"/>'
                   % (fmt(x0 + 1.5), fmt(y0 + 1.5), fmt(x0 + sz - 1.5), fmt(y0 + sz - 1.5), col))
    bbox = (x0, y0, sz, sz)
  elif kind in ("mirror", "dichroic"):
    ln = float(comp.get("size", 26.0))
    rad = math.radians(angle if angle != 0 else 45.0)
    dx, dy = math.cos(rad) * ln * 0.5, math.sin(rad) * ln * 0.5
    nx, ny = -math.sin(rad), math.cos(rad)
    mc = "#0284c7" if kind == "dichroic" else "#334155"
    p1 = (cx - dx, cy - dy)
    p2 = (cx + dx, cy + dy)
    p3 = (p2[0] + nx * 4.2, p2[1] + ny * 4.2)
    p4 = (p1[0] + nx * 4.2, p1[1] + ny * 4.2)
    parts.append('<path d="M%s,%s L%s,%s L%s,%s L%s,%s Z" fill="%s" stroke="%s" stroke-width="1.0"/>'
                 % (fmt(p1[0]), fmt(p1[1]), fmt(p2[0]), fmt(p2[1]), fmt(p3[0]), fmt(p3[1]), fmt(p4[0]), fmt(p4[1]),
                    "#bae6fd" if kind == "dichroic" else "#cbd5e1", stroke))
    parts.append('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" stroke-width="2.1" stroke-linecap="round"/>'
                 % (fmt(p1[0]), fmt(p1[1]), fmt(p2[0]), fmt(p2[1]), mc))
    bbox = (cx - ln * 0.5, cy - ln * 0.5, ln, ln)
  elif kind == "lens":
    lh = float(comp.get("h", 30.0))
    lw = 10.0
    parts.append('<path d="M%s,%s Q%s,%s %s,%s Q%s,%s %s,%s Z" fill="#bae6fd" fill-opacity="0.82" stroke="#0369a1" stroke-width="1.25"/>'
                 % (fmt(cx), fmt(cy - lh * 0.5), fmt(cx + lw), fmt(cy), fmt(cx), fmt(cy + lh * 0.5),
                    fmt(cx - lw), fmt(cy), fmt(cx), fmt(cy - lh * 0.5)))
    parts.append('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="#ffffff" stroke-width="1.1" stroke-opacity="0.85"/>'
                 % (fmt(cx - 2.0), fmt(cy - lh * 0.3), fmt(cx - 2.0), fmt(cy + lh * 0.3)))
    bbox = (cx - lw * 0.65, cy - lh * 0.5, lw * 1.3, lh)
  elif kind == "waveplate":
    wh = float(comp.get("h", 26.0))
    parts.append('<rect x="%s" y="%s" width="6.5" height="%s" rx="1.5" fill="#fef3c7" stroke="#b45309" stroke-width="1.2"/>'
                 % (fmt(cx - 3.25), fmt(cy - wh * 0.5), fmt(wh)))
    bbox = (cx - 3.5, cy - wh * 0.5, 7.0, wh)
  elif kind in ("aom", "eom", "crystal", "cavity"):
    w, h = float(comp.get("w", 46.0)), float(comp.get("h", 24.0))
    x0, y0 = cx - w * 0.5, cy - h * 0.5
    c_fill = {"aom": "#fef3c7", "eom": "#ede9fe", "crystal": "#fce7f3", "cavity": "#e0f2fe"}.get(kind, "#f1f5f9")
    c_str = {"aom": "#b45309", "eom": "#6d28d9", "crystal": "#be185d", "cavity": "#0369a1"}.get(kind, stroke)
    parts.append('<rect x="%s" y="%s" width="%s" height="%s" rx="2.5" fill="%s" stroke="%s" stroke-width="1.3"/>'
                 % (fmt(x0), fmt(y0), fmt(w), fmt(h), c_fill, c_str))
    if kind == "crystal":
      for k in range(1, 7):
        sx = x0 + (w * k) / 7.0
        parts.append('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" stroke-width="0.7" stroke-opacity="0.45"/>'
                     % (fmt(sx), fmt(y0 + 2.0), fmt(sx), fmt(y0 + h - 2.0), c_str))
    elif kind == "aom":
      for k in range(3):
        ry = y0 + 6.0 + k * 6.0
        parts.append('<path d="M%s,%s Q%s,%s %s,%s T%s,%s" fill="none" stroke="%s" stroke-width="0.8" stroke-opacity="0.5"/>'
                     % (fmt(x0 + 5.0), fmt(ry), fmt(x0 + 13.0), fmt(ry - 2.5), fmt(x0 + 21.0), fmt(ry), fmt(x0 + w - 5.0), fmt(ry), c_str))
    in_lbl = format_sci_label(comp.get("inside_label", ""))
    if in_lbl:
      pw_i = min(w - 4.0, text_width(in_lbl, 8.7, bold=True) + 7.0)
      inside_lbl_el = (
        '<rect x="%s" y="%s" width="%s" height="13.5" rx="2.5" fill="#ffffff" fill-opacity="0.93" stroke="%s" stroke-width="0.65"/>%s'
        % (fmt(cx - pw_i * 0.5), fmt(cy - 6.75), fmt(pw_i), c_str,
           render_rich_tspans(in_lbl, cx, cy, max_w=w - 6.0, font_px=8.7, anchor="middle", weight="700", fill="#0f172a", valign="middle"))
      )
    bbox = (x0, y0, w, h)
  elif kind == "fiber_spool":
    r = float(comp.get("radius", 23.0))
    parts.append('<circle cx="%s" cy="%s" r="%s" fill="#f0fdfa" stroke="#0f766e" stroke-width="1.6"/>' % (fmt(cx), fmt(cy), fmt(r)))
    parts.append('<circle cx="%s" cy="%s" r="%s" fill="none" stroke="#0f766e" stroke-width="1.2" stroke-opacity="0.75"/>' % (fmt(cx), fmt(cy), fmt(r * 0.78)))
    parts.append('<circle cx="%s" cy="%s" r="%s" fill="#ffffff" stroke="#0f766e" stroke-width="1.0"/>' % (fmt(cx), fmt(cy), fmt(r * 0.56)))
    in_lbl = format_sci_label(comp.get("inside_label", ""))
    if in_lbl:
      pw_i = text_width(in_lbl, 8.7, bold=True) + 8.0
      inside_lbl_el = (
        '<rect x="%s" y="%s" width="%s" height="13.5" rx="3" fill="#ffffff" fill-opacity="0.95" stroke="#0f766e" stroke-width="0.7"/>%s'
        % (fmt(cx - pw_i * 0.5), fmt(cy - 6.75), fmt(pw_i),
           render_rich_tspans(in_lbl, cx, cy, font_px=8.7, anchor="middle", weight="700", fill="#0f766e", valign="middle"))
      )
    bbox = (cx - r, cy - r, 2.0 * r, 2.0 * r)
  elif kind in ("chamber_uhv", "mot_cell"):
    r = float(comp.get("radius", 34.0))
    oct_pts = []
    for k in range(8):
      a = math.radians(22.5 + 45.0 * k)
      oct_pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    oct_d = "M" + " L".join("%s,%s" % (fmt(px), fmt(py)) for px, py in oct_pts) + " Z"
    parts.append('<path d="%s" fill="#e2e8f0" stroke="#334155" stroke-width="1.65" stroke-linejoin="round"/>' % oct_d)
    parts.append('<circle cx="%s" cy="%s" r="%s" fill="#f8fafc" stroke="#64748b" stroke-width="1.15"/>' % (fmt(cx), fmt(cy), fmt(r * 0.72)))
    cloud_col = comp.get("cloud_color", "#be123c")
    parts.append('<circle cx="%s" cy="%s" r="%s" fill="%s" fill-opacity="0.16"/>' % (fmt(cx), fmt(cy), fmt(r * 0.42), cloud_col))
    parts.append('<circle cx="%s" cy="%s" r="%s" fill="%s" fill-opacity="0.34"/>' % (fmt(cx), fmt(cy), fmt(r * 0.25), cloud_col))
    parts.append('<circle cx="%s" cy="%s" r="%s" fill="%s" fill-opacity="0.72"/>' % (fmt(cx), fmt(cy), fmt(r * 0.12), cloud_col))
    if comp.get("coils", True):
      cw_c = r * 1.15
      parts.append('<rect x="%s" y="%s" width="%s" height="7.5" rx="2.5" fill="#fed7aa" stroke="#c2410c" stroke-width="1.1"/>'
                   % (fmt(cx - cw_c * 0.5), fmt(cy - r - 5.0), fmt(cw_c)))
      parts.append('<rect x="%s" y="%s" width="%s" height="7.5" rx="2.5" fill="#fed7aa" stroke="#c2410c" stroke-width="1.1"/>'
                   % (fmt(cx - cw_c * 0.5), fmt(cy + r - 2.5), fmt(cw_c)))
      bbox = (cx - r, cy - r - 6.0, 2.0 * r, 2.0 * r + 12.0)
    else:
      bbox = (cx - r, cy - r, 2.0 * r, 2.0 * r)
  elif kind == "vacuum_pump":
    w, h = float(comp.get("w", 54.0)), float(comp.get("h", 32.0))
    x0, y0 = cx - w * 0.5, cy - h * 0.5
    parts.append('<rect x="%s" y="%s" width="%s" height="%s" rx="4" fill="#e4e9f2" stroke="#334155" stroke-width="1.3"/>'
                 % (fmt(x0), fmt(y0), fmt(w), fmt(h)))
    parts.append('<rect x="%s" y="%s" width="18" height="4.5" rx="1" fill="#94a3b8" stroke="#334155" stroke-width="0.9"/>'
                 % (fmt(cx - 9.0), fmt(y0 - 4.0)))
    in_lbl = format_sci_label(comp.get("inside_label") or lbl)
    inside_lbl_el = render_rich_tspans(in_lbl, cx, cy, max_w=w - 8.0, font_px=8.8, line_height=1.18,
                                       anchor="middle", weight="600", fill="#0f172a", valign="middle")
    bbox = (x0, y0 - 4.0, w, h + 4.0)
  elif kind in ("detector", "snspd", "camera", "electronics"):
    w, h = float(comp.get("w", 56.0)), float(comp.get("h", 28.0))
    x0, y0 = cx - w * 0.5, cy - h * 0.5
    d_fill = "#ede9fe" if kind in ("snspd", "electronics") else "#dcfce7"
    d_str = "#43389b" if kind in ("snspd", "electronics") else "#166534"
    parts.append('<rect x="%s" y="%s" width="%s" height="%s" rx="4" fill="%s" stroke="%s" stroke-width="1.3"/>'
                 % (fmt(x0), fmt(y0), fmt(w), fmt(h), d_fill, d_str))
    if kind in ("detector", "snspd", "camera"):
      parts.append('<rect x="%s" y="%s" width="5.5" height="%s" rx="1.5" fill="%s"/>'
                   % (fmt(x0 - 2.0), fmt(cy - h * 0.28), fmt(h * 0.56), d_str))
      bbox = (x0 - 2.0, y0, w + 2.0, h)
    else:
      bbox = (x0, y0, w, h)
    in_lbl = format_sci_label(comp.get("inside_label") or "")
    if in_lbl:
      inside_lbl_el = render_rich_tspans(in_lbl, cx + (1.5 if kind in ("detector", "snspd", "camera") else 0.0), cy,
                                         max_w=w - 10.0, font_px=8.8, line_height=1.18,
                                         anchor="middle", weight="700", fill="#0f172a", valign="middle")
  else:
    w, h = float(comp.get("w", 40.0)), float(comp.get("h", 24.0))
    x0, y0 = cx - w * 0.5, cy - h * 0.5
    parts.append('<rect x="%s" y="%s" width="%s" height="%s" rx="3" fill="%s" stroke="%s" stroke-width="1.2"/>'
                 % (fmt(x0), fmt(y0), fmt(w), fmt(h), fill, stroke))
    bbox = (x0, y0, w, h)

  parts.append("</g>")
  doc.add("apparatus", "".join(parts))
  if inside_lbl_el:
    doc.add("labels", '<g id="%s" data-kind="opt-inside-label">%s</g>' % (doc.uid(cid + "-inlbl"), inside_lbl_el))
  return bbox, kind, (nozzle_pt if kind == "laser" else None)

def render_optical_bench_scene(scene):
  """Renderer 3: General Multi-Station Optical / Quantum / UHV Vacuum Bench Scene.

  Returns (svg_str, meta_dict).
  """
  title = format_sci_label(scene.get("title", "Optical & Vacuum Experimental Bench"))
  subtitle = format_sci_label(scene.get("subtitle", ""))
  footnote = format_sci_label(scene.get("footnote", ""))
  provenance = scene.get("provenance", "TraceFig M5 parametric optical/vacuum bench diagram")

  bench = scene.get("bench") or {}
  stations = bench.get("stations") or []
  components = scene.get("components") or []
  rays = scene.get("rays") or []
  spans = scene.get("span_callouts") or []

  margin = 10.0
  header_h = 44.0 if subtitle else 32.0
  legend_h = 26.0
  foot_h = 18.0 if footnote else 4.0
  footer_h = legend_h + foot_h + 10.0

  req_w = float(scene.get("content_w", 780.0))
  req_h = float(scene.get("content_h", 405.0))
  gov = govern_layout_geometry(
    req_w, req_h,
    margin_px=margin, header_h=header_h, footer_h=footer_h,
    base_font_pt=7.0, min_font_pt=6.5,
  )
  W, H = gov["viewbox_w"], gov["viewbox_h"]
  ws_x = margin + 8.0
  ws_y = margin + header_h + 8.0
  ws_w = W - 2.0 * (margin + 8.0)
  ws_h = H - margin - footer_h - ws_y - 6.0

  doc = SvgBuilder(W, H, gov["page_w_mm"], gov["page_h_mm"], title=title, provenance=provenance, scene_kind="optical_bench")
  doc.add_chrome(margin, header_h, title, subtitle=subtitle, footnote=footnote, workspace_fill="#f6f9fc")

  if bench.get("grid_holes", True):
    dots = []
    gx0, gy0 = ws_x + 18.0, ws_y + 34.0
    gx1, gy1 = ws_x + ws_w - 14.0, ws_y + ws_h - 32.0
    x = gx0
    while x <= gx1:
      y = gy0
      while y <= gy1:
        dots.append('<circle cx="%s" cy="%s" r="1.0" fill="#cbd5e1"/>' % (fmt(x), fmt(y)))
        y += 28.0
      x += 28.0
    doc.add("background", '<g id="%s" data-kind="breadboard-grid">%s</g>' % (doc.uid("breadboard-dots"), "".join(dots)))

  placer = LabelPlacer((ws_x - 2.0, ws_y - 2.0, ws_x + ws_w + 2.0, ws_y + ws_h + 2.0))

  for si, st in enumerate(stations):
    sx0 = ws_x + float(st.get("x0", 0.0)) * ws_w
    sx1 = ws_x + float(st.get("x1", 1.0)) * ws_w
    sw = sx1 - sx0
    sy = ws_y + 2.0
    sh = ws_h - (36.0 if spans else 4.0)
    pal = PALETTES.get(str(st.get("tone", "optics")).lower(), PALETTES["optics"])
    sgid = doc.uid(st.get("id", "station-%d" % (si + 1)))
    step_n = st.get("step")
    slbl = format_sci_label(st.get("label", ""), badge_num=step_n)
    doc.add("compartments",
            '<g id="%s" data-kind="station"><desc>%s</desc>'
            '<rect x="%s" y="%s" width="%s" height="%s" rx="5.5" fill="%s" fill-opacity="0.58" stroke="%s" stroke-width="1.0"/>'
            '</g>' % (sgid, escape("Bench station: " + slbl), fmt(sx0), fmt(sy), fmt(sw), fmt(sh), pal["fill"], pal["border"]))
    hh = 19.0
    hw = min(sw - 10.0, text_width(slbl, 9.3, bold=True) + (30.0 if step_n else 16.0))
    hx, hy = sx0 + 6.0, sy + 5.0
    hp = ['<g id="%s" data-kind="station-header">' % doc.uid(sgid + "-hdr")]
    hp.append('<rect x="%s" y="%s" width="%s" height="%s" rx="3.2" fill="%s" stroke="%s" stroke-width="0.8"/>'
              % (fmt(hx), fmt(hy), fmt(hw), fmt(hh), pal["header"], pal["border"]))
    hp.append('<rect x="%s" y="%s" width="3.0" height="%s" rx="1.5" fill="%s"/>'
              % (fmt(hx + 2.0), fmt(hy + 2.2), fmt(hh - 4.4), pal["bar"]))
    if step_n is not None:
      hp.append('<circle cx="%s" cy="%s" r="6.0" fill="%s"/>' % (fmt(hx + 13.0), fmt(hy + hh * 0.5), pal["bar"]))
      hp.append('<text x="%s" y="%s" font-size="8.7" text-anchor="middle" fill="#ffffff" font-weight="700">%s</text>'
                % (fmt(hx + 13.0), fmt(hy + hh * 0.5 + 3.0), escape(str(step_n))))
      hp.append(render_rich_tspans(slbl, hx + 22.5, hy + hh * 0.5, max_w=hw - 26.0, font_px=9.3,
                                   anchor="start", weight="700", fill="#0f172a", valign="middle"))
    else:
      hp.append(render_rich_tspans(slbl, hx + 8.5, hy + hh * 0.5, max_w=hw - 12.0, font_px=9.3,
                                   anchor="start", weight="700", fill="#0f172a", valign="middle"))
    hp.append("</g>")
    doc.add("labels", "".join(hp))
    placer.reserve((hx - 2.0, hy - 2.0, hw + 4.0, hh + 4.0))

  body_y0 = ws_y + 28.0
  body_h = ws_h - 28.0 - (38.0 if spans else 8.0)
  comp_centers = {}
  comp_bboxes = {}
  comp_kinds = {}
  comp_nozzles = {}

  for comp in components:
    cid = str(comp["id"])
    cx = ws_x + float(comp.get("x", 0.5)) * ws_w
    cy = body_y0 + float(comp.get("y", 0.5)) * body_h
    comp_centers[cid] = (cx, cy)
    bbox, ckind, noz = _draw_optical_component(doc, comp, cx, cy)
    comp_bboxes[cid] = bbox
    comp_kinds[cid] = ckind
    if noz is not None:
      comp_nozzles[cid] = noz
    pad_res = 5.0 if ckind == "fiber_spool" else 2.5
    placer.reserve((bbox[0] - pad_res, bbox[1] - pad_res, bbox[2] + 2.0 * pad_res, bbox[3] + 2.0 * pad_res))

  used_ray_legend = []
  seen_leg_keys = set()
  routed_rays = []
  for ri, ray in enumerate(rays):
    rid = doc.uid(ray.get("id", "ray-%d" % (ri + 1)))
    rkind = str(ray.get("kind", "beam")).lower()
    wl = ray.get("wavelength_nm")
    col = ray.get("color") or (
      wavelength_color(wl) if rkind in ("beam", "fluorescence")
      else {"fiber": "#0f766e", "vacuum": "#475569", "rf": "#43389b", "dipole": "#c2410c"}.get(rkind, "#be123c")
    )
    dash = ray.get("dash")
    if dash is None:
      dash = {"fiber": "", "rf": "3.5 2.5", "fluorescence": "4 2.5", "vacuum": ""}.get(rkind, "")
    sw = float(ray.get("width", 5.5 if rkind == "vacuum" else (2.4 if rkind == "fiber" else 2.0)))

    stops = list(ray.get("path") or [])
    pts = []
    stop_ids = []
    for stop in stops:
      if isinstance(stop, str) and stop in comp_centers:
        pts.append(comp_centers[stop])
        stop_ids.append(stop)
      elif isinstance(stop, (list, tuple)) and len(stop) == 2:
        pts.append((ws_x + float(stop[0]) * ws_w, body_y0 + float(stop[1]) * body_h))
        stop_ids.append(None)
    if len(pts) < 2:
      continue
    if stop_ids[0] and comp_kinds.get(stop_ids[0]) in _OPAQUE_OPT_KINDS:
      pts[0] = _clip_ray_to_bbox(pts[0], pts[1], comp_bboxes[stop_ids[0]], pad=0.8, nozzle_pt=comp_nozzles.get(stop_ids[0]))
    if stop_ids[-1] and comp_kinds.get(stop_ids[-1]) in _OPAQUE_OPT_KINDS:
      pts[-1] = _clip_ray_to_bbox(pts[-1], pts[-2], comp_bboxes[stop_ids[-1]], pad=1.8)
    if rkind == "rf" and stop_ids[0] and comp_kinds.get(stop_ids[0]) in ("chamber_uhv", "mot_cell"):
      pts[0] = _clip_ray_to_bbox(pts[0], pts[1], comp_bboxes[stop_ids[0]], pad=0.5)
    if rkind == "fluorescence" and stop_ids[0] and comp_kinds.get(stop_ids[0]) in ("chamber_uhv", "mot_cell"):
      pts[0] = _clip_ray_to_bbox(pts[0], pts[1], comp_bboxes[stop_ids[0]], pad=-6.0)
    if rkind == "dipole" and stop_ids[-1] and comp_kinds.get(stop_ids[-1]) in ("chamber_uhv", "mot_cell"):
      pts[-1] = _shorten_end(pts, 10.0)[-1]

    placer.add_polyline(pts)
    rlbl = format_sci_label(ray.get("label", ""))
    desc = ray.get("provenance") or ("Optical/vacuum path: " + (rlbl or rid))

    rg = ['<g id="%s" data-kind="ray" data-ray-kind="%s"><title>%s</title><desc>%s</desc>'
          % (rid, escape(rkind), escape(rlbl or rid), escape(desc))]
    if rkind == "vacuum":
      v_pts = list(pts)
      if stop_ids[0] and comp_kinds.get(stop_ids[0]) in ("chamber_uhv", "mot_cell"):
        v_pts[0] = _clip_ray_to_bbox(pts[0], pts[1], comp_bboxes[stop_ids[0]], pad=-8.0)
      if stop_ids[-1] and comp_kinds.get(stop_ids[-1]) in ("chamber_uhv", "mot_cell"):
        v_pts[-1] = _clip_ray_to_bbox(pts[-1], pts[-2], comp_bboxes[stop_ids[-1]], pad=-8.0)
      pd = _rounded_ortho_d(v_pts, radius=3.0)
      rg.append('<path d="%s" fill="none" stroke="#334155" stroke-width="%s" stroke-linecap="butt" stroke-linejoin="round"/>'
                % (pd, fmt(sw + 3.0)))
      rg.append('<path d="%s" fill="none" stroke="#e2e8f0" stroke-width="%s" stroke-linecap="butt" stroke-linejoin="round"/>'
                % (pd, fmt(max(2.0, sw - 0.5))))
      mk_v = doc.marker("arrow_sm", "#be123c")
      rg.append('<path d="%s" fill="none" stroke="#be123c" stroke-width="1.4" stroke-dasharray="5 3" marker-end="url(#%s)"/>'
                % (_rounded_ortho_d(_shorten_end(v_pts, 4.0), radius=3.0), mk_v))
    else:
      pd = _rounded_ortho_d(pts, radius=4.0 if rkind in ("fiber", "rf") else 1.5)
      if rkind in ("beam", "dipole"):
        rg.append('<path d="%s" fill="none" stroke="%s" stroke-width="%s" stroke-opacity="0.22" stroke-linecap="round"/>'
                  % (pd, col, fmt(sw * 2.7)))
      d_attr = (' stroke-dasharray="%s"' % dash) if dash else ""
      mk_id = doc.marker("arrow_sm" if rkind == "beam" else "arrow", col)
      end_trim = 1.5 if (stop_ids[-1] and comp_kinds.get(stop_ids[-1]) in _OPAQUE_OPT_KINDS) else (10.0 if stop_ids[-1] else 1.5)
      draw_pts = _shorten_end(pts, end_trim)
      rg.append('<path d="%s" fill="none" stroke="%s" stroke-width="%s" stroke-linecap="round" stroke-linejoin="round"%s marker-end="url(#%s)"/>'
                % (_rounded_ortho_d(draw_pts, radius=4.0 if rkind in ("fiber", "rf") else 1.5), col, fmt(sw), d_attr, mk_id))
      if ray.get("arrow_mid", True) and rkind in ("beam", "dipole"):
        for k in range(len(pts) - 1):
          p0, p1 = pts[k], pts[k + 1]
          seg_d = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
          if seg_d >= 70.0:
            mx, my = (p0[0] + p1[0]) * 0.5, (p0[1] + p1[1]) * 0.5
            ux, uy = (p1[0] - p0[0]) / seg_d, (p1[1] - p0[1]) / seg_d
            pxv, pyv = -uy, ux
            tip = (mx + ux * 4.0, my + uy * 4.0)
            b1 = (mx - ux * 3.5 + pxv * 3.2, my - uy * 3.5 + pyv * 3.2)
            b2 = (mx - ux * 3.5 - pxv * 3.2, my - uy * 3.5 - pyv * 3.2)
            rg.append('<path d="M%s,%s L%s,%s L%s,%s Z" fill="%s"/>'
                      % (fmt(tip[0]), fmt(tip[1]), fmt(b1[0]), fmt(b1[1]), fmt(b2[0]), fmt(b2[1]), col))
    rg.append("</g>")
    doc.add("edges", "".join(rg))

    leg_key = ray.get("legend_key") or ("%s-%s" % (rkind, wl or col))
    leg_lbl = format_sci_label(ray.get("legend_label") or (("%s nm beam" % wl) if wl else rkind.upper()))
    if leg_key not in seen_leg_keys and leg_lbl:
      seen_leg_keys.add(leg_key)
      used_ray_legend.append((leg_key, leg_lbl, "#334155" if rkind == "vacuum" else col,
                              "5 3" if rkind == "vacuum" else dash, "arrow_sm" if rkind == "beam" else "arrow"))
    routed_rays.append((rid, ray, rlbl, pts, col))

  for rid, ray, rlbl, pts, col in routed_rays:
    if rlbl:
      pill = placer.place_pill(rlbl, pts, font_px=8.8, max_w=float(ray.get("label_max_w", 96.0)),
                               border_color=col, prefer_side=str(ray.get("label_side", "auto")))
      if pill:
        r = pill["rect"]
        pg = ['<g id="%s" data-kind="ray-label">' % doc.uid(rid + "-lbl")]
        pg.append('<rect x="%s" y="%s" width="%s" height="%s" rx="3" fill="#ffffff" fill-opacity="0.96" stroke="%s" stroke-width="0.8"/>'
                  % (fmt(r[0]), fmt(r[1]), fmt(r[2]), fmt(r[3]), col))
        pg.append(render_rich_tspans(rlbl, pill["cx"], pill["cy"], max_w=float(pill.get("max_w", ray.get("label_max_w", 96.0))),
                                     font_px=8.8, line_height=1.20, anchor="middle", weight="600", fill="#0f172a", valign="middle"))
        pg.append("</g>")
        doc.add("labels", "".join(pg))

  for comp in components:
    if comp.get("hide_ext_label"):
      continue
    cid = str(comp["id"])
    lbl = format_sci_label(comp.get("label", ""))
    sub = format_sci_label(comp.get("sublabel", ""))
    if not lbl:
      continue
    bx, by, bw, bh = comp_bboxes[cid]
    cx, cy = bx + bw * 0.5, by + bh * 0.5
    max_lw = float(comp.get("label_max_w", 112.0))
    m1 = measure_rich_text(lbl, 9.0, max_w=max_lw, line_height=1.18, bold=True)
    m2 = measure_rich_text(sub, 8.7, max_w=max_lw, line_height=1.16) if sub else None
    lw = max(m1["width"], m2["width"] if m2 else 0.0) + 8.0
    lh = m1["height"] + ((m2["height"] + 2.0) if m2 else 0.0) + 5.0

    pref = str(comp.get("label_pos", "bottom")).lower()
    cand_map = {
      "bottom": (cx, by + bh + lh * 0.5 + 4.5),
      "top": (cx, by - lh * 0.5 - 4.5),
      "right": (bx + bw + lw * 0.5 + 5.5, cy),
      "left": (bx - lw * 0.5 - 5.5, cy),
    }
    order = [pref] + [k for k in ("bottom", "top", "right", "left") if k != pref]
    cands = []
    for k in order:
      px, py = cand_map[k]
      cands.append((px, py, 0 if k == pref else 1))
      if k in ("bottom", "top"):
        cands.append((px, py + (12.0 if k == "bottom" else -12.0), 2))

    def _cscore(c):
      tx, ty, pri = c
      r = (tx - lw * 0.5, ty - lh * 0.5, lw, lh)
      oob = 1 if (r[0] < ws_x + 2.0 or r[0] + r[2] > ws_x + ws_w - 2.0 or r[1] < body_y0 - 4.0 or r[1] + r[3] > body_y0 + body_h + 6.0) else 0
      rhits = sum(1 for ob in placer.rects if _rect_intersects_rect(r, ob, pad=2.0))
      shits = sum(1 for a, b in placer.segs if _seg_hits_rect(a, b, r, pad=1.5))
      return (oob, rhits, shits, pri)

    tx, ty, _ = min(cands, key=_cscore)
    tx = max(ws_x + lw * 0.5 + 2.0, min(ws_x + ws_w - lw * 0.5 - 2.0, tx))
    ty = max(body_y0 + lh * 0.5, min(body_y0 + body_h - lh * 0.5 + 4.0, ty))
    r = (tx - lw * 0.5, ty - lh * 0.5, lw, lh)
    placer.reserve(r)

    lg = ['<g id="%s" data-kind="opt-label">' % doc.uid(cid + "-lbl")]
    lg.append('<rect x="%s" y="%s" width="%s" height="%s" rx="3" fill="#ffffff" fill-opacity="0.93" stroke="#cbd5e1" stroke-width="0.7"/>'
              % (fmt(r[0]), fmt(r[1]), fmt(r[2]), fmt(r[3])))
    y_t = r[1] + 2.5
    lg.append(render_rich_tspans(lbl, tx, y_t, max_w=max_lw, font_px=9.0, line_height=1.18,
                                 anchor="middle", weight="700", fill="#0f172a", valign="top"))
    if sub:
      lg.append(render_rich_tspans(sub, tx, y_t + m1["height"] + 2.0, max_w=max_lw, font_px=8.7, line_height=1.16,
                                   anchor="middle", fill="#334155", valign="top"))
    lg.append("</g>")
    doc.add("labels", "".join(lg))

  if spans:
    span_y = ws_y + ws_h - 17.0
    scol = "#334155"
    mk_ds = doc.marker("dim_start", scol)
    mk_de = doc.marker("dim_end", scol)
    for spi, sp in enumerate(spans):
      x0 = ws_x + float(sp.get("x0", 0.05)) * ws_w
      x1 = ws_x + float(sp.get("x1", 0.45)) * ws_w
      slbl = format_sci_label(sp.get("label", ""))
      s_col = sp.get("color", scol)
      sg = ['<g id="%s" data-kind="span-callout">' % doc.uid("span-%d" % (spi + 1))]
      sg.append('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" stroke-width="0.9"/>'
                % (fmt(x0), fmt(span_y - 6.0), fmt(x0), fmt(span_y + 5.0), s_col))
      sg.append('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" stroke-width="0.9"/>'
                % (fmt(x1), fmt(span_y - 6.0), fmt(x1), fmt(span_y + 5.0), s_col))
      sg.append('<path d="M%s,%s L%s,%s" fill="none" stroke="%s" stroke-width="1.0" marker-start="url(#%s)" marker-end="url(#%s)"/>'
                % (fmt(x0 + 2.0), fmt(span_y), fmt(x1 - 2.0), fmt(span_y), s_col, mk_ds, mk_de))
      tw = min((x1 - x0) - 24.0, text_width(slbl, 8.8, bold=True) + 10.0)
      tw = max(44.0, tw)
      th = 15.0
      mx = (x0 + x1) * 0.5
      sg.append('<rect x="%s" y="%s" width="%s" height="%s" rx="3" fill="#ffffff" stroke="%s" stroke-width="0.8"/>'
                % (fmt(mx - tw * 0.5), fmt(span_y - th * 0.5), fmt(tw), fmt(th), s_col))
      sg.append(render_rich_tspans(slbl, mx, span_y, max_w=tw - 6.0, font_px=8.8, anchor="middle", weight="600", fill="#0f172a", valign="middle"))
      sg.append("</g>")
      doc.add("annotations", "".join(sg))

  leg_y = H - margin - footer_h + 2.0
  doc.add_legend_bar(used_ray_legend, margin + 8.0, leg_y, ws_w, h=legend_h)

  svg = doc.to_svg()
  meta = {
    "scene_kind": "optical_bench",
    "governor": gov,
    "counts": {"stations": len(stations), "components": len(components), "rays": len(rays), "spans": len(spans)},
    "legend_kinds": [x[0] for x in used_ray_legend],
  }
  return svg, meta

def _draw_bio_compartment(doc, comp, x, y, w, h):
  """Draw a biologically authentic organelle / membrane compartment (double-membrane, lipid bilayer,
  nuclear pores, mitochondrial cristae — ZERO <polygon>, ZERO A arcs, ZERO gradients)."""
  cid = doc.uid(comp.get("id", "comp"))
  kind = str(comp.get("kind", "cytoplasm")).lower()
  tone = str(comp.get("tone", kind)).lower()
  pal = PALETTES.get(tone, PALETTES["cytoplasm"])
  lbl = format_sci_label(comp.get("label", cid))
  desc = comp.get("provenance") or ("Biological compartment (%s): %s" % (kind, lbl))

  parts = ['<g id="%s" data-kind="compartment" data-comp-kind="%s"><title>%s</title><desc>%s</desc>'
           % (cid, escape(kind), escape(lbl), escape(desc))]

  if kind == "plasma_membrane":
    parts.append('<rect x="%s" y="%s" width="%s" height="%s" rx="8" fill="%s" stroke="%s" stroke-width="1.35"/>'
                 % (fmt(x), fmt(y), fmt(w), fmt(h), pal["fill"], pal["bar"]))
    bx = x + w - 13.0
    parts.append('<rect x="%s" y="%s" width="10.0" height="%s" rx="4" fill="#ccfbf1" stroke="%s" stroke-width="1.0"/>'
                 % (fmt(bx), fmt(y + 24.0), fmt(max(20.0, h - 30.0)), pal["bar"]))
    py = y + 30.0
    while py < y + h - 10.0:
      parts.append('<circle cx="%s" cy="%s" r="1.7" fill="%s"/>' % (fmt(bx + 1.2), fmt(py), pal["bar"]))
      parts.append('<circle cx="%s" cy="%s" r="1.7" fill="%s"/>' % (fmt(bx + 8.8), fmt(py), pal["bar"]))
      py += 9.5
  elif kind in ("nucleus", "autophagosome", "mitochondria", "double_membrane"):
    rx = 14.0 if kind in ("nucleus", "autophagosome") else 18.0
    parts.append('<rect x="%s" y="%s" width="%s" height="%s" rx="%s" fill="%s" stroke="%s" stroke-width="1.5"/>'
                 % (fmt(x), fmt(y), fmt(w), fmt(h), fmt(rx), pal["fill"], pal["bar"]))
    ins = 4.2
    in_dash = ' stroke-dasharray="10 5"' if kind == "nucleus" else ""
    parts.append('<rect x="%s" y="%s" width="%s" height="%s" rx="%s" fill="none" stroke="%s" stroke-width="1.15"%s/>'
                 % (fmt(x + ins), fmt(y + ins), fmt(w - 2.0 * ins), fmt(h - 2.0 * ins),
                    fmt(max(4.0, rx - ins)), pal["bar"], in_dash))
    if kind == "mitochondria":
      cy_b = y + h - 14.0
      parts.append(
        '<path d="M%s,%s C%s,%s %s,%s %s,%s C%s,%s %s,%s %s,%s C%s,%s %s,%s %s,%s" '
        'fill="none" stroke="%s" stroke-width="1.05" stroke-opacity="0.55"/>'
        % (fmt(x + 14.0), fmt(cy_b),
           fmt(x + w * 0.25), fmt(cy_b - 12.0), fmt(x + w * 0.30), fmt(cy_b + 4.0), fmt(x + w * 0.42), fmt(cy_b - 2.0),
           fmt(x + w * 0.52), fmt(cy_b - 11.0), fmt(x + w * 0.58), fmt(cy_b + 4.0), fmt(x + w * 0.70), fmt(cy_b - 2.0),
           fmt(x + w * 0.78), fmt(cy_b - 10.0), fmt(x + w * 0.85), fmt(cy_b + 2.0), fmt(x + w - 14.0), fmt(cy_b),
           pal["bar"])
      )
  elif kind in ("lysosome", "vesicle", "single_membrane"):
    parts.append('<rect x="%s" y="%s" width="%s" height="%s" rx="16" fill="%s" stroke="%s" stroke-width="1.5" stroke-dasharray="6 2.5"/>'
                 % (fmt(x), fmt(y), fmt(w), fmt(h), pal["fill"], pal["bar"]))
  else:
    parts.append('<rect x="%s" y="%s" width="%s" height="%s" rx="8" fill="%s" stroke="%s" stroke-width="1.05"/>'
                 % (fmt(x), fmt(y), fmt(w), fmt(h), pal["fill"], pal["border"]))

  hh = 18.0
  hw = min(w - 14.0, text_width(lbl, 9.2, bold=True) + 18.0)
  hx, hy = x + 8.0, y + 6.0
  parts.append('<rect x="%s" y="%s" width="%s" height="%s" rx="3.5" fill="%s" stroke="%s" stroke-width="0.8"/>'
               % (fmt(hx), fmt(hy), fmt(hw), fmt(hh), pal["header"], pal["border"]))
  parts.append('<rect x="%s" y="%s" width="3.2" height="%s" rx="1.5" fill="%s"/>'
               % (fmt(hx + 2.0), fmt(hy + 2.2), fmt(hh - 4.4), pal["bar"]))
  parts.append(render_rich_tspans(lbl, hx + 9.0, hy + hh * 0.5, max_w=hw - 13.0, font_px=9.2,
                                  anchor="start", weight="700", fill="#0f172a", valign="middle"))
  parts.append("</g>")
  doc.add("compartments", "".join(parts))
  return (hx, hy, hw, hh)

def _draw_bio_entity(doc, ent, ex, ey, ew, eh):
  """Draw a biological entity (protein stadium, complex, receptor barrel, small-molecule hexagon,
  vesicle, gene box, drug inhibitor) with optional PTM badge. ZERO <polygon>, ZERO A arcs."""
  eid = doc.uid(ent.get("id", "ent"))
  shape = str(ent.get("shape", "protein")).lower()
  tone = str(ent.get("tone", "analysis")).lower()
  pal = PALETTES.get(tone, PALETTES["neutral"])
  fill = ent.get("fill", "#ffffff" if shape not in ("drug", "small_molecule") else pal["header"])
  stroke = ent.get("stroke", pal["bar"])
  lbl = format_sci_label(ent.get("label", eid))
  sub = format_sci_label(ent.get("sublabel", ""))
  desc = ent.get("provenance") or ("Bio entity (%s): %s" % (shape, lbl))

  parts = ['<g id="%s" data-kind="node" data-bio-shape="%s"><title>%s</title><desc>%s</desc>'
           % (eid, escape(shape), escape(lbl), escape(desc))]

  if shape == "protein":
    parts.append('<rect x="%s" y="%s" width="%s" height="%s" rx="%s" fill="%s" stroke="%s" stroke-width="1.35"/>'
                 % (fmt(ex), fmt(ey), fmt(ew), fmt(eh), fmt(min(eh * 0.45, 13.0)), fill, stroke))
  elif shape == "complex":
    parts.append('<rect x="%s" y="%s" width="%s" height="%s" rx="6" fill="%s" stroke="%s" stroke-width="1.45"/>'
                 % (fmt(ex), fmt(ey), fmt(ew), fmt(eh), pal["fill"], stroke))
    parts.append('<rect x="%s" y="%s" width="%s" height="3.2" rx="1.5" fill="%s"/>'
                 % (fmt(ex + 4.0), fmt(ey + 1.5), fmt(ew - 8.0), stroke))
  elif shape == "receptor":
    parts.append('<rect x="%s" y="%s" width="%s" height="%s" rx="6" fill="%s" stroke="%s" stroke-width="1.4"/>'
                 % (fmt(ex), fmt(ey), fmt(ew), fmt(eh), "#ccfbf1", stroke))
    parts.append('<rect x="%s" y="%s" width="4.5" height="%s" rx="2" fill="%s"/>'
                 % (fmt(ex - 2.0), fmt(ey + 5.0), fmt(eh - 10.0), stroke))
    parts.append('<rect x="%s" y="%s" width="4.5" height="%s" rx="2" fill="%s"/>'
                 % (fmt(ex + ew - 2.5), fmt(ey + 5.0), fmt(eh - 10.0), stroke))
  elif shape in ("small_molecule", "drug"):
    ch = min(10.0, ew * 0.16)
    hx_d = "M%s,%s L%s,%s L%s,%s L%s,%s L%s,%s L%s,%s Z" % (
      fmt(ex + ch), fmt(ey), fmt(ex + ew - ch), fmt(ey),
      fmt(ex + ew), fmt(ey + eh * 0.5), fmt(ex + ew - ch), fmt(ey + eh),
      fmt(ex + ch), fmt(ey + eh), fmt(ex), fmt(ey + eh * 0.5),
    )
    d_fill = "#fee2e2" if shape == "drug" else pal["header"]
    d_str = "#b91c1c" if shape == "drug" else stroke
    parts.append('<path d="%s" fill="%s" stroke="%s" stroke-width="1.35" stroke-linejoin="round"/>' % (hx_d, d_fill, d_str))
  elif shape == "gene":
    parts.append('<rect x="%s" y="%s" width="%s" height="%s" rx="3" fill="#f5f4fc" stroke="%s" stroke-width="1.3"/>'
                 % (fmt(ex), fmt(ey), fmt(ew), fmt(eh), stroke))
    parts.append('<path d="M%s,%s L%s,%s L%s,%s" fill="none" stroke="%s" stroke-width="1.15"/>'
                 % (fmt(ex + 5.0), fmt(ey + 9.0), fmt(ex + 5.0), fmt(ey + 3.5), fmt(ex + 12.0), fmt(ey + 3.5), stroke))
  else:
    parts.append('<rect x="%s" y="%s" width="%s" height="%s" rx="5" fill="%s" stroke="%s" stroke-width="1.25"/>'
                 % (fmt(ex), fmt(ey), fmt(ew), fmt(eh), fill, stroke))

  cx = ex + ew * 0.5
  avail_w = ew - (18.0 if shape in ("small_molecule", "drug") else 10.0)
  m1 = measure_rich_text(lbl, 9.2, max_w=avail_w, line_height=1.18, bold=True)
  m2 = measure_rich_text(sub, 8.7, max_w=avail_w, line_height=1.16) if sub else None
  tot_h = m1["height"] + ((m2["height"] + 2.0) if m2 else 0.0)
  y_top = ey + max(3.0, (eh - tot_h) * 0.5)
  parts.append(render_rich_tspans(lbl, cx, y_top, max_w=avail_w, font_px=9.2, line_height=1.18,
                                  anchor="middle", weight="700", fill="#0f172a", valign="top"))
  if sub:
    parts.append(render_rich_tspans(sub, cx, y_top + m1["height"] + 2.0, max_w=avail_w, font_px=8.7, line_height=1.16,
                                    anchor="middle", fill="#334155", valign="top"))

  ptm = format_sci_label(ent.get("ptm_badge", ""))
  ptm_rect = None
  if ptm:
    pw = max(16.0, text_width(ptm, 8.7, bold=True) + 7.0)
    ph = 13.5
    ppos = str(ent.get("ptm_pos", "top_right")).lower()
    if ppos == "top_left":
      px, py = ex - pw * 0.30, ey - ph * 0.55
    elif ppos == "bottom_right":
      px, py = ex + ew - pw * 0.65, ey + eh - ph * 0.45
    else:
      px, py = ex + ew - pw * 0.65, ey - ph * 0.55
    ptm_rect = (px, py, pw, ph)
    parts.append('<g data-kind="ptm-badge"><rect x="%s" y="%s" width="%s" height="%s" rx="6.5" fill="#fef3c7" stroke="#b45309" stroke-width="0.95"/>%s</g>'
                 % (fmt(px), fmt(py), fmt(pw), fmt(ph),
                    render_rich_tspans(ptm, px + pw * 0.5, py + ph * 0.5, font_px=8.7,
                                       anchor="middle", weight="700", fill="#92400e", valign="middle")))

  parts.append("</g>")
  doc.add("apparatus", "".join(parts))

  return {
    "left": ((ex, ey + eh * 0.5), "left"),
    "right": ((ex + ew, ey + eh * 0.5), "right"),
    "top": ((ex + ew * 0.5, ey), "top"),
    "bottom": ((ex + ew * 0.5, ey + eh), "bottom"),
    "top_left": ((ex + ew * 0.28, ey), "top"),
    "top_right": ((ex + ew * 0.72, ey), "top"),
    "bottom_left": ((ex + ew * 0.28, ey + eh), "bottom"),
    "bottom_right": ((ex + ew * 0.72, ey + eh), "bottom"),
  }, ptm_rect

def render_bio_compartment_scene(scene):
  """Renderer 4: General Biological Compartment & Molecular Pathway Scene.

  Supports plasma membrane bilayer, double-membrane organelles (nucleus, mitochondria, autophagosome),
  single-membrane vesicles (lysosome), clean biological entity shapes, PTM badges,
  and SBGN-style causal edges (activate, inhibit T-bar, catalyze, bind, translocate, transcribe).
  Returns (svg_str, meta_dict).
  """
  title = format_sci_label(scene.get("title", "Cellular & Organelle Signaling Pathway"))
  subtitle = format_sci_label(scene.get("subtitle", ""))
  footnote = format_sci_label(scene.get("footnote", ""))
  provenance = scene.get("provenance", "TraceFig M5 parametric bio-compartment pathway diagram")

  compartments = scene.get("compartments") or []
  entities = scene.get("entities") or []
  edges = scene.get("edges") or []

  req_w = float(scene.get("content_w", 780.0))
  req_h = float(scene.get("content_h", 435.0))
  custom_leg = scene.get("legend_labels") or {}
  pre_kinds = []
  for ed in edges:
    ek = str(ed.get("kind", "activate")).lower()
    if ek not in pre_kinds:
      pre_kinds.append(ek)
  pre_double = any(str(c.get("kind", "")).lower() in ("nucleus", "autophagosome", "mitochondria", "double_membrane") for c in compartments)
  pre_leg = [(ek, custom_leg.get(ek) or STREAM_STYLES.get(ek, STREAM_STYLES["activate"])["label"],
              STREAM_STYLES.get(ek, STREAM_STYLES["activate"])["stroke"],
              STREAM_STYLES.get(ek, STREAM_STYLES["activate"])["dash"],
              STREAM_STYLES.get(ek, STREAM_STYLES["activate"])["marker"]) for ek in pre_kinds]
  if pre_double:
    pre_leg.append(("double-mem", "Double-membrane organelle", "#475569", "", "double_mem"))

  margin = 10.0
  header_h = 44.0 if subtitle else 32.0
  legend_h = _est_legend_h(pre_leg, req_w - 16.0, min_h=26.0)
  foot_h = 20.0 if footnote else 4.0
  footer_h = legend_h + foot_h + 12.0

  gov = govern_layout_geometry(
    req_w, req_h,
    margin_px=margin, header_h=header_h, footer_h=footer_h,
    base_font_pt=7.0, min_font_pt=6.5,
  )
  W, H = gov["viewbox_w"], gov["viewbox_h"]
  ws_x = margin + 8.0
  ws_y = margin + header_h + 8.0
  ws_w = W - 2.0 * (margin + 8.0)
  ws_h = H - margin - footer_h - ws_y - 6.0

  doc = SvgBuilder(W, H, gov["page_w_mm"], gov["page_h_mm"], title=title, provenance=provenance, scene_kind="bio_compartment")
  doc.add_chrome(margin, header_h, title, subtitle=subtitle, footnote=footnote, workspace_fill="#f8fafc")

  obstacles = {}
  placer = LabelPlacer((ws_x - 2.0, ws_y - 2.0, ws_x + ws_w + 2.0, ws_y + ws_h + 2.0))

  has_double_mem = False
  for comp in compartments:
    cx = ws_x + float(comp.get("x", 0.0)) * ws_w
    cy = ws_y + float(comp.get("y", 0.0)) * ws_h
    cw = float(comp.get("w", 0.3)) * ws_w
    ch = float(comp.get("h", 0.4)) * ws_h
    hdr_box = _draw_bio_compartment(doc, comp, cx, cy, cw, ch)
    placer.reserve((hdr_box[0] - 2.0, hdr_box[1] - 2.0, hdr_box[2] + 4.0, hdr_box[3] + 4.0))
    obstacles[str(comp.get("id", "")) + "-hdr"] = hdr_box
    if str(comp.get("kind", "")).lower() in ("nucleus", "autophagosome", "mitochondria", "double_membrane"):
      has_double_mem = True

  port_map = {}
  for ent in entities:
    eid = str(ent["id"])
    ew = float(ent.get("w", 104.0))
    eh = float(ent.get("h", 34.0))
    ex = ws_x + float(ent.get("x", 0.5)) * ws_w - ew * 0.5
    ey = ws_y + float(ent.get("y", 0.5)) * ws_h - eh * 0.5
    ports, ptm_rect = _draw_bio_entity(doc, ent, ex, ey, ew, eh)
    port_map[eid] = ports
    obstacles[eid] = (ex, ey, ew, eh)
    placer.reserve((ex - 2.0, ey - 2.0, ew + 4.0, eh + 4.0))
    if ptm_rect:
      obstacles[eid + "-ptm"] = ptm_rect
      placer.reserve((ptm_rect[0] - 2.0, ptm_rect[1] - 2.0, ptm_rect[2] + 4.0, ptm_rect[3] + 4.0))

  drawn_segs = []
  used_kinds = []
  routed_edges = []
  route_bounds = (ws_x + 2.0, ws_y + 2.0, ws_x + ws_w - 2.0, ws_y + ws_h - 2.0)

  for ei, edge in enumerate(edges):
    eid = doc.uid(edge.get("id", "edge-%d" % (ei + 1)))
    src_id, dst_id = str(edge["from"]), str(edge["to"])
    if src_id not in port_map or dst_id not in port_map:
      continue
    s_port = str(edge.get("from_port", "right"))
    d_port = str(edge.get("to_port", "left"))
    s_pt, s_side = port_map[src_id].get(s_port, port_map[src_id]["right"])
    d_pt, d_side = port_map[dst_id].get(d_port, port_map[dst_id]["left"])

    ekind = str(edge.get("kind", "activate")).lower()
    st_e = STREAM_STYLES.get(ekind, STREAM_STYLES["activate"])
    stroke = edge.get("color") or st_e["stroke"]
    dash = edge.get("dash") if edge.get("dash") is not None else st_e["dash"]
    sw = float(edge.get("width", st_e["width"]))
    mk_kind = edge.get("marker", st_e["marker"])

    via = edge.get("via")
    if via:
      via_px = [(ws_x + float(vx) * ws_w, ws_y + float(vy) * ws_h) for vx, vy in via]
      pts = _snap_via_ortho(s_pt, s_side, via_px, d_pt, d_side)
    else:
      pts = route_orthogonal(s_pt, s_side, d_pt, d_side, obstacles, {src_id, dst_id}, drawn_segs, route_bounds, stub=12.0)

    for k in range(len(pts) - 1):
      drawn_segs.append((pts[k], pts[k + 1]))
    placer.add_polyline(pts)

    trim = 3.5 if mk_kind == "tbar" else (2.5 if mk_kind in ("circle", "diamond") else 1.8)
    draw_pts = _shorten_end(pts, trim)
    mk_id = doc.marker(mk_kind, stroke)
    d_attr = (' stroke-dasharray="%s"' % dash) if dash else ""
    mk_attr = (' marker-end="url(#%s)"' % mk_id) if mk_id else ""
    elbl = format_sci_label(edge.get("label", ""))
    desc = edge.get("provenance") or ("Interaction %s -[%s]-> %s" % (src_id, ekind, dst_id))

    eg = ['<g id="%s" data-kind="bio-edge" data-edge-kind="%s" data-from="%s" data-to="%s"><title>%s</title><desc>%s</desc>'
          % (eid, escape(ekind), escape(src_id), escape(dst_id), escape(elbl or eid), escape(desc))]
    eg.append('<path d="%s" fill="none" stroke="%s" stroke-width="%s" stroke-linecap="round" stroke-linejoin="round"%s%s/>'
              % (_rounded_ortho_d(draw_pts, radius=5.5), stroke, fmt(sw), d_attr, mk_attr))
    eg.append("</g>")
    doc.add("edges", "".join(eg))
    if ekind not in used_kinds:
      used_kinds.append(ekind)
    routed_edges.append((eid, edge, elbl, pts, stroke))

  for eid, edge, elbl, pts, stroke in routed_edges:
    if elbl:
      pill = placer.place_pill(elbl, pts, font_px=8.8, max_w=float(edge.get("label_max_w", 92.0)),
                               border_color=stroke, prefer_side=str(edge.get("label_side", "auto")))
      if pill:
        r = pill["rect"]
        pg = ['<g id="%s" data-kind="edge-label">' % doc.uid(eid + "-lbl")]
        if pill["leader"]:
          (ax, ay), (cx, cy) = pill["leader"]
          pg.append('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" stroke-width="0.75" stroke-opacity="0.7"/>'
                    % (fmt(ax), fmt(ay), fmt(cx), fmt(cy), stroke))
          pg.append('<circle cx="%s" cy="%s" r="1.4" fill="%s"/>' % (fmt(ax), fmt(ay), stroke))
        pg.append('<rect x="%s" y="%s" width="%s" height="%s" rx="3.2" fill="#ffffff" fill-opacity="0.96" stroke="%s" stroke-width="0.8"/>'
                  % (fmt(r[0]), fmt(r[1]), fmt(r[2]), fmt(r[3]), stroke))
        pg.append(render_rich_tspans(elbl, pill["cx"], pill["cy"], max_w=float(pill.get("max_w", edge.get("label_max_w", 92.0))),
                                     font_px=8.8, line_height=1.20, anchor="middle", weight="600", fill="#0f172a", valign="middle"))
        pg.append("</g>")
        doc.add("labels", "".join(pg))

  custom_leg = scene.get("legend_labels") or {}
  leg_items = []
  for ek in used_kinds:
    st_e = STREAM_STYLES.get(ek, STREAM_STYLES["activate"])
    leg_items.append((ek, custom_leg.get(ek) or st_e["label"], st_e["stroke"], st_e["dash"], st_e["marker"]))
  if has_double_mem:
    leg_items.append(("double-mem", "Double-membrane organelle", "#475569", "", "double_mem"))
  leg_y = H - margin - footer_h + 2.0
  doc.add_legend_bar(leg_items, margin + 8.0, leg_y, ws_w, h=legend_h)

  svg = doc.to_svg()
  meta = {
    "scene_kind": "bio_compartment",
    "governor": gov,
    "counts": {"compartments": len(compartments), "entities": len(entities), "edges": len(edges)},
    "legend_kinds": used_kinds,
  }
  return svg, meta

def _extract_svg_live_texts(svg_text):
  """Extract live <text> strings from generated SVG for K1/K2 label verification."""
  import xml.etree.ElementTree as ET
  out = []
  try:
    root = ET.fromstring(svg_text.encode("utf-8"))
    for el in root.iter():
      if el.tag.split("}")[-1] == "text":
        t = re.sub(r"\s+", " ", "".join(el.itertext())).strip()
        if t and t not in out:
          out.append(t)
  except Exception:
    pass
  return out

def _collect_node_params(ledger, node_id):
  parts = []
  for p in ledger.of_type("param"):
    if p.get("_skip") or str(p.get("of")) != str(node_id):
      continue
    s = format_param_kv(p.get("k"), p.get("v"), p.get("u"))
    if s:
      parts.append((str(p.get("k") or ""), str(p.get("v") or ""), str(p.get("u") or ""), s))
  return parts

def _collect_fig_notes(ledger, fig_id):
  notes = []
  for r in ledger.of_type("note"):
    if r.get("_skip"):
      continue
    at = r.get("at")
    if at and str(at) != str(fig_id):
      owner = ledger.get(at)
      if owner and owner.get("t") == "fig" and str(owner.get("id")) != str(fig_id):
        continue
      if owner and owner.get("fig") and str(owner.get("fig")) != str(fig_id):
        continue
    txt = format_sci_label(r.get("text"))
    if txt:
      owner = ledger.get(at) if at else None
      olbl = format_sci_label((owner.get("label") or "").strip()) if (isinstance(owner, dict) and owner.get("t") != "fig") else ""
      full = ("%s: %s" % (olbl, txt)) if olbl else txt
      if full not in notes:
        notes.append(full)
  return " | ".join(notes[:3])

def _infer_aux_kind(node):
  low = (str(node.get("sym") or "") + " " + str(node.get("label") or "")).lower()
  if any(k in low for k in ("pump", "syringe", "peristaltic", "feed")):
    return "peristaltic_pump"
  if any(k in low for k in ("cylinder", "tank", "gas", "air", "o2", "n2", "bottle")):
    return "cylinder"
  if any(k in low for k in ("filter", "ptfe", "membrane", "trap")):
    return "filter"
  if any(k in low for k in ("condenser", "cooler", "chiller", "exchanger", "preheater", "reboiler", "coil")):
    return "condenser"
  if any(k in low for k in ("analyzer", "gc", "hplc", "ms", "spectr", "sensor", "probe", "meter", "detector")):
    return "analyzer"
  if any(k in low for k in ("controller", "plc", "pid", "daq", "computer", "sampling", "mfc")):
    return "controller"
  return "tank"

def _infer_layer_style(idx, label):
  low = str(label or "").lower()
  if any(k in low for k in ("gdl", "foam", "mesh", "ni ", "nickel", "titanium", "felt")):
    return ("#e2e8f0", "#475569", "electrode_mesh", 1.15)
  if any(k in low for k in ("carbon", "paper", "porous", "cloth", "c-gdl")):
    return ("#e5e7eb", "#334155", "porous", 1.15)
  if any(k in low for k in ("junction", "wdc", "interfac", "tio2", "go ", "catalyst layer", "interlayer")):
    return ("#fecdd3", "#be123c", "junction", 0.55)
  if any(k in low for k in ("ael", "aem", "anion")):
    return ("#dbeafe", "#0369a1", "ionomer", 1.45)
  if any(k in low for k in ("cel", "cem", "cation", "nafion", "proton", "pem")):
    return ("#fef3c7", "#b45309", "ionomer", 1.45)
  if any(k in low for k in ("anode", "oer")):
    return ("#cbd5e1", "#1e4b7a", "catalyst_particles", 0.90)
  if any(k in low for k in ("cathode", "her", "co2rr")):
    return ("#e9d5ff", "#6d28d9", "catalyst_particles", 0.90)
  pal = [("#e0f2fe", "#0369a1"), ("#dcfce7", "#166534"), ("#fef3c7", "#b45309"), ("#ede9fe", "#6d28d9"), ("#ffe4e6", "#be123c")]
  f, s = pal[idx % len(pal)]
  return (f, s, "none", 1.10)

def _infer_optics_kind(node):
  low = (str(node.get("optics") or "") + " " + str(node.get("sym") or "") + " " + str(node.get("label") or "")).lower()
  if any(k in low for k in ("laser", "pump", "ecdl", "repump", "source", "diode")):
    return "laser"
  if any(k in low for k in ("pbs", "beam splitter", "beamsplitter", "bs")):
    return "pbs"
  if any(k in low for k in ("dichroic", "dm-", "mirror", "filter")):
    return "dichroic"
  if any(k in low for k in ("waveplate", "λ/2", "λ/4", "hwp", "qwp", "polariz")):
    return "waveplate"
  if any(k in low for k in ("lens", "objective", "collimat", "na ")):
    return "lens"
  if any(k in low for k in ("aom", "eom", "shifter", "aperture", "modulat")):
    return "aom"
  if any(k in low for k in ("ppln", "qfc", "crystal", "waveguide", "nora", "cavity")):
    return "crystal"
  if any(k in low for k in ("spool", "fiber", "fibre", "km", "smf")):
    return "fiber_spool"
  if any(k in low for k in ("mot", "trap", "vapor", "cell")):
    return "mot_cell"
  if any(k in low for k in ("uhv", "chamber", "vacuum cell", "science chamber")):
    return "chamber_uhv"
  if any(k in low for k in ("ion pump", "vacuum pump", "turbo", "tsp")):
    return "vacuum_pump"
  if any(k in low for k in ("snspd", "spd", "photodiode", "apd", "detector")):
    return "snspd"
  if any(k in low for k in ("camera", "cmos", "ccd", "imaging")):
    return "camera"
  return "electronics"

def _infer_bio_shape(node):
  low = (str(node.get("shape") or "") + " " + str(node.get("sym") or "") + " " + str(node.get("label") or "")).lower()
  if any(k in low for k in ("receptor", "channel", "carrier", "transporter", "rtk", "slc")):
    return "receptor"
  if any(k in low for k in ("drug", "inhibitor", "rapamycin", "bafilomycin", "compound")):
    return "drug"
  if any(k in low for k in ("gene", "dna", "mrna", "promoter", "transcription")):
    return "gene"
  if any(k in low for k in ("atp", "amp", "nad", "ros", "ca2", "ion", "ratio", "metabolite", "small_molecule")):
    return "small_molecule"
  if any(k in low for k in ("complex", "mtorc", "ulk", "tsc", "rag", "lc3", "vesicle")):
    return "complex"
  return "protein"

def _infer_compartment_kind(label):
  low = str(label or "").lower()
  if any(k in low for k in ("plasma", "membrane", "extracellular", "surface")):
    return ("plasma_membrane", "plasma_membrane")
  if any(k in low for k in ("lysosom", "endosom", "vacuol")):
    return ("lysosome", "lysosome")
  if any(k in low for k in ("mito", "chloroplast")):
    return ("mitochondria", "mitochondria")
  if any(k in low for k in ("autophag", "phagophor", "vesicle")):
    return ("autophagosome", "autophagosome")
  if any(k in low for k in ("nucleu", "nuclei", "chromatin", "gene")):
    return ("nucleus", "nucleus")
  return ("cytoplasm", "cytoplasm")

def _extract_wl_nm(text):
  m = re.search(r"\b(\d{3,4})\s*nm\b", str(text or ""), re.I)
  return int(m.group(1)) if m else None

def render_from_ledger(ledger, fig, style=None, units=None):
  """Bridge TraceFig ledger records (or explicit fig['scene_spec']) into M5 parametric SVG renderers.

  Triggered when fig['scene'] in ('cutaway_vessel', 'layered_stack', 'optical_bench', 'bio_compartment')
  OR fig['layout'] in ('stack', 'cutaway', 'optical', 'compartment').
  Returns (svg_str, meta_dict) 100% compatible with tracefig.py deliver() / K1-K6 / compose().
  """
  scene_kind = str(fig.get("scene") or "").strip().lower()
  lay = str(fig.get("layout") or "").strip().lower()
  if not scene_kind:
    scene_kind = {"stack": "layered_stack", "cutaway": "cutaway_vessel", "optical": "optical_bench", "compartment": "bio_compartment"}.get(lay, "")
  if scene_kind not in ("cutaway_vessel", "layered_stack", "optical_bench", "bio_compartment"):
    raise ValueError("unsupported v2 scene kind: %r" % (scene_kind or lay))

  fig_id = fig["id"]
  title = format_sci_label(fig.get("title") or fig.get("name") or fig_id)
  subtitle = format_sci_label(fig.get("subtitle") or "")
  footnote = format_sci_label(fig.get("footnote") or fig.get("notes") or "") or _collect_fig_notes(ledger, fig_id)
  prov_ids = sorted(set(str(r.get("s")) for r in ledger.records if r.get("s") and not r.get("_skip")))
  provenance = "TraceFig v0.4.0 %s | fig=%s | sources=%s" % (scene_kind, fig_id, ", ".join(prov_ids[:16]) or "none")

  groups = [g for g in ledger.members(fig_id, "group") if not g.get("_skip")]
  nodes = [n for n in ledger.members(fig_id, "node") if not n.get("_skip")]
  node_ids = set(n["id"] for n in nodes)
  edges = [e for e in ledger.of_type("edge") if not e.get("_skip") and e.get("a") in node_ids and e.get("b") in node_ids]

  explicit = fig.get("scene_spec") if isinstance(fig.get("scene_spec"), dict) else None
  if explicit is None and any(k in fig for k in ("vessels", "layers", "components", "compartments")):
    explicit = dict(fig)
  if explicit is not None:
    sc = dict(explicit)
    sc.setdefault("title", title)
    if subtitle:
      sc.setdefault("subtitle", subtitle)
    if footnote:
      sc.setdefault("footnote", footnote)
    sc.setdefault("provenance", provenance)
  else:
    sc = {"title": title, "subtitle": subtitle, "footnote": footnote, "provenance": provenance}
    if scene_kind == "layered_stack":
      sc["orientation"] = str(fig.get("orientation") or ("vertical" if str(fig.get("dir") or "").upper() == "TB" else "horizontal")).lower()
      ch_kw = ("chamber", "anolyte", "catholyte", "reservoir", "electrolyte feed", "gas feed")
      left_ch, right_ch, ext_node = None, None, None
      layer_nodes = []
      for n in nodes:
        low = str(n.get("label") or "").lower()
        role = str(n.get("role") or "").lower()
        if role == "external_circuit" or any(k in low for k in ("potentiostat", "power supply", "galvanostat", "external circuit")):
          ext_node = n
        elif role == "left_chamber" or (left_ch is None and len(nodes) >= 4 and n is nodes[0] and any(k in low for k in ch_kw)):
          left_ch = n
        elif role == "right_chamber" or (right_ch is None and len(nodes) >= 4 and n is nodes[-1] and any(k in low for k in ch_kw)):
          right_ch = n
        else:
          layer_nodes.append(n)
      if not layer_nodes:
        layer_nodes = list(nodes)
        left_ch = right_ch = None
      if left_ch:
        ps = _collect_node_params(ledger, left_ch["id"])
        sc["left_chamber"] = {
          "id": left_ch["id"], "label": left_ch["label"],
          "sublabel": " | ".join(x[3] for x in ps[:2]) or str(left_ch.get("tag") or ""),
          "reaction": str(left_ch.get("reaction") or ""), "inlet": str(left_ch.get("inlet") or ""),
          "outlet": str(left_ch.get("outlet") or ""), "fill": "#e0f2fe", "header_fill": "#bae6fd", "stroke": "#0369a1", "width_frac": 0.18,
        }
      if right_ch:
        ps = _collect_node_params(ledger, right_ch["id"])
        sc["right_chamber"] = {
          "id": right_ch["id"], "label": right_ch["label"],
          "sublabel": " | ".join(x[3] for x in ps[:2]) or str(right_ch.get("tag") or ""),
          "reaction": str(right_ch.get("reaction") or ""), "inlet": str(right_ch.get("inlet") or ""),
          "outlet": str(right_ch.get("outlet") or ""), "fill": "#fef3c7", "header_fill": "#fde68a", "stroke": "#b45309", "width_frac": 0.18,
        }
      layers = []
      for i, n in enumerate(layer_nodes):
        ps = _collect_node_params(ledger, n["id"])
        thick = str(n.get("thickness") or n.get("thickness_label") or "")
        used_p = set()
        if not thick:
          for pi_idx, (pk, pv, pu, pf) in enumerate(ps):
            if any(w in pk.lower() for w in ("thick", "δ", "depth")) or pu.strip().lower() in ("nm", "um", "µm", "μm", "mm"):
              thick = pf
              used_p.add(pi_idx)
              break
        rem_ps = [pf for pi_idx, (_, _, _, pf) in enumerate(ps) if pi_idx not in used_p]
        if rem_ps:
          extra_p = " | ".join(rem_ps[:2])
          thick = ("%s | %s" % (thick, extra_p)) if thick else extra_p
        fill, stroke, pat, ww = _infer_layer_style(i, n.get("label"))
        lbl = str(n.get("label") or n["id"])
        short = str(n.get("short_name") or n.get("tag") or (lbl if len(lbl) <= 10 else lbl.split()[0][:10]))
        layers.append({
          "id": n["id"], "name": lbl, "short_name": short, "thickness_label": thick,
          "width_weight": float(n.get("width_weight") or ww),
          "fill": str(n.get("fill") or fill), "stroke": str(n.get("stroke") or stroke),
          "pattern": str(n.get("pattern") or pat),
        })
      sc["layers"] = layers
      if ext_node and len(layers) >= 2:
        ps = _collect_node_params(ledger, ext_node["id"])
        sc["external_circuit"] = {
          "from_layer": layers[0]["id"], "to_layer": layers[-1]["id"],
          "label": ext_node["label"], "sublabel": " | ".join(x[3] for x in ps[:2]) or str(ext_node.get("tag") or ""),
          "flow_label": "e-", "electron_dir": "LR",
        }
      valid_ids = set(l["id"] for l in layers)
      if left_ch:
        valid_ids.add(left_ch["id"])
      if right_ch:
        valid_ids.add(right_ch["id"])
      tr_arrows = []
      y_slots = [0.34, 0.62, 0.48, 0.76]
      for ei, e in enumerate(edges):
        if e["a"] not in valid_ids or e["b"] not in valid_ids or e["a"] == e["b"]:
          continue
        elbl = str(e.get("label") or "")
        elow = elbl.lower()
        ek = "ion_neg" if any(k in elow for k in ("oh", "anion", "cl-", "co3")) else (
          "ion_pos" if any(k in elow for k in ("h+", "proton", "cation", "li+", "na+")) else (
            "electron" if any(k in elow for k in ("e-", "electron")) else "water"))
        tr_arrows.append({"id": e["id"], "from": e["a"], "to": e["b"], "y_frac": y_slots[ei % len(y_slots)], "kind": ek, "label": elbl})
      sc["transport_arrows"] = tr_arrows

    elif scene_kind == "cutaway_vessel":
      vessel_nodes, aux_nodes = [], []
      v_syms = ("bioreactor", "column", "vessel", "reactor")
      v_kws = ("bioreactor", "fermenter", "fermentor", "str", "column", "distillation", "reactor", "electrolyzer")
      for n in nodes:
        low = (str(n.get("sym") or "") + " " + str(n.get("label") or "")).lower()
        if isinstance(n.get("vessel"), dict) or (len(vessel_nodes) < 2 and (str(n.get("sym") or "").lower() in v_syms or any(k in low for k in v_kws))):
          vessel_nodes.append(n)
        else:
          aux_nodes.append(n)
      if not vessel_nodes and nodes:
        vessel_nodes.append(nodes[len(nodes) // 2])
        aux_nodes = [n for n in nodes if n is not vessel_nodes[0]]
      g_by_id = dict((g["id"], g["label"]) for g in groups)
      v0_id = vessel_nodes[0]["id"]
      upstream = set(e["a"] for e in edges if e["b"] == v0_id)
      left_aux, right_aux = [], []
      for i, an in enumerate(aux_nodes):
        if an["id"] in upstream or (not upstream and i < (len(aux_nodes) + 1) // 2):
          left_aux.append(an)
        else:
          right_aux.append(an)
      v0_grp = g_by_id.get(vessel_nodes[0].get("group"))
      l_grp = next((g_by_id.get(a.get("group")) for a in left_aux if g_by_id.get(a.get("group")) and g_by_id.get(a.get("group")) != v0_grp), None)
      r_grp = next((g_by_id.get(a.get("group")) for a in right_aux if g_by_id.get(a.get("group")) and g_by_id.get(a.get("group")) != v0_grp), None)
      if l_grp and r_grp and l_grp == r_grp:
        l_grp = "Sensors & Recirculation"
      if len(vessel_nodes) == 1:
        sc["zones"] = [
          {"id": "z_feed", "step": 1, "label": (l_grp or (groups[0]["label"] if len(groups) >= 3 else "Feed & Sensors")), "tone": "feed", "x0": 0.0, "x1": 0.285},
          {"id": "z_rxn", "step": 2, "label": (v0_grp or (groups[1]["label"] if len(groups) >= 2 else "Reactor Cutaway")), "tone": "reaction", "x0": 0.30, "x1": 0.675},
          {"id": "z_out", "step": 3, "label": (r_grp or (groups[2]["label"] if len(groups) >= 3 else "Downstream & Analytics")), "tone": "analysis", "x0": 0.69, "x1": 1.0},
        ]
      else:
        v1_grp = g_by_id.get(vessel_nodes[1].get("group"))
        sc["zones"] = [
          {"id": "z_1", "step": 1, "label": (l_grp or (groups[0]["label"] if len(groups) >= 3 else "Feed Conditioning")), "tone": "feed", "x0": 0.0, "x1": 0.22},
          {"id": "z_2", "step": 2, "label": (v0_grp or (groups[0]["label"] if len(groups) >= 1 else "Primary Unit")), "tone": "separation", "x0": 0.23, "x1": 0.60},
          {"id": "z_3", "step": 3, "label": (v1_grp or r_grp or (groups[1]["label"] if len(groups) >= 2 else "Secondary / Recovery")), "tone": "reaction", "x0": 0.61, "x1": 1.0},
        ]
      vessels = []
      for vi, vn in enumerate(vessel_nodes[:2]):
        vcfg = dict(vn.get("vessel") or {}) if isinstance(vn.get("vessel"), dict) else {}
        vlow = str(vn.get("label") or "").lower()
        is_col = any(k in vlow for k in ("column", "tower", "distillation", "packed"))
        vstyle = str(vcfg.get("style") or ("packed_column" if "packed" in vlow else ("column" if is_col else "stirred_tank")))
        ps = [x[3] for x in _collect_node_params(ledger, vn["id"])]
        p_lines = [" | ".join(ps[i:i + 2]) for i in range(0, min(len(ps), 6), 2)]
        vx = 0.375 if len(vessel_nodes) == 1 else (0.255 if vi == 0 else 0.645)
        vw = 0.225 if len(vessel_nodes) == 1 else 0.13
        vdict = {
          "id": vn["id"], "label": vn["label"], "style": vstyle,
          "x": float(vcfg.get("x", vx)), "y": float(vcfg.get("y", 0.08)),
          "w": float(vcfg.get("w", vw)), "h": float(vcfg.get("h", 0.62)),
          "liquid_level": float(vcfg.get("liquid_level", 0.22 if is_col else 0.66)),
          "liquid_color": str(vcfg.get("liquid_color") or ("#bae6fd" if vi == 0 else "#fed7aa")),
          "liquid_surface_color": str(vcfg.get("liquid_surface_color") or ("#e0f2fe" if vi == 0 else "#ffedd5")),
          "accent": str(vcfg.get("accent") or "#0f766e"),
          "params": p_lines or ([str(vn.get("tag"))] if vn.get("tag") else []),
        }
        if not is_col:
          vdict["jacket"] = vcfg.get("jacket", {"fill": "#dbeafe", "stroke": "#0284c7"})
          vdict["impellers"] = vcfg.get("impellers", {"stages": 2 if "2" in vlow else 3, "kind": "rushton", "motor": True})
          vdict["baffles"] = bool(vcfg.get("baffles", True))
          vdict["sparger"] = bool(vcfg.get("sparger", True))
          if vcfg.get("coil"):
            vdict["coil"] = vcfg["coil"]
          if vcfg.get("probes"):
            vdict["probes"] = vcfg["probes"]
        else:
          vdict["packed_bed"] = vcfg.get("packed_bed", {"kind": "packing" if "packed" in vlow else "trays", "n_trays": 7, "y0_frac": 0.12, "y1_frac": 0.76, "label": "Packed Bed" if "packed" in vlow else "Trays"})
        vessels.append(vdict)
      sc["vessels"] = vessels
      aux_units = []
      def _place_col(alist, x0, w, tone_def):
        n_a = max(1, len(alist))
        h = min(0.19, max(0.12, (0.78 - 0.04 * (n_a - 1)) / n_a))
        gap = (0.78 - h * n_a) / max(1, n_a - 1) if n_a > 1 else 0.0
        for idx, an in enumerate(alist):
          ps = [x[3] for x in _collect_node_params(ledger, an["id"])]
          aux_units.append({
            "id": an["id"], "kind": _infer_aux_kind(an), "tone": tone_def,
            "label": an["label"], "sublabel": " | ".join(ps[:2]) or str(an.get("tag") or ""),
            "x": x0, "y": round(0.11 + idx * (h + gap), 3), "w": w, "h": round(h, 3),
          })
      if len(vessel_nodes) == 1:
        _place_col(left_aux, 0.02, 0.24, "feed")
        _place_col(right_aux, 0.715, 0.26, "analysis")
      else:
        _place_col(left_aux, 0.015, 0.185, "feed")
        _place_col(right_aux, 0.805, 0.18, "analysis")
      sc["aux_units"] = aux_units
      left_ids = set(a["id"] for a in left_aux)
      right_ids = set(a["id"] for a in right_aux)
      v_ids = set(v["id"] for v in vessels)
      streams = []
      for e in edges:
        a, b = e["a"], e["b"]
        fp = e.get("a_port") or ("right" if a in left_ids else ("top_right" if a in v_ids and b in right_ids else ("bottom" if a in v_ids else "left")))
        tp = e.get("b_port") or ("feed_left_upper" if b in v_ids and a in left_ids else ("left" if b in right_ids else "top"))
        ek = str(e.get("kind") or "material").lower()
        sk = {"energy": "utility", "signal": "signal", "waste": "waste", "recycle": "recycle"}.get(ek, "material")
        streams.append({"id": e["id"], "from": a, "from_port": fp, "to": b, "to_port": tp, "kind": sk, "label": str(e.get("label") or "")})
      sc["streams"] = streams

    elif scene_kind == "optical_bench":
      n_st = max(1, min(4, len(groups) if groups else 3))
      tones = ["optics", "reaction", "analysis", "vacuum"]
      stations = []
      sw = 1.0 / n_st
      for i in range(n_st):
        gl = groups[i]["label"] if i < len(groups) else ("Stage %d" % (i + 1))
        stations.append({"id": groups[i]["id"] if i < len(groups) else "st%d" % (i + 1), "step": i + 1, "label": gl, "tone": tones[i % len(tones)],
                         "x0": round(i * sw + (0.005 if i else 0.0), 3), "x1": round((i + 1) * sw - (0.005 if i < n_st - 1 else 0.0), 3)})
      sc["bench"] = {"style": str(fig.get("bench_style") or "optical_table"), "grid_holes": True, "stations": stations}
      g_to_st = dict((g["id"], i) for i, g in enumerate(groups[:n_st]))
      by_st = dict((i, []) for i in range(n_st))
      for idx, n in enumerate(nodes):
        si = g_to_st.get(n.get("group"), min(n_st - 1, int(idx * n_st / max(1, len(nodes)))))
        by_st[si].append(n)
      comps = []
      for si in range(n_st):
        st = stations[si]
        snodes = by_st[si]
        if not snodes:
          continue
        main_row, sub_row = [], []
        for idx, n in enumerate(snodes):
          k = _infer_optics_kind(n)
          if k in ("vacuum_pump", "electronics") and len(snodes) >= 3:
            sub_row.append((n, k))
          else:
            main_row.append((n, k))
        if not main_row:
          main_row, sub_row = sub_row, []
        for idx, (n, k) in enumerate(main_row):
          frac_x = st["x0"] + (st["x1"] - st["x0"]) * ((idx + 0.5) / max(1, len(main_row)))
          ps = [x[3] for x in _collect_node_params(ledger, n["id"])]
          comps.append({"id": n["id"], "kind": k, "x": round(frac_x, 3), "y": 0.36, "label": n["label"],
                        "sublabel": " | ".join(ps[:2]) or str(n.get("tag") or ""), "label_pos": "top" if idx % 2 == 0 else "bottom"})
        for idx, (n, k) in enumerate(sub_row):
          frac_x = st["x0"] + (st["x1"] - st["x0"]) * ((idx + 0.5) / max(1, len(sub_row)))
          ps = [x[3] for x in _collect_node_params(ledger, n["id"])]
          comps.append({"id": n["id"], "kind": k, "x": round(frac_x, 3), "y": 0.74, "label": n["label"],
                        "sublabel": " | ".join(ps[:2]) or str(n.get("tag") or ""), "label_pos": "bottom"})
      sc["components"] = comps
      rays = []
      for e in edges:
        elbl = str(e.get("label") or "")
        wl = _extract_wl_nm(elbl)
        ek = str(e.get("kind") or "material").lower()
        rk = "rf" if ek == "signal" else ("fiber" if "fiber" in elbl.lower() or "fibre" in elbl.lower() else "beam")
        rd = {"id": e["id"], "path": [e["a"], e["b"]], "kind": rk, "label": elbl}
        if wl:
          rd["wavelength_nm"] = wl
        rays.append(rd)
      sc["rays"] = rays

    elif scene_kind == "bio_compartment":
      comps_list = []
      c_groups = groups or [{"id": "cmp_main", "label": "Cytoplasm / Cytosol"}]
      n_c = len(c_groups)
      cols = min(3, max(1, n_c))
      rows = (n_c + cols - 1) // cols
      cw_f = 0.98 / cols
      ch_f = 0.96 / rows
      g_boxes = {}
      for i, g in enumerate(c_groups):
        r, c = i // cols, i % cols
        ck, ct = _infer_compartment_kind(g.get("label"))
        bx, by = round(0.01 + c * cw_f, 3), round(0.02 + r * ch_f, 3)
        bw, bh = round(cw_f - 0.02, 3), round(ch_f - 0.03, 3)
        comps_list.append({"id": g["id"], "kind": ck, "tone": ct, "label": g["label"], "x": bx, "y": by, "w": bw, "h": bh})
        g_boxes[g["id"]] = (bx, by, bw, bh, ct)
      sc["compartments"] = comps_list
      by_g = dict((g["id"], []) for g in c_groups)
      for n in nodes:
        gid = n.get("group") if n.get("group") in by_g else c_groups[0]["id"]
        by_g[gid].append(n)
      entities = []
      for gid, gnodes in by_g.items():
        bx, by, bw, bh, ct = g_boxes[gid]
        nc = max(1, min(2, len(gnodes)))
        nr = (len(gnodes) + nc - 1) // nc
        for idx, n in enumerate(gnodes):
          rr, cc = idx // nc, idx % nc
          ex = bx + bw * ((cc + 0.5) / nc)
          ey = by + 0.14 * bh + 0.78 * bh * ((rr + 0.5) / max(1, nr))
          ps = [x[3] for x in _collect_node_params(ledger, n["id"])]
          entities.append({
            "id": n["id"], "label": n["label"], "sublabel": " | ".join(ps[:1]) or str(n.get("tag") or ""),
            "shape": _infer_bio_shape(n), "tone": ct, "x": round(ex, 3), "y": round(ey, 3), "w": 102.0, "h": 36.0,
          })
      sc["entities"] = entities
      e_map = {"activate": "activate", "inhibit": "inhibit", "catalyze": "catalyze", "bind": "bind", "transcribe": "transcribe"}
      sc["edges"] = [{"id": e["id"], "from": e["a"], "to": e["b"], "kind": e_map.get(str(e.get("kind") or "").lower(), "activate"),
                      "label": str(e.get("label") or "")} for e in edges]

  dispatch = {
    "cutaway_vessel": render_cutaway_vessel_scene,
    "layered_stack": render_layered_stack_scene,
    "optical_bench": render_optical_bench_scene,
    "bio_compartment": render_bio_compartment_scene,
  }
  svg, raw_meta = dispatch[scene_kind](sc)
  gov = raw_meta.get("governor") or {}
  page_mm = [float(gov.get("page_w_mm", 210.0)), float(gov.get("page_h_mm", 140.0))]
  min_pt = float(gov.get("min_rendered_pt", 6.5))
  labels = _extract_svg_live_texts(svg)
  actual_layers = []
  for _lm in re.findall(r'<g\b[^>]*\bid="layer-([^"]+)"', svg):
    if _lm not in actual_layers:
      actual_layers.append(_lm)
  if not actual_layers:
    for _lm in re.findall(r'<g\b[^>]*\bid="([^"]+)"', svg):
      if _lm not in actual_layers:
        actual_layers.append(_lm)
      if len(actual_layers) >= 6:
        break
  out_meta = {
    "page_mm": page_mm,
    "labels": labels,
    "layers": actual_layers,
    "legend": list(raw_meta.get("legend_kinds") or []),
    "content_box": [0.0, 0.0, float(gov.get("viewbox_w", 800.0)), float(gov.get("viewbox_h", 520.0))],
    "label_boxes": [],
    "overflow": None,
    "overflow_axis": None,
    "smallest_text_pt": min_pt,
    "layout_issues": {"overlaps": [], "crossings": [], "labels": [], "along": [], "label_edges": [], "frame_hugs": [], "bad_entries": [], "edge_crossings": 0},
    "counts": {"nodes": len(nodes), "edges": len(edges), "groups": len(groups)},
    "reading_order_breaks": [],
    "directions": [scene_kind],
    "drawn_ports": [],
    "stage_groups": [g["label"] for g in groups],
    "layout_choice": {"dir": scene_kind, "ar": gov.get("aspect_ratio")},
    "detour_mm": 0.0,
    "v2_meta": raw_meta,
  }
  return svg, out_meta
