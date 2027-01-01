"""The words of the arena announcers. After changing a line run: python make_arena.py
It writes lines.json and LINES.md here, and src/audio/ArenaLines.ts for the game. Two voices say the same words.
"""
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, '..', '..', '..', '..')
VOICES = {
    'titan': 'A huge, ancient fighting-pit master. Very deep, slow chest voice, gravel at the edges, every consonant like a door closing. No accent from anywhere real. Never shouts: he is louder than you by being lower.',
    'siren': 'The machine that runs the arena, and enjoys it. A cold, low, precise woman, perfectly even, with a smile you only hear on the last word. No accent from anywhere real. Never shouts.',
}
S, M, L = 2.0, 3.4, 5.0          # longest the spoken words may last, in seconds, before the echo is added

# cue: (group, when it plays, how to say it, longest, lines)
CUES = {
    'firstBlood': ('Kills', 'The first kill of a match', 'Slow, tasting the words', M, ['First blood.', 'The floor is red. Begin.']),
    'double': ('Kills', 'Two kills quickly', 'Flat and heavy, two equal beats', S, ['Double kill.', 'Two.']),
    'triple': ('Kills', 'Three kills quickly', 'One step lower than double', S, ['Triple kill.', 'Three. Do not stop.']),
    'multi': ('Kills', 'Four or more kills quickly', 'The biggest line of all: long vowels', M, ['Slaughter!', 'Street cleaner!', 'Total ruin!']),
    'streak': ('Kills', 'Five kills without falling', 'Growing respect', M, ['Five down. Still standing.', 'Blood in the water.']),
    'untouched': ('Kills', 'Eight kills without falling', 'Low awe', M, ['Eight. Nothing touches you.', 'Untouchable.']),
    'legend': ('Kills', 'Twelve kills without falling', 'Full weight, as if carved in stone', M, ['Twelve. Kneel before this one.', 'A legend is born.']),
    'ended': ('Kills', 'A long run is stopped', 'A verdict', M, ['Your reign is over.', 'Even legends fall.']),
    'headshot': ('Kills', 'A kill by a hit on the head', 'One hard blow', S, ['Headshot.', 'Head. Gone.']),
    'longshot': ('Kills', 'A kill from more than 60 m', 'Slow, impressed', S, ['Long shot.', 'Death from afar.']),
    'melee': ('Kills', 'A kill hand to hand', 'Close, almost a whisper', S, ['Face to face.', 'By hand.']),
    'grenade': ('Kills', 'A kill with a grenade', 'Dry', S, ['Delivered.', 'Torn apart.']),
    'wrecked': ('Kills', 'A kill by an exploding vehicle', 'Dry', S, ['Scrap metal.', 'Wreckage.']),
    'doubleBlast': ('Kills', 'Two or more fall to one blast', 'Each word alone', M, ['One blast. Two graves.']),
    'aerial': ('Kills', 'A kill in mid-air', 'Rising, then landing on the last word', S, ['Air strike.', 'Death from the wires.']),
    'time': ('Kills', 'A kill in bullet time', 'Slower than everything else', M, ['Time obeys you.', 'Too slow.']),
    'focusStreak': ('Kills', 'Several kills in bullet time', 'Slower than everything else', M, ['Time kneels.']),
    'demolition': ('Kills', 'A kill through cover', 'A short cold laugh before it, if the voice can', S, ['No cover.', 'Walls mean nothing.']),
    'lastBullet': ('Kills', 'A kill with the last round in the magazine', 'A pause in the middle', M, ['Last round. Last breath.']),
    'revenge': ('Kills', 'You drop the one who dropped you', 'Satisfied', S, ['Revenge.', 'Debt paid.']),
    'fell': ('Kills', 'Somebody drops out of the treetops', 'Falling in pitch', S, ['Gravity wins.']),
    'teamWipe': ('Kills', 'A whole team is down at once', 'Full weight', M, ['All of them. Dead.', 'Annihilated.']),
    'savedMate': ('Kills', 'You save a teammate', 'Grudging', M, ['Saved. Once.']),

    'sharks': ('Events', 'A shark tank breaks and the sharks are out', 'Delighted, slow', M, ['Sharks. Feed them.']),
    'tankBurst': ('Events', 'An aquarium bursts', 'Flat fact', S, ['The sea is free.']),
    'buildingDown': ('Events', 'You bring a building down', 'Full weight', M, ['It falls. All of it.']),
    'swim': ('Events', 'You are pulled out of the water', 'Disappointed', M, ['The water does not want you.']),

    'matchStart': ('Match', 'A survival run starts', 'A gate opening', M, ['Enter the city.', 'Hooks ready. Survive.']),
    'dmStart': ('Match', 'A deathmatch starts', 'A gate opening', M, ['Deathmatch. Trust no one.', 'Eight enter. Fight.']),
    'tdmStart': ('Match', 'A team deathmatch starts', 'A gate opening', M, ['Team deathmatch. Eagles. Crocs. Fight.', 'Two teams. One street. Begin.']),
    'demoAttack': ('Match', 'Your team has to bring a building down', 'An order', M, ['Bring it down.', 'Your target stands. Change that.']),
    'demoDefend': ('Match', 'Your team has to protect a building', 'An order', M, ['Defend it with your life.', 'Hold the building.']),
    'demoHalf': ('Match', 'Half the damage is done', 'Warning', M, ['It is breaking.', 'Half remains.']),
    'demoFelled': ('Match', 'The building falls', 'Full weight, long vowels', M, ['Demolished!', 'Dust to dust.']),
    'demoHeld': ('Match', 'Time runs out and it stands', 'Respect', M, ['It stands.', 'The wall holds.']),
    'leadTaken': ('Match', 'Your side takes the lead', 'Flat fact', S, ['You have the lead.', 'You lead.']),
    'leadLost': ('Match', 'Your side loses the lead', 'Cold', S, ['You have lost the lead.', 'They lead. Shameful.']),
    'tied': ('Match', 'The score is level', 'Flat fact', S, ['The score is tied.']),
    'halfway': ('Match', 'Half the kills are made', 'Flat fact', S, ['Halfway.']),
    'tenToGo': ('Match', 'Ten kills from the end', 'Warning', S, ['Ten kills remain.']),
    'comeback': ('Match', 'Your side closes a gap of ten kills', 'Surprised, against its will', M, ['They rise again.']),
    'lastMinute': ('Match', 'One minute left', 'Warning', S, ['One minute remains.', 'Sixty seconds.']),
    'tenSeconds': ('Match', 'Ten seconds left', 'Faster than the rest', S, ['Ten seconds.']),
    'suddenDeath': ('Match', 'The tie-break starts', 'Two beats, a long pause between them', M, ['Sudden. Death.', 'Next blood wins.']),
    'victory': ('Match', 'You win', 'Full weight', M, ['Victory.', 'You are the winner.', 'The arena is yours.']),
    'defeat': ('Match', 'You lose', 'Without pity', M, ['Defeat.', 'You have lost.', 'The arena forgets you.']),
    'over': ('Match', 'The run or a draw ends', 'Final', S, ['It is over.', 'Time.']),
    'nextMatch': ('Match', 'The next stage is being picked', 'Patient', M, ['Another arena awaits.', 'Next arena.']),
    'comeOn': ('Match', 'Nobody has scored for 40 seconds', 'Bored', M, ['I am waiting.', 'Fight. Or be forgotten.']),

    'waveStart': ('Survival', 'A new wave comes', 'Warning', M, ['More are coming.', 'The next wave. Stand.']),
    'waveClear': ('Survival', 'A wave is beaten', 'Flat fact', S, ['Wave destroyed.', 'Silence. For now.']),
    'low': ('Survival', 'Your health is low', 'Close, quiet', S, ['You are dying.', 'Find cover.']),
    'died': ('Survival', 'You fall', 'Without pity', S, ['You are dead.', 'Pathetic.', 'Get up.']),
    'marksman': ('Survival', 'A marksman aims from a roof', 'Warning', M, ['Sniper on the roof.']),

    'typhoon': ('Weather', 'The storm starts', 'Pleased', M, ['The storm is here.', 'Typhoon. Hold on.']),
    'flood': ('Weather', 'The streets fill with water', 'Pleased', S, ['The water rises.']),
    'brownout': ('Weather', 'The power fails', 'Pleased', M, ['Lights out.', 'Darkness.']),
    'powerBack': ('Weather', 'The lights return', 'Flat fact', S, ['Power restored.']),
    'stormOver': ('Weather', 'The storm ends', 'Flat fact', M, ['The storm has passed. You have not.']),

    **{f'stage_{k}': ('Stages', 'The stage appears', 'The name last, alone and heavy', L, [t]) for k, t in {
        'intramuros': 'Old walls. Fresh graves. Intramuros.', 'binondo': 'Lanterns and blood. Binondo.', 'divisoria': 'Everything has a price. Divisoria.', 'vigan': 'Stones that remember. Vigan.',
        'terraces': 'Steps to the sky. The rice terraces.', 'palawan': 'Paradise. Lost. Palawan.', 'laot': 'Deep water. Thin planks. The stilt village.', 'abo': 'The mountain burns. Abo.',
        'mall_of_asia': 'By the bay, they fall. Mall of Asia.', 'megamall': 'No refunds. Megamall.', 'glorietta': 'No way out. Glorietta.', 'ali_mall': 'Step into the ring. Ali Mall.',
        'treetops': 'Do not look down. The treetops.', 'bgc': 'Glass breaks. B. G. C.', 'manila_zoo': 'The cages are open. Manila Zoo.', 'ocean_park': 'Breathe while you can. Ocean Park.',
    }.items()},
}


