"""What Gemini still has to record. After changing anything run: python make_pack.py
It reads the words from the game itself, leaves out what has been recorded since, and writes voices.json, sounds.json and LISTS.md.
"""
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, '..', '..', '..')
AUDIO = os.path.join(ROOT, 'public', 'audio')
STYLE = 'Realistic modern shooter sound design. Dry and close unless stated, no music, no voices, no reverb tail beyond what is described. 48 kHz, 24-bit WAV, mono for one-shots, stereo for loops. No silence before the sound starts. Peak at -3 dBFS.'

# Which Voicebox profile speaks. The ids and folders keep the names the game knows.
PROFILE = {'stadium': 'Main Announcer', 'titan': 'Fighting Announcer', 'siren': 'Main Announcer', 'A': 'SABIT Stalker', 'B': 'Dwarf Voice'}

# cue: (when it plays, how to say it, longest in seconds)
STADIUM = {
    'stage_ali_mall': ('The Ali Mall stage appears', 'Old boxing ring announcer, long vowels', 6.0),
    'sharks': ('A shark tank breaks and the sharks are out', 'Real alarm that turns into delight', 4.0),
    'tankBurst': ('An aquarium bursts near you', 'Shouted over rushing water', 4.0),
    'buildingDown': ('You bring a building down', 'Full roar', 4.0),
    'swim': ('You are pulled out of the water', 'Amused, shaking his head', 4.0),
}
ENEMY = ('An enemy shouts at you over the radio', 'Rough and fast, out of breath, in the middle of a fight', 3.5)
AGAIN = {'multi_0': 'The long vowel was swallowed', 'died_1': 'Heard as "Has started"', 'demoHeld_1': 'Heard as "The war hates"', 'victory_0': 'The middle of the word was lost'}

