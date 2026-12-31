"""The announcer's new lines. Run it after changing a line: python make_lines.py writes lines.json and LINES.md.

Numbers go on from the recordings the game already has, so nothing is replaced.
"""
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
CLIPS = os.path.join(HERE, '..', '..', '..', 'public', 'audio', 'announcer')
S, M, L = 2.2, 3.6, 6.0          # longest a line may last, in seconds: calls during a fight, normal calls, stage names

# cue: (group, when it plays, how to say it, longest, lines)
CUES = {
    'stage_treetops': ('Stage names', 'The stage appears', 'Hushed awe, then a grin on the last word', L, ['Thirty metres up, and nothing but rope. The treetops!', 'Do not look down. Tonight we fight in the giants!']),
    'stage_mall_of_asia': ('Stage names', 'The stage appears', 'Big and sunny, arms wide', L, ['Sunset on the bay, trouble on the boardwalk. Mall of Asia!', 'Grab a hook, skip the queue. We are by the bay!']),
    'stage_megamall': ('Stage names', 'The stage appears', 'Shop loudspeaker turned ring announcer', L, ['Three floors, one ice rink, zero refunds. Megamall!', 'Attention, shoppers! The rink is open, and so is the season!']),
    'stage_glorietta': ('Stage names', 'The stage appears', 'Smooth and sly', L, ['Easy to walk in, hard to find the way out. Glorietta!', 'All walks lead to the middle. Good luck in Glorietta!']),
    'stage_ali_mall': ('Stage names', 'The stage appears', 'Old boxing ring announcer, long vowels', L, ['In this corner, a spiral ramp. In the other, you! Ali Mall!', 'Round one, straight from the seventies. Ali Mall!']),
    'stage_bgc': ('Stage names', 'The stage appears', 'Crisp and fast, a little posh', L, ['Glass towers, clean streets. Not for long. B, G, C!', 'High street, higher hooks. Welcome to the Global City!']),
    'stage_manila_zoo': ('Stage names', 'The stage appears', 'Nature film whisper that bursts into a shout', L, ['The animals are out. The wild ones just walked in. Manila Zoo!', 'Mind the lagoon, mind the lions\' rocks. The zoo is open!']),
    'stage_ocean_park': ('Stage names', 'The stage appears', 'Low and mysterious', L, ['Blue light, thick glass, no way up. Ocean Park!', 'Deep breath, everyone. We are going under. Ocean Park!']),
    'stage_intramuros': ('Stage names', 'The stage appears', 'Proud, like opening a gate', L, ['Four hundred years of walls, and they still will not save you. Intramuros!']),
    'stage_binondo': ('Stage names', 'The stage appears', 'Festive, quick', L, ['Under the red gate, over the canal. Binondo!']),
    'stage_divisoria': ('Stage names', 'The stage appears', 'Market barker', L, ['Everything must go! Including you. Divisoria!']),
    'stage_vigan': ('Stage names', 'The stage appears', 'Elegant, with a wink', L, ['Mind the old stones. They have seen worse. Vigan!']),
    'stage_abo': ('Stage names', 'The stage appears', 'Ominous', L, ['The mountain is awake, and so are they. Abo!']),
    'stage_laot': ('Stage names', 'The stage appears', 'Salty and loud, over wind', L, ['One wrong step and you swim. The stilt village!']),
    'stage_palawan': ('Stage names', 'The stage appears', 'Holiday advert that turns', L, ['Paradise has cliffs, and the cliffs have snipers. Palawan!']),
    'stage_terraces': ('Stage names', 'The stage appears', 'Breathless, thin mountain air', L, ['Steps cut by hand, two thousand years old. Watch your own!']),

    'headshot': ('New calls', 'A kill by a hit on the head', 'Sharp, one breath, first word loudest', S, ['Headshot!', 'Right between the eyes!', 'Clean off the top!']),
    'longshot': ('New calls', 'A kill from more than 60 m', 'Disbelief that rises', M, ['From across the map! Did you see that?', 'Long distance call, and it connects!']),
    'melee': ('New calls', 'A kill hand to hand', 'Wince, then laugh', S, ['Up close and personal!', 'No bullets needed!']),
    'grenade': ('New calls', 'A kill with a grenade', 'Roar over a blast', S, ['Special delivery!', 'Boom! Right in the lap!']),
    'wrecked': ('New calls', 'A kill by an exploding vehicle', 'Roar, then a chuckle', M, ['That was somebody\'s ride home!', 'The whole street felt that one!']),
    'doubleBlast': ('New calls', 'Two or more fall to one blast', 'Louder on every word', M, ['One blast, two bodies!', 'Buy one, get one free!']),
    'fell': ('New calls', 'Somebody drops out of the treetops', 'Voice follows them down, then a thud of a pause', M, ['And it is a long way down!', 'Somebody forgot the rope!']),
    'lastBullet': ('New calls', 'A kill with the last round in the magazine', 'Held breath, then release', M, ['With the very last bullet!', 'Empty gun, full score!']),
    'revenge': ('New calls', 'You drop the one who dropped you', 'Wicked grin', S, ['Payback!', 'And that is revenge, served hot!']),
    'comeback': ('New calls', 'Your side closes a gap of ten kills', 'Growing belief', M, ['Do not call it over! They are coming back!', 'Would you believe it? A comeback!']),
    'halfway': ('New calls', 'Half the kills are made', 'Businesslike, keen', M, ['Halfway there, and nobody is slowing down!', 'Half time on the scoreboard. No break for you!']),
    'tenSeconds': ('New calls', 'Ten seconds left', 'Fast, urgent', S, ['Ten seconds!', 'Ten on the clock! Do something!']),
    'untouched': ('New calls', 'Eight kills without falling', 'Awe, slower than usual', M, ['Eight, and not a scratch! Who is this?', 'Somebody stop this fighter! Anybody!']),
    'legend': ('New calls', 'Twelve kills without falling', 'Full voice, longest vowels of all', M, ['Twelve in a row! That is a legend!']),
    'ended': ('New calls', 'A long run is stopped', 'Groan from the crowd\'s side', M, ['The run is over! What a way to go!', 'Stopped at last!']),
    'comeOn': ('New calls', 'Nobody has scored for 40 seconds', 'Teasing', M, ['I can hear crickets. Somebody shoot somebody!', 'Lovely view. Now fight!']),
    'nextMatch': ('New calls', 'The next stage is being picked', 'Winding down, then winking', M, ['New stage coming up. Check your ropes!', 'Same fighters, new address. Stay close!']),

    'firstBlood': ('More takes', 'The first kill of a match', 'Explodes', M, ['First blood! And we have barely started!', 'There it is! First blood of the night!']),
    'double': ('More takes', 'Two kills quickly', 'Punchy', S, ['Two for two!', 'Double! That was quick!', 'And another one!']),
    'triple': ('More takes', 'Three kills quickly', 'Punchy, higher than double', M, ['Three! Three! Three!', 'Triple kill! Somebody count them!']),
    'multi': ('More takes', 'Four or more kills quickly', 'Almost losing the voice', M, ['Oh, this is just unfair now!', 'They are dropping like mangoes!', 'Clear the street! They cannot be stopped!']),
    'aerial': ('More takes', 'A kill in mid-air', 'Sweeping up', M, ['From the sky! Straight from the sky!', 'Feet off the ground, finger on the trigger!']),
    'time': ('More takes', 'A kill in bullet time', 'Slow start, fast end', M, ['Slow hands? Never. Slow world!', 'Blink, and it is already over!']),
    'demolition': ('More takes', 'A kill through cover', 'Laughing', M, ['That wall was load-bearing!', 'Hide behind something thicker next time!']),
    'streak': ('More takes', 'Five kills without falling', 'Building', M, ['Five straight! Who wants to be number six?', 'On fire, and nobody has any water!']),
    'waveStart': ('More takes', 'A new wave comes', 'Warning', M, ['Company! And they did not bring food!', 'Reload now. You will thank me.']),
    'waveClear': ('More takes', 'A wave is beaten', 'Breath out', M, ['Quiet. I do not trust it. Reload!', 'Not one left standing!']),
    'low': ('More takes', 'Your health is low', 'Real worry, close to the microphone', M, ['You are leaking! Get behind something!', 'One more hit and it is lights out!']),
    'died': ('More takes', 'You fall', 'Sympathy with a smile', M, ['Ooh, that had to hurt!', 'Dust off. You are not done yet!']),
    'leadTaken': ('More takes', 'Your side takes the lead', 'Bright', M, ['Top of the board! Hold on to it!']),
    'leadLost': ('More takes', 'Your side loses the lead', 'Pushing', M, ['Second place is just the first to lose! Move!']),
    'lastMinute': ('More takes', 'One minute left', 'Urgent', M, ['One minute! Empty those magazines!']),
    'suddenDeath': ('More takes', 'The tie-break starts', 'Low and slow, a pause in the middle', M, ['Next one down, loses everything!']),
    'victory': ('More takes', 'You win', 'Full stadium', M, ['Winner, winner! Somebody hang a banner!', 'They came, they swung, they conquered!']),
    'defeat': ('More takes', 'You lose', 'Warm', M, ['So close! Same time tomorrow?', 'Not your night. But what a show!']),
}
SNAKE = lambda c: re.sub(r'([A-Z])', lambda m: '_' + m[1].lower(), c)

