# Pixel contract of atlas slot 6 (dolmabahce), shared by make_atlas_dolmabahce.py (system Python) and
# build_dolmabahce.py (Blender). SIZES = the pictures; RECT = where the palace group's packer puts them.
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "palace"))
import atlas_rects  # noqa: E402

SIZES = {
    "dial": (196, 196),      # clock tower dial (refs/saat_kulesi/06): Ottoman numerals built of wedges
    "kpanel": (130, 240),    # the clock storey's middle bay: lattice, drapery, keystone, broken pediment, lobed window
    "ashlar": (104, 104),    # the tower's stone: mottled blocks with joints, 4.4 m square
    "karch": (116, 66),      # arched-opening surround: archivolt, cartouche keystone, garlands, side drops
    "kconsole": (56, 84),    # ornament band: scroll-topped pedestal with a rosette and a garland
    "kcrest": (96, 60),      # marble crest between the pedestals, its medallion empty as on refs/saat_kulesi/08
    "kbalc": (150, 30),      # balcony parapet: carved panel, balusters (2 modules)
    "kpan": (60, 40),        # two sunk panels: pedestals, platform sides
    "baro": (72, 72),        # barometer dial in the ground-floor arches
    "karma": (120, 75),      # the carved Ottoman arms over the door (refs/saat_kulesi/10), no lettering
    "railing": (240, 88),   # black cast-iron railing with gilded tips (mosque garden, sea rail)
    "plaque": (168, 114),    # marble plaque at the mosque gate
    "doorno": (44, 44),      # red door-number plate "36"
    "balust": (112, 48),     # white stone balustrade strip (mosque)
    "grille": (76, 214),     # the hall's tall arched windows: iron lattice over dark glass
    "flag": (108, 72),
    "board": (114, 102),     # visitor board in front of the tower: a picture and unreadable lines
}
RECT = atlas_rects.pack(SIZES)
