"""What Gemini is told about the eight stages of make_more_plans.py: textures, looks, explosions and art direction. Data and text only."""
import copy
import json
import os

REUSE = ['viaduct_concrete', 'rusted_yero', 'rain_asphalt', 'eroded_mud', 'flood_water', 'jeepney_paint', 'lime_plaster', 'dark_timber', 'clay_roof_tile', 'leaf_cards']
CAMERAS = {'wide': {'at': [-44, -52, 30], 'to': [0, 4, 3], 'lens': 30}, 'street': {'at': [-16, -15, 1.7], 'to': [-15, 8, 4.5], 'lens': 24}, 'roof': {'at': [-21, -13, 9.6], 'to': [6, 4, 4], 'lens': 26}}


def tex(name, tile, height, what, colors, rough, **more):
    return dict(name=name, tile_m=tile, height_m=height, what=what, colors=colors, roughness=rough, **more)


def look(name, source, **change):
    """A time of day that borrows the sky of a finished stage. change: whole entries, or parts of them."""
    return dict(name=name, source=source, change=change)


class Stage:
    def __init__(s, line, avoid, textures, looks, blasts, art, aim, indoor=False, cameras=None):
        s.line, s.avoid, s.textures, s.looks, s.blasts, s.art, s.aim, s.indoor = line, avoid, textures, looks, blasts, art, aim, indoor
        s.cameras = {**CAMERAS, **(cameras or {})}

    def write(s, P, plan, out, shutil):
        n, folder = P.name, os.path.join(out, P.name)
        times = {}
        for key, l in s.looks.items():
            place, time = l['source'].split('/')
            t = copy.deepcopy(json.load(open(os.path.join(out, place, 'looks.json')))['times'][time])
            t['name'] = l['name']
            for k, v in l['change'].items():
                t[k] = {**t[k], **v} if isinstance(v, dict) and isinstance(t.get(k), dict) else v
            times[key] = {k: v for k, v in t.items() if v is not None}
            src = os.path.join(out, place, 'sky')
            for f in os.listdir(src):
                if f.startswith(time + '_'):
                    shutil.copyfile(os.path.join(src, f), os.path.join(folder, 'sky', key + f[len(time):]))
        note = json.load(open(os.path.join(out, 'laot', 'looks.json')))['note']
        note += " The skies are shared with finished stages. 'indoor' is how much of the light comes from lamps under the roof (0 to 1)."
        json.dump(dict(place=n, note=note, times=times), open(os.path.join(folder, 'looks.json'), 'w'), indent=1)

        def item(id, use, most, size):
            return dict(name=id, size_m_w_h_d=size, use=use, max_triangles=most)
        use = lambda id: 'cover, solid' if id in P.cover else 'breaks' if id in P.small else 'hanging or plant'
        brief = dict(location=n, name=P.title, branch=f'gemini/{n}', module_file=f'stages/{n}/blockout/modules.json', look_file=f'stages/{n}/looks.json', palette=P.colors, avoid=s.avoid,
                     modules=[dict(name=m['name'], title=m['title'], role=m['role'], size_m=m['size'], openings_NESW=m['sides'], second_half_openings=m.get('postern'), hooks=len(m['hooks']), max_triangles=50000 if m['role'] == 'landmark' else 25000) for m in plan['modules']],
                     props=[item(k, use(k), 3000, v) for k, v in P.footprint.items()], vehicles=[item(k, 'can explode', 6000, v) for k, v in P.vehicle_size.items()],
                     textures=s.textures, reuse_textures=REUSE, explosions=[dict(target=a, different=b) for a, b in s.blasts], times=list(s.looks), cameras_for_landmark_blender_axes=s.cameras)
        json.dump(brief, open(os.path.join(folder, 'brief.json'), 'w'), indent=1)
        # the prompt: the one for Palawan with this stage's own parts
        base = open(os.path.join(out, '..', 'handoff', 'prompts', 'palawan.md')).read()
        a, b = base.index('## Art direction'), base.index('## Steps')
        art = '## Art direction\n\n' + ''.join(f'- {q}\n' for q in s.art) + f'- Aim: {s.aim}\n- Avoid: {s.avoid}\n\n'
        t = base[:a] + art + base[b:]
        k1, k2 = s.looks
        for x, y in (('**Palawan cove**: limestone cliffs, white sand and a turquoise lagoon under a rock arch.', f'**{P.title}**: {s.line}'), ('# Palawan cove:', f'# {P.title}:'), ('`karst_limestone`, `coral_sand`, `bangka_paint`, `reef_shallow`', ', '.join(f"`{q['name']}`" for q in s.textures)),
                     ('midday', k1), ('sunset', k2), ('palawan', n)):
            assert x in t, (n, x)
            t = t.replace(x, y)
        x = '4. `blender-kit/stages/' + n + '/looks.json`'
        assert x in t
        t = t.replace('5. `blender-kit/blender/sabit_intramuros.py`', f'5. `blender-kit/gemini/NEW_STAGES_PLAN.md`: what is known about the real place, and what is a choice for the game.\n6. `blender-kit/blender/sabit_intramuros.py`')
        if s.indoor:
            y = 'Then make `stages/' + n + '/environment_sheet.jpg`'
            assert y in t
            t = t.replace(y, 'This place is indoors: hide the glass roof for the `wide` camera only, and light the halls with your own lamps as `indoor` and `lamps` in `looks.json` say. The sky shows through the roof. ' + y)
        open(os.path.join(out, '..', 'handoff', 'prompts', f'{n}.md'), 'w').write(t)


