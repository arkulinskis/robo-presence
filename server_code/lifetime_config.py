"""What lifetime access means in THIS app (Lifetime.py is the same in every app; this file is the app's own).

    APP_NAME   shown on the offer and on the Stripe receipt
    FREE       what everyone gets (shown on the offer, so people see what they keep)
    PAID       what the one-time price unlocks (shown on the offer); keep each line short
    PRICE      the one-time price in US dollars
    CAPS       fair-use limits for lifetime buyers per month, e.g. {"scans": 20} (check with Lifetime.within_cap)
    FREE_CAPS  the same limits for free users, e.g. {"scans": 3}
Written by tools/lifetime_rollout.py from APP_MAKER/money/lifetime/plan.json; edit freely afterwards.
"""
APP_NAME = "Add a Robot"
FREE = [
    "Everything for your own robot: driving, stop, sharing, guide, simulator, code",
    "One class at a time with two teams, and lesson 1",
    "The parts list and the fleet page",
]
PAID = [
    "Twelve teams per class (24 students in teams of two or three)",
    "Five classes at a time",
    "Lessons 2, 3 and 4 with their timings and checks",
    "The marking sheet, to fill in and print",
]
PRICE = 59
CAPS = {}
FREE_CAPS = {}
