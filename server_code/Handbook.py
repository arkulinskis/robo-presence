"""The maker's handbook (New Dawn, 2026-12-26): the reference build, the swap-a-part list and the fault finder.

Read this first: NOBODY HAS BUILT THE REFERENCE ROBOT YET. Everything here comes from datasheets and from software tests.
The page says so until an owner has filled in a week of test log and an admin has confirmed it (Workshop.py).
Prices: with a source and a date, or "about". Pins are those of Parts.preset("pi").
"""
import anvil.server

from . import common as C
from . import Parts

CHECKED = "26 December 2026"

SOURCES = {
    "pi_price": ("Raspberry Pi price list, October 2026", "https://www.raspberrypi.com/news/price-increases-for-2gb-raspberry-pi-4-and-raspberry-pi-5/"),
    "pi_gpio": ("Raspberry Pi: GPIO voltages and currents", "https://www.raspberrypi.com/documentation/computers/raspberry-pi.html"),
    "tt": ("Adafruit 3777: TT motor", "https://www.adafruit.com/product/3777"),
    "tb6612": ("Pololu 713: TB6612FNG carrier", "https://www.pololu.com/product/713"),
    "drv8833": ("Pololu 2130: DRV8833 carrier", "https://www.pololu.com/product/2130"),
    "l298n": ("ST: L298 datasheet", "https://www.st.com/en/product/L298"),
    "sg90": ("ProtoSupplies: SG90 servo", "https://protosupplies.com/product/servo-motor-micro-sg90/"),
    "hcsr04": ("The Pi Hut: HC-SR04 with a voltage divider", "https://thepihut.com/blogs/raspberry-pi-tutorials/hc-sr04-ultrasonic-range-sensor-on-the-raspberry-pi"),
    "cpsc": ("U.S. CPSC: warning about loose 18650 cells", "https://cpsc.gov/Newsroom/News-Releases/2021/CPSC-Issues-Consumer-Safety-Warning-Serious-Injury-or-Death-Can-Occur-if-Lithium-Ion-Battery-Cells-Are-Separated-from-Battery-Packs-and-Used-to-Power-Devices"),
}

# id, what, how many, the numbers that matter, price text, source key, share per class robot (False = one per class)
PARTS = [
    ("pi", "Raspberry Pi 4 Model B, 2 GB", 1, "Its pins work at 3.3 V and don't survive 5 V. 16 mA per pin, 50 mA together.", "$67.50 (1 Oct 2026)", "pi_price"),
    ("sd", "microSD card, 32 GB", 1, "With Raspberry Pi OS (64-bit) on it.", "about $8", None),
    ("camera", "Raspberry Pi Camera Module 3 with its Pi 4 cable", 1, "Goes into the CAMERA socket, not DISPLAY.", "about $25", None),
    ("bank", "USB power bank with a 5 V, 3 A output, and a USB-C cable", 1, "Feeds the Pi only. A finished, certified one: no loose lithium cells.", "about $30", "cpsc"),
    ("chassis", "Two-wheel chassis kit with two TT gear motors, two wheels and a ball caster", 1, "Motors: 3 to 6 V, 1.5 A each when stalled at 6 V.", "about $15 (one TT motor alone: $2.95)", "tt"),
    ("driver", "TB6612FNG motor driver on a carrier board", 1, "Motor supply 4.5 to 13.5 V, 1 A per motor, 3 A for a moment.", "$4.95 (26 Dec 2026)", "tb6612"),
    ("aa", "6 rechargeable NiMH AA cells, a holder with leads, and a charger for them", 1, "7.2 V together. The speed limit of 0.8 keeps the motors under 6 V on average.", "about $35 with the charger", None),
    ("switch", "Power switch for the motor battery, rated 5 A DC or more", 1, "The real emergency stop. Put it on top, where a hand finds it first.", "about $3", None),
    ("fuse", "In-line fuse holder with a 3 A fuse", 1, "In the plus wire, right after the battery.", "about $4", None),
    ("ubec", "5 V, 3 A step-down converter (often sold as a UBEC)", 1, "Makes 5 V for the two servos. Its input must still work at 6 V: read the seller's sheet.", "about $7", None),
    ("servos", "2 SG90 micro servos with a pan-and-tilt bracket", 1, "4.8 to 6 V, up to 0.65 A each when stuck. Never powered from the Pi.", "about $10", "sg90"),
    ("sonar", "HC-SR04 distance sensor, one 1 kΩ and one 2 kΩ resistor", 1, "It answers with 5 V: the two resistors bring that down to 3.3 V for the Pi.", "about $4", "hcsr04"),
    ("light", "White LED with a 330 Ω resistor", 1, "About 1 to 4 mA from the pin, far under the 16 mA limit.", "about $1", "pi_gpio"),
    ("buzzer", "Active buzzer module with its own transistor (sounds when its input is high)", 1, "A bare buzzer can ask more than a pin may give.", "about $2", "pi_gpio"),
    ("bits", "Half-size breadboard, jumper wires, small screws, cable ties", 1, "", "about $10", None),
]

