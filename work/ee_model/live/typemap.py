"""IRCC round name -> model round type (same labels as hist/ee_rounds_all.csv)."""
RULES = [("federal skilled worker", "FSW"), ("federal skilled trades", "FST"), ("canadian experience class", "CEC"), ("provincial nominee", "PNP"), ("pnp", "PNP"), ("french", "French"),
         ("healthcare", "Healthcare"), ("physician", "Physicians"), ("senior manager", "SeniorManagers"), ("trade", "Trades"),
         ("transport", "Transport"), ("education", "Education"), ("military", "Military"), ("research", "Researchers"),
         ("stem", "STEM"), ("agricultur", "Agriculture"),
         ("no program specified", "General"), ("general", "General")]
def round_type(name):
    n = str(name).lower()
    for key, t in RULES:
        if key in n: return t
    return "Other:" + str(name)