if __name__ == '__main__':
    had = json.load(open(os.path.join(CLIPS, 'manifest.json')))
    out = []
    for cue, (group, when, how, most, lines) in CUES.items():
        n = sum(1 for k in had if re.fullmatch(re.escape(cue) + r'_\d+', k))
        for i, t in enumerate(lines):
            out.append(dict(id=f'{cue}_{n + i}', file=f'announcer_{SNAKE(cue)}_{n + i + 1}.ogg', cue=cue, group=group, when=when, how=how, most_seconds=most, text=t))
    assert len({q['id'] for q in out}) == len({q['file'] for q in out}) == len(out)
    assert not {q['id'] for q in out} & set(had)
    json.dump(out, open(os.path.join(HERE, 'lines.json'), 'w'), indent=1)
    md = f'# The announcer\'s new lines\n\n{len(out)} lines. `lines.json` holds the same list for scripts. Change `make_lines.py`, not this file.\n'
    for g in dict.fromkeys(q['group'] for q in out):
        md += f'\n## {g}\n\n| File | When it plays | Line | How to say it | At most |\n| --- | --- | --- | --- | --- |\n'
        md += ''.join(f"| `{q['file']}` | {q['when']} | {q['text']} | {q['how']} | {q['most_seconds']} s |\n" for q in out if q['group'] == g)
    open(os.path.join(HERE, 'LINES.md'), 'w').write(md)
    print(len(out), 'lines')