POWER = [
    ("p_off", "Start with the battery out", "Take the AA cells out and unplug the power bank. Wire first, power last."),
    ("p_fuse", "Battery plus to the fuse, fuse to the switch", "The fuse sits right after the battery. The switch comes next, on top of the robot."),
    ("p_vm", "Switch to VM on the motor driver, and to the 5 V converter", "One wire from the switch splits to both. With the switch off, neither the wheels nor the camera head can move."),
    ("p_gnd", "One shared ground", "Battery minus, driver GND, converter minus and a GND pin of the Pi all meet on the breadboard's blue rail."),
    ("p_vcc", "Pi 3.3 V to VCC on the driver", "VCC is the driver's logic side: 3.3 V from the Pi, never the battery."),
]

NOT_TESTED = {
    "software": [
        "The robot code stops the wheels 0.5 s after the last command when the pilot's signal drops (measured with a simulated drop).",
        "If the program itself hangs, a second watcher stops the wheels after about 1 s (measured).",
        "The Arduino sketch stops its motors 0.7 s after the last command (compiled and run against a stand-in for the board, not on a board).",
        "The pin plan has no double use, and every voltage above was compared with a datasheet or a seller's sheet.",
    ],
    "not": [
        "Nobody has soldered, driven or filmed this robot yet.",
        "How long the batteries last, how warm the driver gets, how straight it drives.",
        "Whether the parts fit on every chassis sold under this name.",
        "Range: how far from the router the video stays smooth.",
    ],
}

SAFETY = [
    "The switch cuts the power of everything that moves. STOP on a screen is software and doesn't replace it.",
    "No loose lithium cells (18650). The U.S. consumer safety agency warns that they can burn or explode when used outside their pack.",
    "Charge the AA cells in their own charger, on a table, while you are in the room.",
    "First run with the wheels off the ground: put the robot on a mug.",
    "Keep fingers, hair and sleeves away from wheels and gears. Stairs and roads are out.",
]

FILMING = [
    "All parts on a table, with the list beside them (one shot from above).",
    "Each wiring step from above, hands in, 5 to 10 seconds each.",
    "The switch: robot driving, a hand flips it, wheels stop.",
    "First drive on the mug, then on the floor.",
    "Signal test: switch the router off while it drives slowly, with a stopwatch in the picture.",
    "The cockpit's screen recorded at the same moment as the room.",
    "Every fault you had and how you found it. These are the most useful minutes.",
    "Day seven: the battery test, from full to stop.",
]