# key: (group, seconds, loop, takes, when it plays, prompt)
SOUNDS = {
    'tank_burst_large': ('Aquarium', 6.0, False, 2, 'A tank the size of a house breaks', 'A public aquarium tank of 1000 cubic metres bursting, heard from about 12 m inside a hall. At 0 s one thick, deep acrylic crack like a cannon. Until 0.8 s heavy shards break and fall. From 0.3 s a huge wall of water roars out, deepest at 1.5 s, hits walls and floor, then thins into a rushing, sucking drain until the end. No voices.'),
    'tank_burst_small': ('Aquarium', 2.5, False, 3, 'A small tank breaks', 'A wall aquarium of two cubic metres bursting, from 6 m. At 0 s a sharp glass crack, shards raining on tile until 0.6 s, and one heavy slap of water on the floor at 0.3 s that spreads and runs off.'),
    'tank_leak': ('Aquarium', 0.9, False, 4, 'A bullet makes a hole in a tank', 'One bullet through thick aquarium glass. At 0 s a hard tick with a tiny crunch, then a thin jet of water hissing out under pressure, steady until it fades at the end.'),
    'water_drip': ('Aquarium', 0.5, False, 6, 'The jet from a leak lands on the floor', 'A short splatter of a thin water jet hitting a wet tile floor: a few quick patters and one rounder drop.'),
    'shark_snap': ('Aquarium', 0.7, False, 3, 'A shark bites and misses', 'A great white shark lunging in knee-deep water and snapping at nothing. At 0 s a heavy push of water, at 0.25 s the jaws clap shut with a dull, wooden knock, then water falls back. No growl: sharks have no voice.'),
    'shark_bite': ('Aquarium', 1.1, False, 3, 'A shark catches somebody', 'A great white shark catching a fighter in armor in shallow water. At 0 s a violent thrash of water, at 0.15 s jaws close on cloth and hard plates with a deep crunch and two cracks, then one shake and a heavy splash. No scream, no growl.'),
    'animal_tiger': ('Zoo', 2.2, False, 3, 'A tiger calls', 'One adult tiger, 15 m away in the open: a low rasping moan that opens into a short roar and ends in a breath. Natural, no echo effect.'),
    'animal_lion': ('Zoo', 2.6, False, 3, 'A lion calls', 'One male lion, 15 m away in the open: one full chesty roar, then two shorter grunts that die away.'),
    'animal_zebra': ('Zoo', 1.4, False, 3, 'A zebra calls', 'One plains zebra, 12 m away: its high, barking, two-tone bray, three or four quick calls with an audible breath in between.'),
    'animal_deer': ('Zoo', 0.7, False, 3, 'A deer takes fright', 'One small spotted deer, 12 m away: a single sharp alarm bark with a whistle in it, and one hoof stamp.'),
    'animal_capybara': ('Zoo', 0.9, False, 3, 'A capybara calls', 'One capybara, 8 m away: a few soft purring clicks and a short high whistle, then a low cough-like bark.'),
    'animal_macaque': ('Zoo', 1.2, False, 4, 'Macaques quarrel', 'Two or three long-tailed macaques, 10 m away: short angry chatter, one shrill screech, a bark.'),
    'animal_ostrich': ('Zoo', 1.6, False, 2, 'An ostrich booms', 'One male ostrich, 12 m away: its deep boom from the throat, two short notes and a long one, almost like a distant lion.'),
    'animal_peacock': ('Zoo', 1.5, False, 3, 'A peacock calls', 'One peacock, 20 m away in the open: its loud rising and falling cry, twice, piercing.'),
    'animal_crocodile': ('Zoo', 1.5, False, 2, 'A crocodile hisses', 'One large saltwater crocodile, 8 m away: a long low hiss that grows into a rattling growl, then jaws clap once and water laps.'),
    'fountain_loop': ('Zoo', 12.0, True, 1, 'Beside a fountain', 'Close beside a round stone park fountain three metres high: steady falling water with a soft splash in the basin, a few heavier drops. Even from start to end. Seamless loop.'),
    'fire_crackle': ('Fire and blood', 0.7, False, 8, 'A fire burns near you, played again and again', 'A short piece of a burning wood and fabric fire, from 3 m: two to five dry pops over a soft breath of flame. Starts and ends softly enough to be laid over another take.'),
    'gore_splat': ('Fire and blood', 0.35, False, 6, 'Something wet hits a wall or the floor', 'A wet handful of raw meat slapped on concrete: one dull, soft smack, a tiny squelch, two or three drops after it. No voice, no bone.'),
    'impact_wood': ('Bullets and steps', 0.35, False, 5, 'A bullet hits or leaves wood', 'Single rifle bullet going through a wooden crate board, from 4 m: a hard dry knock with a splintering crack, two small chips falling.'),
    'impact_concrete': ('Bullets and steps', 0.3, False, 5, 'A bullet hits concrete', 'Single rifle bullet hitting a concrete wall, from 4 m: a hard spat with a puff of grit, a few crumbs falling.'),
    'impact_metal': ('Bullets and steps', 0.4, False, 5, 'A bullet hits or leaves metal', 'Single rifle bullet punching through sheet steel such as a car door, from 4 m: a short flat bang with a tinny ring that stops quickly. No ricochet whine.'),
    'impact_glass': ('Bullets and steps', 0.4, False, 5, 'A bullet goes through a shop window that stays standing', 'Single rifle bullet through thick laminated shop glass, from 4 m: a sharp tick, a short crunch of cracks spreading, a few crumbs of glass falling.'),
    'step_wood': ('Bullets and steps', 0.3, False, 6, 'A step on planks', 'Combat boot running on a hollow plank walkway: a dull knock with a faint creak and a little grit.'),
    'step_metal': ('Bullets and steps', 0.25, False, 6, 'A step on steel', 'Combat boot running on a steel grating: a short hollow ring under a rubber thud.'),
    'loot_armor_release': ('Loot', 0.35, False, 3, 'A falling fighter loses an armor plate', 'An armor plate torn out of a vest by an impact. Hook-and-loop tape ripping for 0.12 s, a strap popping free, then a low short whoosh as the plate leaves.'),
    'loot_grenades_release': ('Loot', 0.4, False, 3, 'A falling fighter loses grenades', 'A grenade pouch bursting open on a falling body. Two press studs popping 40 ms apart, stiff nylon flapping, three metal objects knocking together once as they come free.'),
    'loot_ammo_release': ('Loot', 0.35, False, 3, 'A falling fighter loses ammunition', 'A loaded ammunition can torn off a belt. A metal clip pinging open, a web strap sliding through a ring, cartridges shifting inside the can.'),
}
PLACES = {
    'binondo': ('Binondo', 'Narrow Chinatown street in light rain at night. Drips from awnings onto canvas, a small canal slapping its walls, neon buzz near 120 Hz, a metal shutter rattling far off.'),
    'divisoria': ('Divisoria', 'Large covered night market, emptied in a hurry. Loose tarps flapping, a generator humming near 100 Hz, a grill still sizzling, hangers ticking on a rail.'),
    'vigan': ('Vigan', 'Hot, still colonial street at noon. Cicadas far away, a wooden shutter creaking, dry leaves scraping across cobbles, one distant rooster.'),
    'terraces': ('The rice terraces', 'Mountain rice terraces in morning mist. Water trickling from level to level, frogs, a few birds with a long natural echo across the valley, soft wind in grass.'),
    'palawan': ('Palawan', 'Sheltered limestone lagoon. Small waves on coral sand, water knocking in rock hollows, palms rustling, swiftlets chirping high on the cliff.'),
    'laot': ('The stilt village', 'Stilt village above the sea. Swell washing round wooden posts, planks creaking slowly, sails flapping, boats knocking together, a few gulls.'),
    'abo': ('Abo', 'Town under a restless volcano. Very low rumble near 30 Hz that comes and goes, fine ash hissing on tin roofs, muffled air, a loose sheet of metal tapping.'),
    'treetops': ('The treetops', 'High in the crown of a giant rainforest tree, 26 m up. Wind moving through large leaves, rope and timber creaking, insects, a hornbill calling far off now and then.'),
    'mall': ('Megamall, Glorietta and Ali Mall', 'Inside a very large shopping mall that has just been emptied. Broad hum of air conditioning, an escalator still running with a soft tick, a shop shutter knocking once, high empty echo. No people, no music.'),
    'mall_of_asia': ('Mall of Asia', 'Open-air seaside promenade beside a large mall in the evening. Small waves against a stone sea wall, warm wind, palm leaves, a halyard ticking on a pole, a slow creak of a big wheel far off. No people, no music.'),
    'bgc': ('BGC', 'Modern business district between glass towers, emptied of people. Wind whistling softly round high corners, hum of roof fans, a pedestrian signal ticking, traffic very far away.'),
    'manila_zoo': ('Manila Zoo', 'Old city zoo full of trees at midday. Cicadas, many small birds, a lagoon lapping, leaves in light wind, city traffic faint behind the wall. No roars and no peacocks: those are separate sounds.'),
    'ocean_park': ('Ocean Park', 'Inside a dark public aquarium without visitors. Deep hum of pumps near 60 Hz, water circulating behind thick glass, slow bubbles, a cool hollow echo.'),
}
for k, (name, prompt) in PLACES.items():
    SOUNDS[f'amb_{k}'] = ('Places', 30.0, True, 1, f'All the time in {name}', prompt + ' No words, no music, no single loud event that would give the loop away. Even from start to end. Seamless loop.')


