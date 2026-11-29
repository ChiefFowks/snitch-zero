"""Short, practical tips per category. 'short' fits the hunt screen (2 lines)."""

from .models import Category

TIPS: dict[Category, dict] = {
    Category.SKIMMER: {
        "short": ["Wiggle the reader. Loose or thick = walk away.",
                  "Pay inside or tap to pay instead.",
                  "Don't touch it. Tell staff or police."],
        "full": [
            "Wiggle the card reader. If it's loose, bulky or a different color than other pumps, don't use it.",
            "Check the security tape on the pump door. Cut, peeling or missing tape is a warning sign.",
            "Pumps closest to the store are watched more. Tap-to-pay or paying inside skips the reader.",
            "Never try to connect to it. Leave it in place, tell the attendant, and report it to police.",
            "No alert doesn't mean safe: some skimmers have no Bluetooth at all.",
        ],
    },
    Category.TRACKER: {
        "short": ["Car: wheel wells, bumpers, under seats.",
                  "Bags: linings, pockets, seams, gifts.",
                  "Fear stalking? Keep it as evidence first."],
        "full": [
            "In a car: wheel wells, behind bumpers, under seats, near the OBD port, trunk lining.",
            "In bags and clothes: linings, side pockets, seams. Check gifts and kids' toys too.",
            "Use Hunt to follow the signal. Hold it against your chest and turn slowly.",
            "If you fear stalking, contact police or an advocate BEFORE removing it. It's evidence, and disabling it may alert the person.",
            "US: National Domestic Violence Hotline 1-800-799-7233.",
            "Yours? Press I on the detail screen to ignore it.",
        ],
    },
    Category.GLASSES: {
        "short": ["Look for a lens at the hinge corners.",
                  "A white LED means it's recording.",
                  "Could be a Meta Quest too: 'possible'."],
        "full": [
            "Look for thick temple arms and a tiny camera lens at the hinge corners.",
            "A small white LED on the frame lights up while recording.",
            "Meta Quest headsets and other Meta devices share these IDs, so treat it as possible.",
            "You can ask if they're recording, or tell venue staff.",
        ],
    },
    Category.ALPR: {
        "short": ["Black pole, small solar panel.",
                  "Aimed at lanes near entrances/exits.",
                  "Confirm on the DeFlock map."],
        "full": [
            "Usually a black pole with a small solar panel, aimed at traffic lanes.",
            "Common at neighborhood entrances, shopping center exits and intersections.",
            "Newer Flock units may not broadcast Bluetooth, so the map is often more reliable.",
            "Check or add locations on the DeFlock community map (deflock.me).",
        ],
    },
}

HUNT_HOWTO_SWEEP = "Hold on your chest, turn slowly in place."
HUNT_HOWTO_HOTCOLD = "Walk a few steps, pause, watch the trend."