# what you have -> what else must change. do = (kind, text); kinds: voltage, driver, pins, settings, parts
SWAPS: list = [
    {"id": "l298n", "from": "TB6612FNG driver", "to": "L298N driver", "why": "It's the one in most kits.",
     "do": [("voltage", "It loses about 1.8 V at 1 A, up to 4.9 V at 2 A. From 7.2 V the motors get roughly 5.4 V: slower, and the driver gets warm."),
            ("driver", "Its logic side needs 5 V. Its inputs read the Pi's 3.3 V as high (the datasheet asks for 2.3 V)."),
            ("pins", "Same six pins: 17, 27, 12 and 23, 24, 13. No standby pin, so GPIO 25 becomes free. Pull the ENA and ENB jumpers off, or the speed can't be set."),
            ("settings", "In Parts, set the driver to L298N and the top speed to 1.0.")], "src": ["l298n"]},
    {"id": "drv8833", "from": "TB6612FNG driver", "to": "DRV8833 driver", "why": "Smaller, and it works from 2.7 V.",
     "do": [("voltage", "2.7 to 10.8 V, 1.2 A per motor. 6 AA cells (7.2 V) are fine; a 3-cell lithium pack is not."),
            ("driver", "No separate logic supply: leave the wire from the Pi's 3.3 V off."),
            ("pins", "Only four pins, and all four carry the speed: 17, 27 and 23, 24. GPIO 12, 13 and 25 become free."),
            ("settings", "In Parts, set the driver to DRV8833.")], "src": ["drv8833"]},
    {"id": "pi5", "from": "Raspberry Pi 4", "to": "Raspberry Pi 5", "why": "Faster, or the one you own.",
     "do": [("voltage", "It wants a 5 V, 5 A supply to give its USB ports full power. On a 3 A power bank it runs, with less for USB."),
            ("parts", "The camera needs the narrow Pi 5 cable (22 pins)."),
            ("driver", "The tool that times servo pulses exactly (pigpio) doesn't run on a Pi 5, so servos on plain pins twitch. Add a PCA9685 servo board."),
            ("pins", "The PCA9685 uses GPIO 2 and 3. GPIO 18 and 19 become free.")], "src": ["pi_gpio"]},
    {"id": "zero2", "from": "Raspberry Pi 4", "to": "Raspberry Pi Zero 2 W", "why": "Small and light.",
     "do": [("voltage", "Same 3.3 V pins, and it needs less current: a 5 V, 2.5 A output is enough."),
            ("parts", "The camera needs the narrow cable (22 pins). You may have to solder the pin header."),
            ("pins", "Same numbers, same places."),
            ("settings", "Start with 640x480 at 15 frames: it has far less power for video.")], "src": ["pi_gpio"]},
    {"id": "pca9685", "from": "Servos on Pi pins", "to": "PCA9685 servo board", "why": "Steady servos, up to sixteen.",
     "do": [("voltage", "VCC takes the Pi's 3.3 V. V+ (the servos) takes 5 V from the converter, never from the Pi."),
            ("pins", "SDA to GPIO 2, SCL to GPIO 3. GPIO 18 and 19 become free."),
            ("settings", "In Parts, set both servos to PCA9685, channels 0 and 1, address 0x40. Switch I2C on with raspi-config.")], "src": ["pi_gpio"]},
    {"id": "webcam", "from": "Camera Module 3", "to": "USB webcam", "why": "You have one, and it brings a microphone.",
     "do": [("voltage", "It draws its power from the Pi's USB port. If the Pi restarts when video starts, the power bank is too weak."),
            ("pins", "No pins change."),
            ("settings", "In Parts, set the camera source to USB. Tick the microphone if it has one.")], "src": []},
    {"id": "sonar3v", "from": "HC-SR04", "to": "HC-SR04P (3.3 V version)", "why": "No resistors.",
     "do": [("voltage", "Power it from 3.3 V, then its answer is 3.3 V too. Read the seller's sheet: many boards sold under this name are the 5 V one."),
            ("pins", "Same pins: trigger 5, echo 6. Leave the two resistors out only when it runs from 3.3 V."),
            ("settings", "Nothing changes in Parts.")], "src": ["hcsr04"]},
    {"id": "lipo", "from": "6 AA cells (7.2 V)", "to": "A finished 2-cell lithium pack (7.4 V)", "why": "Lighter, more current.",
     "do": [("voltage", "8.4 V when full. The TB6612FNG and the L298N take it, and so does the DRV8833."),
            ("parts", "Only a finished pack with a protection circuit and its own charger. Never loose cells. The fuse stays."),
            ("settings", "Set the top speed to 0.7 so the 6 V motors stay under 6 V on average. Stop at 6.6 V.")], "src": ["cpsc"]},
    {"id": "arduino", "from": "Motors on the Pi", "to": "Motors on an Arduino Nano", "why": "The motors have their own brain, with its own stop.",
     "do": [("voltage", "A classic Nano works with 5 V and talks to the Pi over the USB cable, so no 3.3 V problem. It can read the battery through a divider."),
            ("driver", "Same TB6612FNG. Its VCC now comes from the Arduino's 5 V."),
            ("pins", "Arduino 7, 8, 5 (left), 4, 12, 6 (right), A2 (standby)."),
            ("settings", "New robot: choose Pi + Arduino. Existing robot: Parts, change the driver to Arduino, then upload the sketch.")], "src": ["tb6612"]},
]