def snake(c):
    return re.sub(r'([A-Z])', lambda m: '_' + m[1].lower(), c)


def words(src, table, cue):
    block = src[src.index(f'const {table} = '):]
    line = re.search(r'^  ' + cue + r': \[(.*?)\],?$', block, re.M | re.S)[1]
    return [a.replace("\\'", "'") for a in re.findall(r"'((?:[^'\\]|\\.)*)'", line)]


def load(*p):
    return json.load(open(os.path.join(*p), encoding='utf8'))


def voices():
    src = open(os.path.join(ROOT, 'src', 'audio', 'CommentatorSystem.ts'), encoding='utf8').read()
    out = []
    have = load(AUDIO, 'announcer', 'manifest.json')
    for cue, (when, how, most) in STADIUM.items():
        for i, t in enumerate(words(src, 'LINES', cue)):
            if f'{cue}_{i}' not in have:
                n = 3 if cue == 'stage_ali_mall' else i + 1          # 1 and 2 are older lines
                out.append(dict(id=f'stadium/{cue}_{i}', voice=PROFILE['stadium'], folder='announcer', file=f'announcer_{snake(cue)}_{n}.ogg', when=when, how=how, most_seconds=most, text=t))
    have = load(AUDIO, 'taunts', 'manifest.json')
    for i, t in enumerate(words(src, 'ENEMY_TAUNTS', 'taunt')):
        if f'enemy_taunt_{i}' not in have:
            out.append(dict(id=f'enemy/enemy_taunt_{i}', voice=PROFILE['AB'[i % 2]], folder='taunts', file=f'taunt_enemy_taunt_{i + 1}.ogg', when=ENEMY[0], how=ENEMY[1], most_seconds=ENEMY[2], text=t))
    done = load(HERE, 'takes.json') if os.path.exists(os.path.join(HERE, 'takes.json')) else {}
    for who in ('titan', 'siren'):
        have = load(AUDIO, 'announcer', who, 'manifest.json')
        for q in load(HERE, '..', 'voices', 'arena', 'lines.json'):
            again = who == 'siren' and q['id'] in AGAIN and f'siren/{q["id"]}' not in done
            if q['id'] not in have or again:
                out.append(dict(id=f'{who}/{q["id"]}', voice=PROFILE[who], folder=f'announcer/{who}', file=q['file'], when=q['when'], how=q['how'] + (f'. AGAIN: {AGAIN[q["id"]]}, so speak it very clearly' if again else ''), most_seconds=q['most_seconds'], text=q['text']))
    return out


