"""The Class pack's four lessons (New Dawn, 2026-12-26). Lesson 1 is free for everyone; the server sends the text of 2 to 4
only to a teacher with the Class pack and to the teams of that teacher's class (Classes.py).

Written for ages 11 and up, 45 minutes each, 8 teams of 3. Not yet tried with a real class: the page says so.
"""

LESSONS = [
    {"n": 1, "title": "Drive before you build", "minutes": 45, "free": True,
     "aim": "Every team steers a robot in the simulator, says what each part does, and knows three ways to stop it.",
     "needs": ["One laptop, tablet or phone per team", "The class code on the board", "No robot, no accounts"],
     "plan": [(5, "Show the join page. Teams pick a made-up team name, no real names."),
              (10, "Free driving on the practice floor with arrow keys or the joystick."),
              (10, "Parts talk: wheels, driver, camera, distance sensor, battery. What stops working when each one is missing?"),
              (15, "The weekly course by hand. Each team gets three tries."),
              (5, "Stop drill. Say the word at any moment: every team stops its robot. Then press Stop all yourself.")],
     "tasks": [("drive", "Drive once around the practice floor without a bump."),
               ("parts", "Name five parts and what each one does."),
               ("stops", "Show three ways to stop: the button, the key, letting go."),
               ("course", "Finish the weekly course once.")],
     "code": "# Press Run and watch\nforward(50)\nright(90)\nforward(50)\nstop()\n",
     "check": "Ask one person per team: what happens when the signal drops? (It stops by itself after half a second.)",
     "safety": "Nothing real moves today. Agree on the stop word you'll use with the real robots."},
    {"n": 2, "title": "Tell it what to do", "minutes": 45, "free": False,
     "aim": "Teams write a program with moves and a loop, first as blocks, then as text, and predict where the robot ends.",
     "needs": ["One laptop or tablet per team", "Squared paper and a pencil", "The Code page"],
     "plan": [(5, "One person plays robot and obeys only: forward, left, right, stop."),
              (10, "Predict on paper where forward 50, right 90, forward 50 ends. Then run it."),
              (15, "Draw a square. First with eight lines, then with a loop. Which one is easier to change?"),
              (10, "Swap programs with another team. Predict first, run second."),
              (5, "What was different from the prediction, and why?")],
     "tasks": [("predict", "Predict a three-line program on paper, then run it."),
               ("square", "Drive a square with a loop."),
               ("change", "Change the square's size by changing one number."),
               ("read", "Explain another team's program out loud.")],
     "code": "# A square with a loop\nfor i in range(4):\n    forward(40)\n    right(90)\nstop()\n",
     "check": "Hide one number in the square program. Can they say what it does to the drawing?",
     "safety": "Still the simulator only."},
    {"n": 3, "title": "Eyes for the robot", "minutes": 50, "free": False,
     "aim": "Teams use the distance sensor in a condition, and the robot stops in front of a wall by its own decision.",
     "needs": ["One laptop or tablet per team", "A tape measure", "A box to act as a wall"],
     "plan": [(5, "Eyes shut, walk towards a wall, one hand out. When do you stop, and why not later?"),
              (10, "Read distance() while driving by hand. Compare with the floor plan."),
              (20, "Write: while the way is free, go on; else turn. Try it on the practice floor."),
              (10, "Make it fail: too fast, too late, at an angle. Write down what broke it."),
              (5, "Which jobs would you trust it with? Which not?")],
     "tasks": [("read", "Print the distance ten times while something moves."),
               ("stop", "Stop 30 cm before a wall."),
               ("wander", "Drive for one minute without a bump."),
               ("fail", "Write down one case where the sensor is wrong.")],
     "code": "# Drive until something is near, then turn\nfor i in range(20):\n    if distance() > 40:\n        forward(20)\n    else:\n        right(60)\nstop()\n",
     "check": "Why does the robot still bump into a chair leg? (The sensor sees a narrow cone in front.)",
     "safety": "The sensor is a helper. The hand at the switch stays the real stop."},
    {"n": 4, "title": "The real robot", "minutes": 60, "free": False,
     "aim": "Each team runs its own program on a real robot, compares it with the simulator, and explains the difference.",
     "needs": ["One robot per team, or one for the class to share", "Charged batteries, switches off", "The floor plan taped in 60 cm squares",
               "One adult at the switch of every moving robot"],
     "plan": [(10, "Safety round: switch, stop word, floor clear, hair and sleeves. Wheels up on a mug for the first run."),
              (10, "Measure: how far does forward(50) really go? Write it down."),
              (25, "Teams run their course program, one at a time per robot. Fix the numbers, try again."),
              (10, "Compare the simulator with the floor: wheels slip, batteries sag, floors differ."),
              (5, "Switches off, batteries out, end the class in the app.")],
     "tasks": [("safety", "Do the safety round and name the person at the switch."),
               ("measure", "Measure forward(50) three times."),
               ("run", "Run your program on the floor."),
               ("explain", "Explain one difference between the simulator and the floor.")],
     "code": "# Slow and short on a real floor\nforward(50)\nwait(1)\nright(90)\nforward(50)\nstop()\n",
     "check": "Why does the same program end somewhere else each time? (No wheel counters: the robot only knows time.)",
     "safety": "One robot moves at a time per 3 by 3 metre area. Nobody picks up a robot whose switch is on. Charging happens after class, watched."},
]

# marking sheet: what to look for, 0 to 4 points each
MARKS = [
    ("plan", "Plans and predicts", "Says where the robot will end before pressing Run."),
    ("code", "Program", "Uses a loop or a condition where it helps, and can explain it."),
    ("fix", "Finds faults", "Changes one thing at a time and says what it showed."),
    ("safe", "Works safely", "Knows the ways to stop, and uses the switch."),
    ("team", "Teamwork", "All three had their hands on the keys."),
]

# per class of 24: 8 robots. (what, how many, note)
CLASS_EXTRAS = [
    ("The parts of the reference build, times 8", 8, "One robot per team of three. Two teams can share a robot: then times 4."),
    ("Spare TT motors", 4, "The part that wears out first."),
    ("Spare 3 A fuses", 10, ""),
    ("Chargers that hold 8 or more AA cells", 3, "For 48 cells. Charge the evening before, with someone in the room."),
    ("Spare AA cells, charged", 12, "Two robots' worth."),
    ("Multimeter", 2, "Checking voltages before the first power-up."),
    ("Small screwdrivers", 8, ""),
    ("A Wi-Fi router of your own, or a phone hotspot", 1, "School networks with a login page keep robots out."),
    ("Masking tape, 50 m", 1, "For the floor plan in 60 cm squares."),
]


def lesson(n):
    return next((x for x in LESSONS if x["n"] == n), None)


def public(x, full):
    """What the browser gets. full=False: the title, aim and minutes only."""
    out = {"n": x["n"], "title": x["title"], "minutes": x["minutes"], "aim": x["aim"], "free": x["free"], "full": bool(full)}
    if full:
        out.update(needs=x["needs"], plan=[{"min": a, "text": b} for a, b in x["plan"]], code=x["code"], check=x["check"], safety=x["safety"],
                   tasks=[{"id": a, "text": b} for a, b in x["tasks"]])
    return out
