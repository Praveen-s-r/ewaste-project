INFO = {
    "battery": ("Hazardous", "Lithium, lead, cadmium or other metals, depending on type",
                "Tape the terminals. Do not puncture, burn or bin it. Give it to an authorised collector."),
    "cable": ("Recyclable", "Copper, aluminium, plastic",
              "Do not burn off the insulation. Bundle and hand to an e-waste recycler."),
    "keyboard": ("Reusable / recyclable", "Plastic, small circuit board, wiring",
                 "Donate if working, otherwise send to an e-waste recycler."),
    "laptop": ("Repair / reuse / recycle", "Battery, circuit boards, aluminium, copper",
               "Back up and wipe data. Repair or donate if possible."),
    "mobile": ("Repair / reuse / recycle", "Battery, gold, copper and other metals",
               "Back up and factory reset. Remove SIM and memory card."),
    "mouse": ("Reusable / recyclable", "Plastic, circuit board, copper",
              "Remove batteries. Donate if working, otherwise recycle."),
    "pcb": ("Hazardous, high recovery value", "Copper, gold; may contain lead",
            "Do not heat or use acid at home. Give to an authorised recycler."),
}
ALIASES = {"phone": "mobile", "printed": "pcb", "circuit": "pcb"}

def get_info(label):
    name = label.lower()
    for word, key in ALIASES.items():
        if word in name:
            return INFO[key]
    for key, value in INFO.items():
        if key in name:
            return value
    return ("Unknown", "Not listed", "Ask an authorised e-waste recycler.")