def sounds():
    have = load(AUDIO, 'sfx', 'manifest.json')
    return [dict(key=k, group=g, seconds=s, loop=loop, takes=n, when=when, prompt=p) for k, (g, s, loop, n, when, p) in SOUNDS.items() if k not in have]


if __name__ == '__main__':
    v, s = voices(), sounds()
    json.dump(v, open(os.path.join(HERE, 'voices.json'), 'w', encoding='utf8'), indent=1, ensure_ascii=False)
    json.dump(dict(style=STYLE, sounds=s), open(os.path.join(HERE, 'sounds.json'), 'w', encoding='utf8'), indent=1, ensure_ascii=False)
    md = [f'# What is still to be recorded\n\n{len(v)} spoken lines and {len(s)} sounds ({sum(q["takes"] for q in s)} files with all the takes). `voices.json` and `sounds.json` hold the same lists. Change `make_pack.py`, not this file.\n\n## Spoken lines\n']
    for who in dict.fromkeys(q['voice'] for q in v):
        md.append(f'\n### {who}\n\n| Id | When it plays | Line | How to say it | At most |\n| --- | --- | --- | --- | --- |\n')
        md += [f'| `{q["id"]}` | {q["when"]} | {q["text"]} | {q["how"]} | {q["most_seconds"]} s |\n' for q in v if q['voice'] == who]
    md.append('\n## Sounds\n\nStyle for all of them: ' + STYLE + '\n')
    for g in dict.fromkeys(q['group'] for q in s):
        md.append(f'\n### {g}\n')
        md += [f'\n**`{q["key"]}`** ({q["seconds"]:g} s, {q["takes"]} take{"s" if q["takes"] > 1 else ""}{", loop" if q["loop"] else ""}). {q["when"]}.\n\n{q["prompt"]}\n' for q in s if q['group'] == g]
    open(os.path.join(HERE, 'LISTS.md'), 'w', encoding='utf8').write(''.join(md))
    print(len(v), 'lines,', len(s), 'sounds,', sum(q['takes'] for q in s), 'sound files')