LAMPS = {'exposure': 1.2}
STAGES = dict(
    treetops=Stage(
        'a village of decks, nests and rope bridges in the crowns of giant rainforest trees.',
        'No real tribe, its dress, houses or symbols. No harm to animals. No logging as a sport.',
        [tex('bark_giant', 3.0, 0.08, 'Bark of an old lauan: grey-brown, long vertical plates and cracks, thin moss on one side, pale lichen spots', ['#6a5542', '#3e3226', '#93856c'], [0.78, 0.95]),
         tex('deck_plank', 2.0, 0.02, 'Hand-sawn planks 22 cm wide with rope lashings, damp dark edges, green algae in the grain', ['#8c7352', '#5a4833', '#b09a78'], [0.55, 0.9]),
         tex('balete_root', 2.0, 0.12, 'Strangler fig roots grown into each other: smooth grey cords as thick as an arm, merged at the crossings, dark hollows between', ['#7d6a54', '#40362a', '#a89a80'], [0.65, 0.9]),
         tex('woven_bamboo', 1.2, 0.015, 'Split bamboo in a flat over-two-under-two weave, golden to grey, frayed at the edges', ['#a8925c', '#75633c', '#cdb884'], [0.5, 0.85])],
        dict(misty_dawn=look('Misty dawn', 'terraces/misty_morning', water=None, fog={'density': 0.022}, ground={'wet': 0.6}),
             firefly_night=look('Firefly night', 'divisoria/night', sky={'haze': [0.10, 0.13, 0.16], 'dust': 0.6}, fog={'density': 0.02, 'color': [0.55, 0.72, 0.8]}, lamps=0.5, grade={'exposure': 2.9, 'highlights': [0.98, 1.01, 1.02]})),
        [('fuel_drums', 'Fire curls round a trunk, burning leaves float down and out of sight'), ('winch_engine', 'Rope whips loose, planks drop into the mist')],
        ['Height 0 is the main deck. The forest floor is 26 m below, hidden in mist. Anyone who falls is lost, so every edge a player can walk off must be easy to see: a lashed rail, a paler plank, a rope.',
         'Trunks are as wide as rooms, thicker than real ones, so that they are cover. Make them from the plan cylinders: flutes and buttresses that start at the bottom, bark with real relief, slight lean, never a clean cylinder. Hide the lower 15 m in fog, but build it.',
         'Every deck is tied to a tree: bearers, wedges, rope lashings, diagonal braces down to the trunk. Nothing may float.',
         'The great balete is a tower of roots grown around a host that has rotted away. It is hollow. Leave the ways in and the half floors exactly where the plan has them.',
         'Limbs with hook points must look strong enough to swing from. Keep them clear of leaves for 1 m around the hook.',
         'Crowns are leaf cards on real twigs, dense at the rim, with holes where light falls through. Ferns, orchids and moss sit on limbs, not on thin air.',
         'The night look has fireflies in loose groups and faint glowing fungi on dead wood. Keep both dim.'],
        'Standing on the deck at dawn you should feel the height: trunks fade into mist below, and shafts of light cross between the crowns.'),
    mall_of_asia=Stage(
        'an open-air mall by the bay with a great steel globe, palm walks and a small wheel by the water.',
        'No real mall, shop or sponsor names or logos anywhere, the globe included. No copy of the real mall\'s sign.',
        [tex('bay_paver', 2.0, 0.006, 'Clay-grey paving bricks of 10 x 20 cm in herringbone, worn paler where people walk, gum spots, earth in the joints', ['#6f6863', '#7d746c', '#857468'], [0.5, 0.9]),
         tex('facade_panel', 6.0, 0.01, 'Pale precast panels of 3 x 0.75 m in level courses with open joints and faint runs of rain', ['#d6d4cb', '#c3c1b8', '#e4e2da'], [0.5, 0.85]),
         tex('shop_glass', 4.0, 0.002, 'Shop front glass with steel mullions every 2 m, fingerprints at hand height, faint reflections, dust along the bottom', ['#5f8290', '#2f4650', '#a9bfc6'], [0.08, 0.35]),
         tex('globe_steel', 2.0, 0.02, 'Steel lattice in triangles with small round lamps at the knots, blue panels behind it, rust at the welds', ['#3f78b0', '#8b9298', '#1f3c58'], [0.3, 0.6]),
         tex('stucco_cream', 3.0, 0.004, 'Smooth cream wall render with expansion joints, rain streaks under ledges, repair patches', ['#e3ddd0', '#c4baa5', '#f0ebe0'], [0.7, 0.9])],
        dict(bay_sunset=look('Bay sunset', 'palawan/sunset', water={'kind': 'bay', 'color': '#4d7f86', 'deep': '#17394c', 'clear_m': 1.2, 'foam': 0.25, 'caustics': 0.0}, ground={'wet': 0.15}, fog={'density': 0.006}, lamps=0.5),
             neon_night=look('Neon night after rain', 'binondo/rainy_night', rain=0.0, ground={'wet': 0.9}, water={'kind': 'bay', 'color': '#1d3440', 'deep': '#0b1820', 'clear_m': 0.6}, grade={'saturation': 1.1})),
        [('jeepney', 'Fireball between shop fronts, glass rain from both sides'), ('food_truck', 'Roof lifts off, awning burns, steam from a broken water tank')],
        ['Two floors, open to the sky. The gallery on the first floor is the high road: keep it clear and joined from block to block.',
         'The globe is a steel ball 12 m across on three rings of steps, blue with pale land and a net of small lamps. Players walk on the steel ring around its middle.',
         'Behind it stands a front 64 m long that bows forward: pale panels in level courses, a dark band above with a sweeping lower edge, a deep canopy with timber under it. An open blue steel drum and a covered blue footbridge stand beside it. The walks are yellow, terracotta, sky blue and pale grey, with date palms in beds.',
         'The wheel in `plaza` stands still. Each hanging cabin with a hook point must carry a swing.',
         'Palms lean a little, all the same way, from the bay wind.',
         '`edge` looks out over the sea wall to open water, the sun, and far ships. Use `sk.flood()` for the bay with the values under `water` in `looks.json`. There is no beach.',
         'Shops differ: cafe, shoes, toys, phones, books, sweets. Invent all names. No two neighbours alike.'],
        'At sunset the globe should be dark steel against an orange bay with its first lamps coming on.'),
    megamall=Stage(
        'a huge mall on the avenue: striped grey metal and dark glass outside, long halls of white galleries inside, an ice rink at its heart.',
        'No real mall, shop, film or sponsor names or logos. The stripes on the front are your own pattern.',
        [tex('porcelain', 3.2, 0.001, 'Large polished porcelain tiles, warm pale beige, thin joints, soft cloudy veins', ['#ddd6c6', '#cbc2b0', '#ece6d8'], [0.08, 0.3]),
         tex('barcode_panel', 6.0, 0.03, 'Perforated metal panels in vertical stripes of uneven width, mid grey, dark grey and pale silver, hairline joints, faint water marks', ['#8d9296', '#6a7076', '#c6c9ca'], [0.3, 0.6]),
         tex('ice_rink', 4.0, 0.004, 'Skating ice: pale blue white, thousands of fine curved scratches, snow dust at the edges, faint painted lines below', ['#d6ebf2', '#a9c8d6', '#eef7fa'], [0.08, 0.45]),
         tex('curtain_glass', 7.8, 0.02, 'Dark blue office glass in a silver grid, blinds half down in some bays', ['#2f5468', '#24404f', '#9fb4bc'], [0.05, 0.3])],
        dict(open_day=look('Open day', 'vigan/noon', indoor=0.6, lamps=0.8, fog={'density': 0.002}, grade={'exposure': 0.2}),
             closing_time=look('Closing time', 'binondo/blue_hour', water=None, rain=None, indoor=0.9, lamps=0.35, ground={'wet': 0.05}, fog={'density': 0.006})),
        [('display_car', 'Showroom car lifts and lands on its roof, ceiling tiles rain down'), ('food_cart', 'Blue then yellow flame, glass fronts burst outward one after another')],
        ['Three floors of shops along halls 16 m wide. White plaster, pale beige porcelain, a deep skylight down the middle, round lamps in rows.',
         'The gallery rails are glass with upright white fins of uneven width in front, like a bar code. A blue lift tower goes up through the galleries.',
         'The rink is real ice: scratched, wet at the edges, with a low board and glass. Its ceiling is black, hung with light strips at odd angles, and the ice mirrors them. No plants on it.',
         'The avenue in front is open to the sky: a dark glass front with a tilted canopy and blue letters on the roof, a tall wall of striped grey metal that bends away, orange road barriers, rain trees.',
         'Escalators have steps and rubber handrails, but stand still. The plan has a slope there: keep it as the walking surface under the steps.',
         'Shops need depth: at least 2 m of room behind the glass with shelves, racks and a counter, and goods with invented labels.'],
        'From the top gallery you should see the rink three floors down, with the light of the roof lying on it.', indoor=True),
    glorietta=Stage(
        'a warm, winding mall around a round activity centre, with garden bridges and a palm court.',
        'No real mall, shop or sponsor names or logos. No religious figures among the holiday lights.',
        [tex('marble_inlay', 4.0, 0.002, 'Cream marble with brown veins and an inlaid pattern of darker circles, polished, dull along the walking lines', ['#cfc3ae', '#9c8a6e', '#e6dcc8'], [0.12, 0.4]),
         tex('timber_slat', 2.0, 0.03, 'Vertical hardwood slats 6 cm wide with dark gaps, oiled, sun-bleached at the top', ['#8a5f3c', '#5a3a24', '#b08a62'], [0.45, 0.75]),
         tex('green_wall', 2.0, 0.15, 'Living wall: ferns, pothos and moss in felt pockets, some brown leaves, wet dark felt between', ['#4c7f3a', '#2f5226', '#86a85a'], [0.55, 0.9]),
         tex('plaster_sand', 3.0, 0.004, 'Fine sand-coloured plaster, soft trowel marks, scuffs at trolley height', ['#e2d8c6', '#c2b498', '#f0e8d8'], [0.7, 0.9])],
        dict(bright_noon=look('Bright noon', 'palawan/midday', water=None, indoor=0.4, lamps=0.4, fog={'density': 0.002}, grade={'exposure': 0.1, 'saturation': 1.0}),
             holiday_night=look('Holiday night', 'divisoria/night', indoor=0.95, lamps=0.8, ground={'wet': 0.0}, fog={'density': 0.005, 'color': [1, 0.82, 0.6]})),
        [('display_car', 'Fire rolls round the ring gallery, the big light curtain falls'), ('food_cart', 'Cafe umbrellas burn, planters burst into earth and leaves')],
        ['The mood is a garden indoors: cream stone, dark wood slats, plants on every edge, warm lamps.',
         'The activity centre is round. Two ring galleries stand on eight columns and are open where the walks meet them. The stage in the middle is the most exposed spot in the game.',
         'Walks bend and meet at odd angles in the dressing (floor pattern, ceiling, planters), while the openings stay where the plan has them.',
         'The palm court has real palms growing up past the first gallery, and light through leaves on the floor.',
         'Holiday lights: star lanterns with your own pattern, garlands and a curtain of small lamps from the dome. Keep them cheap: one mesh, one glowing material.'],
        'It should feel easy to get lost in: from any spot you see three ways on, and none of them all the way.', indoor=True),
    ali_mall=Stage(
        'the oldest mall in the country, done over in white and cream, with its street corner in front: pale wall, neon, palms and wires.',
        'No boxer, no portrait, no real name on a sign. The glass picture shows only a pair of boxing gloves. No real shop, film or band names.',
        [tex('porcelain', 3.2, 0.001, 'Polished cream porcelain tiles of 80 cm with hair joints, soft veins, fine scratches', ['#ddd4c1', '#cfc4ae', '#e9e2d3'], [0.1, 0.4]),
         tex('facade_panel', 6.0, 0.01, 'Pale panels in level courses with open joints and faint runs of rain', ['#d6d4cb', '#c3c1b8', '#e4e2da'], [0.5, 0.85]),
         tex('vigan_brick', 2.0, 0.01, 'Red brown brick with pale mortar', ['#8a4a34', '#6e3828', '#a8644a'], [0.6, 0.9]),
         tex('ramp_concrete', 4.0, 0.012, 'Street concrete: ribbed, tyre marks, oil spots', ['#9a948a', '#5f5b54', '#bdb7ab'], [0.6, 0.9])],
        dict(rainy_noon=look('Rainy noon', 'intramuros/after_rain', indoor=0.7, lamps=0.6, rain=0.5, ground={'wet': 0.2}, fog={'density': 0.003}),
             power_cut=look('Power cut', 'binondo/rainy_night', water=None, indoor=1.0, lamps=0.15, ground={'wet': 0.1}, fog={'density': 0.01})),
        [('old_sedan', 'Rolls burning over the crossing, tiles pop off the walls'), ('food_cart', 'Neon tubes burst along the arcade, sparks from the ceiling')],
        ['The street corner is the landmark: a tall pale wall with a round window, a slot and a long arc edged in neon, a roof that leans out with blue light under it, and across the street a white wedge over a brick terrace. Zebra crossings, royal palms, a tangle of wires.',
         'Inside it is the mall of today: cream porcelain, white floors with glass rails, white ceilings with a long skylight, brick at the foot of the walls.',
         'The glass picture in `plaza` is a leaded window 5 m wide, showing red boxing gloves on a hook. Light behind it throws colour on the floor.',
         'Shops: shoe repair, barber, records, uniforms, keys, noodles, pawn counter. All names invented.'],
        'From the terrace you should see the whole lit front across the wet crossing.', indoor=True),
    bgc=Stage(
        'a clean new city district: glass towers, a green promenade, big murals and a sunken amphitheatre.',
        'No real company, bank, shop or developer names or logos. Murals are your own designs, none copied from an artist, no portraits.',
        [tex('granite_paver', 3.0, 0.006, 'Flamed granite slabs in two greys, laid in long bands, thin joints with moss, drip marks from planters', ['#a7a49d', '#7a7872', '#c6c3bb'], [0.6, 0.88]),
         tex('curtain_glass', 6.0, 0.01, 'Office tower glass: blue-green panes 1.5 x 3.5 m, thin aluminium frames, some blinds down, uneven reflections', ['#4f7d92', '#26414e', '#9dbcc6'], [0.05, 0.3]),
         tex('mural_paint', 8.0, 0.002, 'Mural of large leaves, waves and birds in flat colours on render, roller marks, fading at the top; your own drawing', ['#e07a4a', '#2f7f86', '#f0c85a'], [0.6, 0.85]),
         tex('promenade_lawn', 2.0, 0.05, 'Short tropical lawn, blades in clumps, a worn path, dry spots, a few fallen leaves', ['#6f9a48', '#46682c', '#9aa860'], [0.75, 0.95])],
        dict(golden_hour=look('Golden hour', 'intramuros/late_gold', ground={'wet': 0.05}, fog={'density': 0.005}, lamps=0.3),
             rain_night=look('Rain at night', 'binondo/rainy_night', water=None, lamps=1.0, rain=0.8, fog={'density': 0.01, 'color': [0.55, 0.68, 0.9]})),
        [('sedan', 'Tower panes shatter in a rising wave and rain down'), ('city_bus', 'Long fire through all windows, bus shelter folds')],
        ['Everything is new, straight and expensive, so the detail is in reflections, joints, planting and light, not in dirt. Then add wear by hand: water stains, scooters, posters, one cracked pane.',
         'Towers stand back from the two-storey shops and leave a roof terrace in front: that terrace is a fighting position and must stay free.',
         'The amphitheatre has three rings of steps and is open to the east and west. The beam sculpture above it carries hook points.',
         'Tower glass shows blinds, desks and lamps behind it. Use one texture with a few variants, not real rooms.',
         'The building site in `dense-b` has a yellow crane, formwork, rebar bundles and dust nets.',
         'Trees stand in rows, with lamps shining up into them at night.'],
        'At golden hour the towers should throw warm squares of light down onto a street that is already in shadow.'),
    manila_zoo=Stage(
        'an old zoo made new: glass-fronted rock enclosures with animals, viewing decks, a lagoon with fountains and a botanical garden.',
        'Animals walk, rest and graze behind the glass and run from gunfire: none is hurt and none lies about. No logo of the real zoo. The elephant is a statue at the entrance, not a likeness of a known animal.',
        [tex('zoo_path', 3.0, 0.01, 'Stamped concrete path in sandy tones with leaf prints, wet patches, fallen leaves and roots lifting the edge', ['#a5957c', '#74664f', '#c6b89c'], [0.6, 0.9]),
         tex('rockwork', 4.0, 0.2, 'Artificial rock: sprayed concrete carved into ledges and cracks, stained in ochre and grey, green algae below drips', ['#8d8473', '#5a5346', '#b0a68e'], [0.7, 0.93]),
         tex('mesh_steel', 1.0, 0.006, 'Woven steel mesh in diamonds 5 cm wide, dull green paint flaking to grey, with an alpha mask', ['#6f7a70', '#3f463f', '#99a398'], [0.4, 0.7], alpha=True),
         tex('jungle_litter', 2.0, 0.06, 'Ground under big trees: brown leaves in layers, twigs, dark wet soil, small ferns', ['#6f5d43', '#3f3323', '#96835c'], [0.7, 0.95])],
        dict(humid_morning=look('Humid morning', 'laot/sunrise', water={'kind': 'lagoon', 'waves': 0.02, 'wavelength': 0.8, 'color': '#5a7a5c', 'deep': '#2b4334', 'clear_m': 0.5, 'foam': 0.0}, ground={'wet': 0.6}, fog={'density': 0.016}),
             hard_noon=look('Hard noon', 'vigan/noon', water={'kind': 'lagoon', 'waves': 0.02, 'wavelength': 0.8, 'color': '#5f8064', 'deep': '#2b4334', 'clear_m': 0.6, 'foam': 0.0})),
        [('tram_cart', 'Canvas roof burns, bench rows scatter'), ('food_truck', 'Parrots rise from the trees, thatch catches fire')],
        ['The enclosures are the trenches: a low wall, a glass front, rocks and a tree behind. The deck above each front is the high ground. Keep both free as in the plan.',
         'Rockwork is the hardest part. Start from the plan domes, carve ledges and cracks, undercut the foot, and stain it from top to bottom.',
         'The way in (`landmark`): a round white roof with a hole in its middle and boards below, on four columns that fork like trees, a crown of bamboo on top, cut steel letters on the edge, and the elephant on a stepped plinth before it.',
         'To the visitors the pens show fair concrete, screens of bamboo and creepers; the made rock is pale grey and faces the animals.',
         'Plants do the rest: figs with aerial roots, bamboo clumps, palms, heliconia, ferns. Use the same five plants at different sizes and turns.',
         'The lagoon is knee deep, green and still, with steps out on both sides. Use `sk.flood()`.',
         'The reptile house (`dense-a`) is dark, with rows of lit, empty glass cases. The butterfly garden (`dense-b`) has a high net over it and flowers.',
         'Show that everybody left in a hurry: open gates, a dropped balloon, a feeding bucket, a tram cart standing across the path.'],
        'You should smell the place: wet leaves, algae and hot concrete, with light in spots on the path.'),
    ocean_park=Stage(
        'a dark aquarium lit by its own water, with a glass tunnel through the great tank.',
        'No real park, hotel or sponsor names. No mermaid shows, no captive mammals. No fish is hurt: they are far shapes that turn away. Tanks crack and leak, but never empty.',
        [tex('aquarium_wall', 3.0, 0.03, 'Dark blue sprayed concrete made to look like a sea cave, soft ridges, glitter of fine sand, damp foot', ['#24323f', '#121b24', '#4a6070'], [0.55, 0.88]),
         tex('aquarium_floor', 3.0, 0.004, 'Dark rubber and stone floor with pale dots like plankton, wet footprints, worn guiding line', ['#3f4a55', '#262e36', '#69767f'], [0.3, 0.65]),
         tex('tank_glass', 6.0, 0.003, 'Thick acrylic with faint scratches, a green edge, algae film in the corners, smear marks at child height', ['#2f86a8', '#143f54', '#86c4d6'], [0.04, 0.3]),
         tex('coral_rock', 2.0, 0.12, 'Reef rock covered in coral crusts: pink, ochre and violet patches, brain patterns, tube holes', ['#c07a64', '#6d4a5e', '#d9b06a'], [0.65, 0.92])],
        dict(deep_blue=look('Deep blue', 'vigan/noon', indoor=0.95, lamps=0.4, fog={'density': 0.008, 'color': [0.35, 0.68, 0.9]}, grade={'exposure': 1.6, 'saturation': 1.08, 'shadows': [0.92, 1.0, 1.1]}, water={'kind': 'tank', 'waves': 0.05, 'wavelength': 1.6, 'color': '#1c6f96', 'deep': '#0a3350', 'clear_m': 14.0, 'foam': 0.0, 'caustics': 1.0}),
             storm=look('Storm on the bay', 'laot/squall', indoor=0.8, lamps=0.35, water={'kind': 'tank', 'waves': 0.08, 'wavelength': 1.6, 'color': '#1f5f78', 'deep': '#0a2838', 'clear_m': 10.0, 'foam': 0.1, 'caustics': 0.6})),
        [('pump_unit', 'Steam and water jets, then sparks and a small fire'), ('service_cart', 'Glass panel frosts over with cracks and sprays in thin fans')],
        ['The water is the lamp. Ripples of light move over floor, walls and people. Bake a caustics strip that the game can scroll, 1024 x 1024, seamless, as `stages/ocean_park/fx/caustics.png`.',
         'The path at x = 16 runs through the great tank in a glass tunnel. Keep it 4.4 m wide and 2.2 m high at the sides. From inside you look up at rays and the light of the surface.',
         'Fish are cheap: flat cards with a small wave, in schools far from the glass, plus one large slow ray. No fish models over 200 triangles.',
         'The jellyfish passage (`dense-a`) has glass tubes 1 m thick that glow violet, with jellies as soft shells.',
         'Give a feeling of weight: thick frames, bolts, pipes, pump noise places, salt crust, signs for depth.',
         '`plaza` is open to the sky and the wind from the bay: bright, white and loud after the dark halls. Its pool is empty of animals.'],
        'In the tunnel, everything should be blue and moving, with the shape of a ray passing over you.', indoor=True),
)
