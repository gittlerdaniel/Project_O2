"""How well each item EFFECT fits each Hero (Dan, Dec 28, for patch 1.2). Read off the kits, agreed with Dan; not test
results. A Hero not listed for an item is "fine". The patch's build review adds these to the plain stats."""

ITEM_FIT = {
    "Blink": {"insane": ("Ormund", "Rev", "Yago"), "good": ("Puck", "Nadaar", "Vaelos", "Qadir"),
              "wasted": ("Seira", "Lilith")},
    "Duelist's Sash": {"insane": ("Thalia", "Wickward"), "good": ("Mara", "Miyabi", "Yago"),
                       "wasted": ("#Caster", "#Support")},
    "Last Stand": {"insane": ("Vaelos",), "good": ("Qadir", "Kairon"), "wasted": ("Bluffstone", "Lorelei")},
    "Trollhunter's Edge": {"insane": ("Miyabi",), "good": ("Mara", "Thalia"), "wasted": ("#Caster",)},
    "Shadow Cloak": {"insane": ("Syrelle",), "good": ("Nia", "Vaelos"), "wasted": ("#Frontline",)},
    "Warhorn of Marching": {"insane": ("Uma", "Grimstag"), "good": ("Nadaar", "Elowen", "Flynn"),
                            "wasted": ("#Marksman",)},
    "Reaper's Scythe": {"insane": ("Lilith", "Jiao"), "good": ("Ivar", "Torvar"),
                        "wasted": ("#Frontline", "#Support")},
    "Longbow of the Marches": {"insane": ("Mara",), "good": ("Wickward", "Thalia", "Ivar"), "wasted": ("#melee",)},
    "Spellshredder": {"insane": ("Kairon", "Rhomir"), "good": ("Vaelos", "Qadir", "Nia", "Syrelle"),
                      "wasted": ("#ad",)},
    "Scorching Staff": {"good": ("Rev", "Maelyn", "Qadir"), "wasted": ("#ad",)},
    "Focused Fury": {"good": ("Vaelos", "Rhomir", "Syrelle", "Nia"), "wasted": ("Rev", "Maelyn", "#ad")},
}

# Blink's engage: the ability kind that makes blinking in worth it. Heroes not listed keep Blink for escaping
# (Vaelos and Qadir on purpose: Dan, Dec 28).
BLINK_ENGAGE = {"Ormund": "thunderclap", "Rev": "empower", "Yago": "shared_round", "Puck": "ripple",
                "Nadaar": "roar", "Uma": "hoofquake", "Jiao": "still_point"}
CLOAK_ENGAGE = ("Syrelle",)        # sneaks in with Shadow Cloak; the rest keep it for escaping


# Wound Fester (Dan, Dec 28): one of these on the enemy team = one player buys it, two or more = two do. The list is who heals
# 5,000+ a game (self and allies) in the latest test batch (1.1), never how popular a Hero is: the item follows the meta.
# Check it again with each patch's batch. Just under in 1.1: Rev and Ghasha, about 4,400-4,500.
HEALERS = ("Allegro", "Hester", "Miyabi", "Torvar", "Qadir", "Zhari")
OWN_HEAL_CUT = ("Dorla",)          # her Rot Bloom already cuts healing (cuts don't stack), so she is the last to buy it


def fit(item, name, role=None, melee=False, ad=False):
    """"insane", "good", "fine" or "wasted". A Hero named beats a group (#Role, #melee, #ad)."""
    f = ITEM_FIT.get(item, {})
    for grade in ("insane", "good", "wasted"):
        if name in f.get(grade, ()):
            return grade
    groups = {"#" + str(role)} | ({"#melee"} if melee else set()) | ({"#ad"} if ad else set())
    return "wasted" if groups & set(f.get("wasted", ())) else "fine"