def snake(c):
    return re.sub(r'([A-Z])', lambda m: '_' + m[1].lower(), c)


if __name__ == '__main__':
    out = [dict(id=f'{cue}_{i}', file=f'{snake(cue)}_{i + 1}.ogg', cue=cue, group=g, when=when, how=how, most_seconds=most, text=t)
           for cue, (g, when, how, most, lines) in CUES.items() for i, t in enumerate(lines)]
    assert len({q['file'] for q in out}) == len(out)
    json.dump(out, open(os.path.join(HERE, 'lines.json'), 'w'), indent=1)
    md = [f'# The arena announcers\' lines\n\n{len(out)} lines, said by each of the two voices. `lines.json` holds the same list. Change `make_arena.py`, not this file.\n']
    for g in dict.fromkeys(q['group'] for q in out):
        md.append(f'\n## {g}\n\n| Id | When it plays | Line | How to say it | At most |\n| --- | --- | --- | --- | --- |\n')
        md += [f'| `{q["id"]}` | {q["when"]} | {q["text"]} | {q["how"]} | {q["most_seconds"]} s |\n' for q in out if q['group'] == g]
    open(os.path.join(HERE, 'LINES.md'), 'w').write(''.join(md))
    ts = ['/** Made by blender-kit/handoff/voices/arena/make_arena.py: change the words there. A line is only used once it has been recorded. */\n', 'export const ARENA_LINES: Readonly<Record<string, readonly string[]>> = {\n']
    ts += [f'  {cue}: [{", ".join(chr(39) + t + chr(39) for t in lines)}],\n' for cue, (*_, lines) in CUES.items()]
    open(os.path.join(ROOT, 'src', 'audio', 'ArenaLines.ts'), 'w').write(''.join(ts) + '};\n')
    print(len(out), 'lines')