# symptom -> three checks, each with a drawing (theme/assets/rp-nd.js draws them: RP.drawing)
FAULTS: list = [
    {"id": "wheels", "title": "The wheels don't turn", "part": "drive", "checks": [
        ("switch", "Is the motor switch on, and is there a battery behind it?", "The Pi has its own power bank. It can be awake while the motors have nothing. Measure 6 to 8 V between VM and GND on the driver."),
        ("standby", "Is STBY connected?", "The TB6612FNG sleeps while STBY is low. Its wire goes to GPIO 25. With it loose, everything looks right and nothing moves."),
        ("ground", "Do the battery, the driver and the Pi share one ground?", "Without a shared GND the driver can't read the Pi's signals.")]},
    {"id": "backwards", "title": "It turns when it should drive straight", "part": "drive", "checks": [
        ("swap", "Does one wheel run backwards?", "Swap the two wires of that motor, or tick Invert for that side in Parts. One of them, not both."),
        ("sides", "Are left and right exchanged?", "Press left with the robot on a mug. If it turns right, exchange the two motors on the driver."),
        ("trim", "Does it only drift a little?", "That's normal: two motors are never the same. Use Trim in Parts, 0.05 at a time.")]},
    {"id": "noserver", "title": "The robot stays offline", "part": None, "checks": [
        ("light", "Is the red light on the Pi on, and does the green one blink?", "Red only: the memory card isn't being read. Neither: no power."),
        ("wifi", "Is it on your Wi-Fi?", "Look for its name in your router's list. School and hotel networks with a login page don't work: use a phone hotspot."),
        ("terminal", "What does the robot say?", "On the Pi, type: robopresence info. It names the board, the camera and the version.")]},
    {"id": "novideo", "title": "Connected, but no picture", "part": None, "checks": [
        ("cable", "Is the camera cable the right way round and in the right socket?", "On a Pi 4 the blue side faces the USB ports. The socket says CAMERA. Switch off before you touch it."),
        ("terminal", "Does the Pi see the camera?", "Type: rpicam-hello --list-cameras. An empty list means the cable or the socket."),
        ("wifi", "Does your network let video through?", "Open Connection check here in the app, on the same network as the pilot.")]},
    {"id": "restarts", "title": "The Pi restarts when it drives", "part": None, "checks": [
        ("bank", "Do the motors have their own battery?", "Motors pull the voltage down when they start. The Pi needs its own power bank."),
        ("cable", "Is the USB cable short and thick?", "A thin one loses voltage on the way. Try the cable that came with a phone charger of 3 A."),
        ("terminal", "Does the Pi complain about its power?", "Type: vcgencmd get_throttled. Anything other than 0x0 means that the voltage was too low.")]},
    {"id": "servo", "title": "The camera head twitches or doesn't move", "part": "servo", "checks": [
        ("ubec", "Do the servos have their own 5 V?", "They come from the converter, behind the motor switch. Switch off means no camera head."),
        ("signal", "Is the signal wire on the right pin?", "Orange or yellow is the signal: GPIO 18 for left and right, 19 for up and down. Brown is ground."),
        ("pwm", "Twitching only?", "On a Pi 5, or without pigpio, the pulses aren't steady. Use a PCA9685 board.")]},
    {"id": "sonar", "title": "The distance is wrong or missing", "part": "distance", "checks": [
        ("divider", "Are both resistors in the echo wire?", "Echo, 1 kΩ, GPIO 6, 2 kΩ, ground. Without them 5 V reaches a 3.3 V pin and can kill it."),
        ("signal", "Are trigger and echo exchanged?", "Trigger goes to GPIO 5, echo to GPIO 6."),
        ("surface", "What is it looking at?", "Curtains and slanted walls send no echo back. Try a box, 50 cm away, straight ahead.")]},
    {"id": "stops", "title": "It stops by itself all the time", "part": "distance", "checks": [
        ("wifi", "Is the signal weak?", "No command for half a second stops the wheels. That's the safety stop doing its job. Move closer to the router."),
        ("surface", "Does the sonar see the robot's own wheel or a cable?", "Pause forward under 25 cm also counts for its own parts. Look at the distance in the cockpit while it stands still."),
        ("battery", "Is the battery low?", "Under about 6 V the motors stall and the driver protects itself. Charge the AA cells.")]},
    {"id": "code", "title": "The install command fails", "part": None, "checks": [
        ("clock", "Is the code older than a day?", "An install code works once, for 24 hours. Make a new one in the Install tab."),
        ("terminal", "Did you copy the whole line?", "It starts with curl and ends with sudo bash. The quotes belong to it."),
        ("wifi", "Does the Pi have internet?", "Type: ping -c 3 raspberrypi.com.")]},
    {"id": "nostop", "title": "The wheels keep turning after a crash", "part": "drive", "checks": [
        ("switch", "Switch the motor battery off", "First the switch, then the search for the reason."),
        ("terminal", "Is the robot code 1.1 or newer?", "From 1.1 the pins are switched off when the program ends for any reason. Type: robopresence update."),
        ("standby", "Is STBY on a pin?", "If it's wired straight to 3.3 V, the driver never sleeps. Put it on GPIO 25.")]},
]


