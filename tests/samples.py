"""Real share texts pasted from the group chat, with what each should parse to.

Each entry: (label, text, expected) where expected is
(game, puzzle, value, display) or None for "ignore this message".
"""

SAMPLES = [
    ("wordle normal", "Wordle 2,005 5/6\n\n🟨🟨🟨⬛⬛\n⬛🟨🟨🟨⬛\n🟩🟩⬛🟨🟨\n🟩🟩⬛🟩🟩\n🟩🟩🟩🟩🟩",
     ("wordle", 2005, 5, "5/6")),
    ("wordle archive line first",
     "Archive December 14, 2026\nWordle 2,004 5/6\n\n⬛⬛🟨🟨🟨\n🟨🟨🟨⬛🟨\n🟨🟨🟨🟨⬛\n🟨🟨🟨⬛⬛\n🟩🟩🟩🟩🟩",
     ("wordle", 2004, 5, "5/6")),
    ("wordle light squares", "Wordle 2,003 6/6\n\n🟨⬜⬜⬜⬜\n🟨⬜🟨⬜🟨\n⬜🟨🟨🟨🟨\n⬜🟨🟨🟨🟨\n🟩🟩🟨🟩⬜\n🟩🟩🟩🟩🟩",
     ("wordle", 2003, 6, "6/6")),
    ("wordle fail", "Wordle 2,001 X/6\n\n⬛⬛⬛🟨⬛\n⬛⬛🟨🟩⬛\n⬛🟩⬛🟩⬛\n🟨🟩🟩⬛⬛\n⬛🟩🟩🟩🟩\n⬛🟩🟩🟩🟩",
     ("wordle", 2001, 7, "X/6")),
    ("wordle 6/6", "Wordle 2,000 6/6\n\n⬛⬛⬛⬛⬛\n⬛⬛⬛⬛⬛\n🟩🟩⬛⬛⬛\n🟩🟩⬛⬛🟩\n🟩🟩⬛⬛🟩\n🟩🟩🟩🟩🟩",
     ("wordle", 2000, 6, "6/6")),
    ("wordle hard mode, no comma", "Wordle 2004 4/6*\n\n⬛⬛🟨⬛⬛\n🟩🟩🟩🟩🟩",
     ("wordle", 2004, 4, "4/6")),

    ("plain with chatter on header line",
     "Plain #58 ✈️ 4,696 m that one mid answer cooked me\n🟩🟧🟩🟥🟩🟧🎯\nTop 10% today\nCan you beat me? 👇",
     ("plain", 58, 4696, "4,696 m")),
    ("plain", "Plain #58 ✈️ 4,945 m\n🟨🟥🟩🟨🟩🟥🎯\nTop 7% today\nCan you beat me? 👇",
     ("plain", 58, 4945, "4,945 m")),
    ("plain with link in same message",
     "Plain #58 ✈️ 5,102 m\n🟩🟥🟩🟨🟧🟨🎯\nTop 6% today\nCan you beat me? 👇\nhttps://jetish.com/c/WCW7DT",
     ("plain", 58, 5102, "5,102 m")),
    ("plain without variation selector", "Plain #59 ✈ 3,210 m\n🟩🟥🎯",
     ("plain", 59, 3210, "3,210 m")),

    ("krillion", "Krillion #152 🦐\n390\n\n🦑🦑🦑🐟🦑🦑🦑", ("krillion", 152, 390, "390")),
    ("krillion lanterns", "Krillion #152 🦐\n440\n\n🏮🐟🦑🏮🦑🦑🦑", ("krillion", 152, 440, "440")),
    ("krillion with trailing chatter", "Krillion #148 🦐\n495\n\n🏮🏮🏮🦑🦑🦑🦑\nLFG", ("krillion", 148, 495, "495")),
    ("krillion over 700 is rejected", "Krillion #153 🦐\n7000\n\n🦑", None),

    ("geodle 5/7", "geodle.me 1659 5/7\n🟥🔽🟩🟥🔼🔽\n🟥🔽🟩🟩🔼🔽\n🟥🔽🟩🟩🔼🔼\n🟩🔽🟩🟥🔼🟩\n🟩🟩🟩🟩🟩🟩\n\nhttps://geodle.me",
     ("geodle", 1659, 5, "5/7")),
    ("geodle 6/7", "geodle.me 1656 6/7\n🟥🔽🟩🟥🔼🔽\n🟩🔽🟩🟩🔼🔽\n🟩🔼🟩🟩🟩🔽\n🟩🔽🟩🟩🟩🔽\n🟩🔽🟩🟩🔼🔽\n🟩🟩🟩🟩🟩🟩\n\nhttps://geodle.me",
     ("geodle", 1656, 6, "6/7")),
    ("geodle with chatter after link", "geodle.me 1656 5/7\n🟥🔽🟩🟩🔼🔽\n🟥🔽🟩🟩🔼🔽\n🟥🔽🟩🟥🟩🔽\n🟩🔽🟩🟩🟩🔽\n🟩🟩🟩🟩🟩🟩\n\nhttps://geodle.me\nlets go",
     ("geodle", 1656, 5, "5/7")),
    ("geodle solved on 7th", "geodle.me 1656 7/7\n🟥🔽🟩🟩🔼🔽\n🟥🔽🟩🟩🔼🔽\n🟥🔽🟩🟩🟩🔽\n🟩🔽🟩🟩🔼🔽\n🟩🔼🟩🟩🟩🔼\n🟩🔼🟩🟩🟩🔽\n🟩🟩🟩🟩🟩🟩\n\nhttps://geodle.me",
     ("geodle", 1656, 7, "7/7")),
    ("geodle fail shows as 7/7 with a non-green last row",
     "geodle.me 1680 7/7\n🟥🔽🟩🟥🟩🔽\n🟥🔽🟩🟥🟩🔽\n🟥🔽🟥🟩🔼🔽\n🟥🔽🟩🟩🟩🔽\n🟥🔽🟩🟩🔼🔽\n🟩🔽🟩🟩🟩🟩\n🟩🔽🟩🟩🟩🔽\n\nhttps://geodle.me",
     ("geodle", 1680, 8, "X/7")),

    ("erstwhile", "Erstwhile #49\n💼 Hedge Fund Manager\n$10k → $30k (+204%)\n🟩🟩🟩🟩🟩\nhttps://erstwhile.io",
     ("erstwhile", 49, 204.0, "$10k → $30k (+204%)")),
    ("erstwhile loss", "Erstwhile #50\n🧾 Intern\n$10k → $7.2k (-28%)\n🟥🟥🟩🟥🟥",
     ("erstwhile", 50, -28.0, "$10k → $7.2k (-28%)")),

    ("link only", "https://jetish.com/c/FUQRW5", None),
    ("junk", "who's down for tacos tonight", None),
    ("wordle mentioned in passing", "did anyone do wordle today? 5/6 for me", None),
    ("tapback quoting a share", 'Loved “Wordle 2,005 5/6\n\n🟩🟩🟩🟩🟩”', None),
    ("emphasized tapback", 'Emphasized "Plain #58 ✈️ 4,945 m"', None),
]