def reference_config():
    """The reference robot's parts: the Pi preset, with the sonar allowed to stop it and calm speeds."""
    cfg = Parts.preset("pi", "Reference build")
    for p in cfg["parts"]:
        if p["type"] == "distance":
            p["stop_at"] = 25
    return Parts.clean(cfg)[0]


def _src(key):
    s = SOURCES.get(key) if key else None
    return {"name": s[0], "url": s[1]} if s else None


def parts_list(robots=1):
    return [{"id": i, "what": w, "n": n * robots, "spec": spec, "price": price, "source": _src(src)}
            for i, w, n, spec, price, src in PARTS]


@anvil.server.callable
def handbook():
    """Public: everything the #reference, #swaps and #faults pages show, plus the owner's week of testing once confirmed."""
    t = C.get_setting("reference_tested")
    return C.ok(parts=parts_list(), power=[{"id": a, "title": b, "text": c} for a, b, c in POWER],
                pins=pin_rows(reference_config()), software=NOT_TESTED["software"], untested=NOT_TESTED["not"], safety=SAFETY,
                filming=FILMING, checked=CHECKED, tested=t if isinstance(t, dict) and t.get("robot") else None,
                swaps=[{"id": s["id"], "from": s["from"], "to": s["to"], "why": s["why"],
                        "do": [{"kind": k, "text": x} for k, x in s["do"]], "src": [_src(k) for k in s["src"]]} for s in SWAPS],
                faults=[{"id": f["id"], "title": f["title"], "part": f["part"],
                         "checks": [{"draw": d, "q": q, "a": a} for d, q, a in f["checks"]]} for f in FAULTS],
                sources=[_src(k) for k in SOURCES])


# header pin number of each GPIO on the 40-pin Raspberry Pi header
HEADER = {2: 3, 3: 5, 4: 7, 14: 8, 15: 10, 17: 11, 18: 12, 27: 13, 22: 15, 23: 16, 24: 18, 10: 19, 9: 21, 25: 22, 11: 23, 8: 24,
          7: 26, 0: 27, 1: 28, 5: 29, 6: 31, 12: 32, 13: 33, 19: 35, 16: 36, 26: 37, 20: 38, 21: 40}


def pin_rows(cfg):
    """One row per wire: part, what the pin does, where it goes on the board."""
    out = []
    for p in (cfg or {}).get("parts") or []:
        for f, v in (p.get("pins") or {}).items():
            on_pi = p.get("driver") != "arduino"
            where = "GPIO %s, header pin %s" % (v, HEADER.get(v, "?")) if on_pi else "Arduino pin %s" % v
            out.append({"id": "w_%s_%s" % (p["id"], f), "part": p["id"], "label": p["label"], "wire": f.replace("_", " "), "to": where})
    return out
